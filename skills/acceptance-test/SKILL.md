---
name: acceptance-test
description: Use when explicitly invoking the legacy $acceptance-test command.
---

# 兼容入口

仅在显式调用旧名时按下列范围选择，先确定目标，再读取目标 SKILL.md 并执行。保留原请求、已有授权、只读限制、输出范围及会话。缺包时指出缺项，不回退到旧实现。

按当前动作选择，已有方案仅是输入，不构成执行授权。

- 新建、补充、修改或评审清单，读取 [ctm-test-plan](../ctm-test-plan/SKILL.md)。只要方案时在此结束。
- 仅整理历史证据或生成既有结果的报告，直接进入 [ctm-test-run](../ctm-test-run/SKILL.md) 的 report-only，不生成方案、不登录。
- 要求执行、续测或复测时进入 [ctm-test-run](../ctm-test-run/SKILL.md)，由它判断是否需要先出方案。明确要求先写方案再执行时按顺序交接一次。未指定动作且上下文不明时询问范围。
