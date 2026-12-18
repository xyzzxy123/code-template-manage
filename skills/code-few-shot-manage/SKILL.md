---
name: code-few-shot-manage
description: Use when explicitly invoking the legacy $code-few-shot-manage command.
---

# 兼容入口

仅在显式调用旧名时，读取同级 [ctm-example-manage](../ctm-example-manage/SKILL.md) 并执行。保留原请求、已有授权、只读限制、输出范围及会话。缺包时指出缺项，不回退到旧实现。
