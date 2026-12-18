async page => {
  // Call only after checking the current speaker and the generated take in the player.
  const url = await page.evaluate(() => ({origin: location.origin, pathname: location.pathname}))
  if (url.origin !== 'https://console.volcengine.com' ||
      url.pathname.replace(/\/$/, '') !== '/speech/new/experience/tts') {
    throw Error('Open the Volcengine speech synthesis experience page first.')
  }
  const editor = page.locator('[contenteditable=true]:visible')
  if (await editor.count() !== 1) throw Error('Check the number of speakers and select a take manually.')
  const clean = t => t.replace(/\s+/g, '')
  const text = clean(await editor.innerText())
  const body = clean(await page.evaluate(() => document.body.innerText))
  if (!text || body.split(text).length < 3) throw Error('Verify the player text against the editor. No download attempted.')
  const icon = page.locator('svg[class*=icon_download]:visible')
  if (await icon.count() !== 1) throw Error('Inspect the current player download control.')
  await icon.hover({timeout: 3000})
  await page.getByText(/^(无水印)?下载$/).filter({visible:true}).first().waitFor({timeout: 3000})
  const name = 'voice-' + Date.now()
  const pending = page.waitForEvent('download', {timeout: 18000}).catch(() => null)
  await icon.click({timeout: 3000})
  const title = page.getByText('自定义下载文件名', {exact:true})
  if (await title.isVisible() || await title.waitFor({timeout:3000}).then(() => true, () => false)) {
    const input = page.getByPlaceholder('请输入文件名', {exact:true})
    // Only confirm the filename dialog. Never accept a billing or subscription prompt.
    const dialog = input.locator('xpath=ancestor::*[.//*[normalize-space(text())="自定义下载文件名"] and .//button[normalize-space(.)="确定"]][1]')
    if (await dialog.count() !== 1 || /收费|付费|购买|开通|计费/.test(await dialog.innerText())) {
      throw Error('Inspect the dialog before continuing.')
    }
    await input.fill(name, {timeout: 3000})
    await dialog.getByRole('button', {name:'确定',exact:true}).click({timeout: 3000})
  }
  const file = await pending
  if (!file) throw Error('No download event. Inspect the player, dialog and files. Do not synthesize again.')
  const ext = file.suggestedFilename().split('.').pop().toLowerCase()
  if (!['mp3','wav','flac','m4a','aac','ogg'].includes(ext)) throw Error('Unexpected extension. Inspect the download.')
  const path = name + '.' + ext
  await file.saveAs(path)
  if (await file.failure()) throw Error('Download failed. Reuse the take in the player.')
  return path
}
