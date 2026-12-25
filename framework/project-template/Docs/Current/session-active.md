# session-active

> 活文档：当前班次、已读回执、S 级流水、阻塞与交接。每班结束前更新。
> **防膨胀规则**：本文件只保留「当前班次 + 本班 S 级流水 + 最近 1 条历史摘要」；跨班切换时将旧班次与 S 级流水一并迁入 `Docs/IterationLogs/YYYY-MM-DD-主题.md`。
> 最后更新：{{DATE}}

## 已读（接班回执）

- [x] `AGENTS.md`
- [x] `Docs/Current/project-fingerprint.md`
- [x] `Docs/Current/session-active.md`

## 当前班次

| 项 | 值 |
|---|---|
| 日期 | `{{DATE}}` |
| Agent / 模型 | `{{AGENT_NAME}}` |
| 任务卡 | `BOOTSTRAP-001` |
| 阶段状态（四态分离） | 已落盘：{{STATE_WRITTEN}}；机器校验：{{STATE_VERIFIED}}；运行/客户端实测：{{STATE_E2E}}；用户签收：{{STATE_SIGNED}} |
| 用户签收记录 | `{{USER_SIGNOFF}}` |
| Claim / 驾驶锁 | `{{LOCK_STATUS}}` |

## 本次改动

- 初始化 AiAgentWorkflow 工作流骨架。

## 门禁 G 与证据 E

- 门禁范围：`G1 / G2 / G5`
- 证据路径：`Docs/Current/evidence/bootstrap/verify.json`

## 未验证假设

- 尚未做各 AI 客户端实机自动加载验证；尚未跑具体业务代码编译（G0）。

## 回滚方法

- 在干净工作树上对工作流初始化提交执行 `git revert <commit_sha>`（未提交的文件不得作为回滚锚点）。

## 下一班第一步

重要取舍发生时，在原有迭代记录追加原话出处、原因、保留与取代的内容、范围和未决项。临时例外写明何时恢复。下方三行只作入口，换会话或压缩后回读相关演化与上一版，交付前逐项核对新增和保留要求。

<!-- aaw:resume -->
- 初心：让下一位协作者能接手本项目。项目范围见 [项目指纹](project-fingerprint.md)。
- 演变：目前仅初始化协作流程，业务方向和授权以用户原话为准。
- 实践：先核验初始化结果，再按当前请求选定下一步和可验证的结果。

## 本班 S 级流水

- 无

---

## 最近 1 条历史摘要

- 无（初始接入基线班次）。
