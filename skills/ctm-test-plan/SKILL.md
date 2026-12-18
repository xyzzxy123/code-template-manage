---
name: ctm-test-plan
description: Use when 需要按 worktree 变更和 ticket 编写验收方案、回归清单或人工测试步骤。
---

# 编写验收方案

已有方案的评审或局部修订保留编号、已测结果和原件，仅在工作副本更改指定内容。只评审时给建议即止。仅汇总证据时直接转 [ctm-test-run](../ctm-test-run/SKILL.md) 的 report-only。

按需先检查[工作树范围](../ctm/references/changes.md)、[用例模板](assets/cases.json)和[生成脚本](scripts/acceptance.py)。所需文件缺失时说明影响，提示补齐整套 CTM，仅用已知材料交付可确认的部分。禁止猜测缺失规则。

先按[工作树范围](../ctm/references/changes.md)梳理测试要点。scope 列出版本、范围、工单及未覆盖项，每个用例的 ticket 写关联编号或待确认，name 写验证目标。每张相关工单至少对应一个用例或注明排除原因。保留原方案编号。只写方案时不打开浏览器、不执行测试。

从需求、变更和当前环境确认被测版本、业务入口、操作者和被验证身份、样本、允许修改的对象、限制与恢复目标。缺少关键环境或目标时只问缺项。不要把示例系统、账号、发布顺序或权限规则套用到其他任务。

仅新建方案时在本次输出目录复制 [用例模板](assets/cases.json) 为 cases.json，替换全部示例，初始状态用“未测”。按依赖顺序安排基线、正常操作、边界或拒绝、撤回和恢复。每条写明在哪个页面、用什么身份、点什么、应看到什么、保留什么证据。分批上线时列明每步更新和保留的版本、同一组复测样本、停止条件。仅验收不代表获准部署。

用 Python 3.9+ 运行，脚本路径相对本技能目录，数据和输出路径指向本次任务目录。Windows 可用 py -3。
```sh
python scripts/acceptance.py plan cases.json plan.md
```
将 plan.md 的可打开链接、测试顺序与停止条件交给用户。标出人工执行项，人工结果单独注明来源。如由执行技能调用，返回调用方继续，避免重复启动。独立调用且已要求实际回归且无需先评审，将 cases.json 和 plan.md 交给 [ctm-test-run](../ctm-test-run/SKILL.md)。
