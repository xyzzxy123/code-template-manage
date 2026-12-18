# 豆包网页配音

用于课程旁白和试音。先使用 playwright-cli 操作[火山引擎语音合成体验中心](https://console.volcengine.com/speech/new/experience/tts?projectName=default)。只把该任务允许发送的纯文本交给网页，去掉客户资料和内部标识。试音可用「欢迎来到四次方小课堂。今天，我们用一张示例订单，练习查看订单详情。点击查看详情，核对商品名称和数量。」

## 进入与准备

1. 从当前课程的专用工作目录启动可见的独立会话。Windows 可用 `playwright-cli.cmd`，以下为 PowerShell 示例。若已有此次登录会话，直接复用，避免重复 open 丢失登录或播放器。

   ```powershell
   playwright-cli.cmd -s=course-tts --raw open "https://console.volcengine.com/speech/new/experience/tts?projectName=default" --browser=chrome --headed
   ```

   **在这里停止。** 请用户在火山引擎窗口完成登录并回复“已登录”。即使已有登录态也先等待。未明确回复前不得执行任何后续页面命令。收到回复后在原会话执行下列命令。

   ```powershell
   playwright-cli.cmd -s=course-tts --raw eval "location.hostname + ' ' + document.title"
   ```
2. 仍在登录页或登录失效时，重新交接并等待明确回复。只核对标题与域名，不读取密码、验证码、Cookie，不导出登录态。登录后重新检查「语音合成」界面。若出现免费额度说明，读清条款后可点「我知道了」关闭。不要误点购买或 API 调用。
3. 按当前页面核对模型、音色、语言、语速、音量、声调及剩余额度。实测单人页面的音色按钮在编辑区上方，参数在「配置」。按实际需求选择后回读名称和数值。确认免费额度足够再合成，接近用尽需核实计费，严禁自动转付费。计数器字符数和可用额度的扣减可能不同。
4. 先读工程配置，优先复用明确指定或项目已确认的音色；[课程默认配音](../assets/course-profile.json)仅提供候选参数。未确认时先做小样并等待认可，确认只写项目副本。若网页默认音色不同，先切换到指定音色并核对语速、音量和声调。无法匹配时不要擅自换音色。新音色先用短句试听，用户确认后才覆盖原配置。实际额度和字符上限以当前页面为准。

## 输入、合成、下载

- 使用 `snapshot` 或 `find` 获取本次页面元素，不复用旧的 e 编号。实测输入区是富文本编辑器。单人模式用下面的方式向空编辑器插入纯文本。已有其他草稿先保留，不能直接清空。批量操作先按[配音与时间轴](narration-timing.md)分段，每次只处理一段。将文本以 JSON 字符串字面量写入临时 JS，避免把旁白拼接成命令。将函数保存为 `fill-take.js` 再执行 `playwright-cli.cmd -s=course-tts run-code --filename=fill-take.js`。

```js
async page => {
  const line = "欢迎来到四次方小课堂。今天，我们用一张示例订单，练习查看订单详情。点击查看详情，核对商品名称和数量。"
  const editor = page.locator('[contenteditable=true]:visible')
  if (await editor.count() !== 1 || (await editor.innerText()).trim()) throw Error('Check editor')
  await editor.click()
  await page.keyboard.insertText(line)
  if ((await editor.innerText()).trim() !== line.trim()) throw Error('Check text')
  return await page.getByText('合成试听', {exact:true}).isVisible()
}
```

- 输入后页面才会显示字数计数和「合成试听」。核对内容、计数和当前配置后，按最新快照点击「合成试听」**一次**。不要点击「生成标签」或示例文本。等待底部播放器出现本次讲稿及非零总时长。切换音色、重做同一句时还需确认新结果确已生成。超时先看播放器和历史，已有结果只重试下载，无法判断时暂停再次合成。
- 核对播放器后运行下方命令，将变量设为本 Skill 的实际路径。该助手只下载当前结果，不触发合成。脚本要求当前单人编辑区和播放器的完整文本一致，播放器只显示节选、多个说话人或页面改版时按下面的手动定位方法继续。

```powershell
$skill = Resolve-Path '<本次安装的 ctm-release-video 目录>'
playwright-cli.cmd -s=course-tts run-code --filename="$skill/scripts/download-voice.js"
```

- 用 Playwright 定位播放器右侧下载图标。实测悬停提示「无水印下载」。点击后可能出现「自定义下载文件名」，填入唯一文件名，在该弹窗内点「确定」。监听 download 事件要早于触发下载的点击。若有付费、购买或协议确认，停止处理该弹窗。不要通过后台接口绕过控件。
- 成功时脚本返回 `voice-时间戳.扩展名`，检查工作目录及 CLI 报告的下载位置。验证实际文件非空且完整可解码，再按章节和分段 key 归档。若一次下载出现两份相同文件，按哈希去重，不要将同一段拼进两次。记录实际讲稿、音色参数、时长、文件和是否试听认可。多段任务核对上一段归档后再替换本次专用编辑器的文字，保留原有草稿。
- 登录过期、下载失败、页面改版等情况只报告实测进度和具体阻碍。浏览器日志、登录页面、临时 JS 和账号信息均不随课程或 Skill 打包。处理完当前任务后关闭本次创建的独立会话，用户要求保留时除外。
