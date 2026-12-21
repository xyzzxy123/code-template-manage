# 事件风暴数据约定

使用 UTF-8 JSON。先看[含两条互斥分支和时间触发的示例](../assets/example.json)。实际任务替换所有示例。每个编号在本报告唯一且跨轮稳定。数组按展示顺序排列。

| 位置 | 字段与含义 |
| --- | --- |
| 根 | title 主题，scope 目标和范围，excluded 范围外事项，terms 术语到解释的字典，rules、hotspots、scenarios 三个数组。无规则或热点时传空数组。 |
| rules | id 如 R1，text 可判断的业务规则，status 已确认或候选，source 具体答复、需求段落或推测依据。 |
| hotspots | id 如 H1，question 具体分歧或缺口，options 候选后果的字符串数组，status 待确认、暂缓或已解决。已解决须有 decision 和 source，记录决定与依据。 |
| scenarios | name 场景名，given 前提与分支条件，events 非空事件数组。主线在前，替代路径分场景。 |
| events | id 如 E1，event 完成式业务事实，status 已确认或候选，source 依据，check 可观察的验收结果。actor 与 command 成对出现，时间或外部事件则只用 trigger。 |
| 事件关系 | after 指向更早的 E 编号，省略表示独立起点。并行结果可共享前序。rules 和 hotspots 是关联编号数组，省略表示无依赖。aggregate 和 boundary 可省略，报告会标待定。 |

确认条件仅是该业务行为有明确依据，并非一次实测。未知行为先用候选和来源说明表示，不能靠更换措辞消除不确定性。已确认卡不能依赖候选前序、候选规则或未决热点。已确认的结果若另有实现疑问，单独记录设计热点，不把它列为该结果的前提。所有场景都不确定时允许零个已确认事件。

每轮按业务事实校准文本，脚本只检查结构与引用。对未纳入的流程保留原因。没有共同确认的聚合划分时，用业务名词表达候选责任，不直接推导微服务或表结构。

## 方法参考

- [EventStorming 官方资源](https://www.eventstorming.com/resources/)
- [Rush to the Goal](https://www.eventstorming.com/patterns/rush-to-the-goal/) 先走通主线，把分歧暂存为热点。
- [《DDD Distilled》第七章](https://github.com/lambone/ddd-distilled/blob/master/DDD-D-07.md#L57-L135) 从事件补命令、实体或聚合、边界与流向。

以上资料用于方法复核，离线执行无需联网。
