---
name: code-few-shot-read
description: 仅在用户显式调用旧命令 $code-few-shot-read 时使用。沿用旧命令查找适用的个人和团队代码样例。
---

# 兼容入口

仅在显式调用旧名时，读取同级 [ctm-example-read](../ctm-example-read/SKILL.md) 并执行。保留原请求、已有授权、只读限制、输出范围及会话。缺包时指出缺项，不回退到旧实现。
