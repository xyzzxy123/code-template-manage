---
name: ctm-release-docs
description: 需要根据工作树变更制作上线公告、后台截图教程或可一键下载 PDF 的离线 HTML 使用文档时使用。
---

# 上线公告与使用文档

先检查本次所需的工作树说明、[浏览器规范](../ctm/references/browser.md)、预览和打包脚本。缺项时提示补齐整套 CTM，列明影响，只继续独立步骤。浏览器规范不可读时禁止浏览器动作。含图片时打包和预览校验需要 Pillow，在本次 Python 环境检查依赖。缺少时按授权安装或说明无法验证的部分，不得跳过校验。正文仅用静态 HTML，图片只用 img 的 src，允许页内锚点，CSS 不使用资源函数、转义或导入。

1. 按[工作树范围](../ctm/references/changes.md)核对变更。按用户角色说明何时可用、能解决什么问题、哪些操作有变化、权限与限制。未确认上线时间时明确为预告。正文和图注不披露内部实现、测试账号和工单信息。
2. 拍摄、复用或替换图片前读[教程截图与标注](references/screenshots.md)。新拍后台先执行[浏览器前置条件与登录交接](../ctm/references/browser.md)。用户已确认登录且会话有效时，直接在原窗口取实景。**系统自带的账号水印原样保留，无需脱敏，即使铺满全屏也照常取图。** 单独处理业务敏感字段，不因水印改用本地示例。先拍入口，再拍完整弹窗。后台保留完整页面和导航，每步用红框标出操作位置，局部图只能补充定位。只读演示，涉及提交先核对授权。记录版本，逐步核对入口、关键按钮和完成标志，完成逐图复核及必要补拍后再结束取图会话。
3. 在任务目录编写 UTF-8 的 guide.html。先写公告摘要和影响，再按任务列前提、编号操作、配图与图注、成功检查、常见异常和恢复方式。每步只讲一个动作，采用真实按钮名。使用语义化标题、响应式内联 CSS 和系统字体，截图用 PNG/JPEG data URI，动态文本做 HTML 转义。禁止外链资源、脚本、远程字体及本地文件引用。用 @media print 设置 A4 边距，避免图文跨页裁断。正文内放一个 `<!--PDF-->` 占位。
4. 生成同版 guide.pdf。可用现有离线文档工具；若用浏览器，先满足上述前置条件，仅使用自己生成并审核过的静态稿。在任务目录运行以下命令（[预览脚本](scripts/preview.py)用实际安装路径）。临时 JS 和 CLI 日志含全文，留在本地，不随文档分享。

```sh
python scripts/preview.py guide.html preview.js
playwright-cli -s=guide42 open about:blank --headed --browser=chrome
playwright-cli -s=guide42 run-code --filename=preview.js
playwright-cli -s=guide42 pdf --filename=guide.pdf
```

按[逐图验收](references/screenshots.md#逐图验收)检查 HTML 和 PDF。逐项处理脚本的图片预警，未预警的图也要看。图文拥挤就拆页，保留完整取景。禁止用打印对话框代替下载。

5. 用 Python 3.9+ 运行 [打包脚本](scripts/package.py)，脚本路径相对技能目录，其余参数指向任务文件。

```sh
python scripts/package.py guide.html guide.pdf release.html
```

单独复制 release.html，执行 `python scripts/preview.py release.html check.js guide.pdf`，原 PDF 仅用于校验。复用预览会话执行 `playwright-cli -s=guide42 run-code --filename=check.js`，断网检查显示并点击下载链接，比较下载 PDF 与原文件哈希。浏览器验证仍须满足前置条件。缺 PDF 时仅交付标明缺项的草稿。提供最终 HTML 链接，说明逐图核对结果和未完成项。若还要求做课，将文档、已复核的完整实景图、标注目标及顺序交给 [ctm-release-video](../ctm-release-video/SKILL.md)。
