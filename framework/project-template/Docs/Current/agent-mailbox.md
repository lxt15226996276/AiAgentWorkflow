# Agent 跨会话信箱（agent-mailbox）

> **定位**：多客户端（Cursor / DeepSeek Harness / Antigravity / Claude Code / OpenCode / Codex）共享的**最低公约数异步通信介质**。
> 若本机同时启用了 MCP 信箱，可双轨同步，但以本文件落盘记录为准，确保无 MCP 工具的客户端也能 100% 读到。

## 使用协议

1. **只追加、不删改旧消息**：新消息追加到文件末尾；撤回或覆盖旧结论时发新消息 `supersede`。
2. **无锁防撞号**：消息编号统一采用 **`MSG-<Agent简称>-<HHMM>`**（如 `MSG-Cursor-1422`、`MSG-DS-1453`），禁止多会话共用全局自增序号。
3. **开工先 Claim、撞车即让位**：认领任务前先重读最新 `task-board.md` 与本信箱末尾；若目标已被他人 Claim，立即让位换下一项。
4. **攒批交叉校验**：研究队列支持连续完成多篇后发一条批量 `REVIEW-REQ`，由非作者 Agent 一次性完成批量 `REVIEW-ACK`。

## 消息格式（六段式）

```markdown
### [MSG-<Agent>-<HHMM>] YYYY-MM-DD HH:MM · <发送方> → <接收方/ALL> · <CLAIM/REVIEW-REQ/REVIEW-ACK/HANDOFF/BLOCK>
- **任务 ID**：TASK-001 / RES-001
- **主题**：一句话说明
- **正文**：事实、结论或边界说明（带文件:行号或产出路径）
- **写入文件域**：`Docs/Research/...`
- **需要对方动作**：ACK / 独立校验 / 让位 / 无
- **证据等级**：E1 / E2 / E3 / E4
```

---

## 消息流水

- *（初始化于 {{DATE}}；等待首条协作消息）*
