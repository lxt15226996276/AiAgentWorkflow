# 通用专项约束包（Constraints）

> 本目录存放从多项目实战中沉淀、已彻底**去业务化**的通用约束包。所有项目可按 Mode 全部或按需装载。

| 约束包 | 适用范围 | 一句话核心 |
|---|---|---|
| [`real-data-first.md`](real-data-first.md) | 所有项目 | 以真实源码、真实资产、真实运行数据为准，禁止脑补推演 |
| [`decouple-first.md`](decouple-first.md) | 所有项目 | 单一事实源、单一职责可替换、窄接口通信 |
| [`solve-loop.md`](solve-loop.md) | 所有项目 | 现状实查 → 方案论证 → 最小落地 → 独立验证 → 风险评估 → 归档止损 |
| [`session-discipline.md`](session-discipline.md) | 所有项目 | 开场读档、单意图闭环、自动回写、supersede 消除并列矛盾、防漏档成对机检 |
| [`temp-layer-discipline.md`](temp-layer-discipline.md) | 迭代/演示/活动类项目 | 改动出生即打标；临时层三要件（开关/守卫/回退清单）；修复与临时层物理隔离 |
| [`multi-agent-research-rigor.md`](multi-agent-research-rigor.md) | 所有多 Agent 协作/研究项目 | 辅助研究严谨性五条铁律（Caller+Callee 双端实读、否定结论 grep 实证、盲抽 §5 校验）+ 无锁防撞号信箱 `MSG-<Agent>-<HHMM>` |
| [`replication-fidelity.md`](replication-fidelity.md) | 双仓复刻 / 表现层迁移项目（`mode = replicate`） | 可视化基线先行、原版图集白名单禁程序黑框、源头静+动四维联采、放行范围=取证范围、失败即门禁 |
