# 约束包：session-discipline（会话与防漏档纪律）

- **适用范围**：所有项目、所有多客户端/多模型接力会话
- **一句话纲领**：**信息不能只活在聊天记忆里；结束不回写台账 = 会话未完成。**

## 核心纪律

1. **开场自动读档**：新会话、换客户端或上下文压缩后，自动沿 `AGENTS.md` → `Docs/Current/project-fingerprint.md` → `Docs/Current/session-active.md` 恢复上下文；继承用户既有拍板与授权，不反复追问已确定的事。
2. **一会话一主意图**：明确当前会话要收口的单一闭环；换方向前先对照历史死路与 `pitfall-log.md`，避免原地打转。
3. **证据必附路径**：任何“已完成/已通过”声明必须附可复验路径与证据等级（E0–E4）。
4. **Supersede 不留并列矛盾**：新决议推翻旧方案时，明确标注旧条目已被替代（`superseded`），不让两套相反口径并存。
5. **结束必回写 + 机械防漏档**：
   - 凡动过代码、资产、配置或进度，结束回复前必须更新 `Docs/Current/session-active.md`（及项目进度表/任务卡）。
   - 推荐配套运行 `tools/session_ledger_check.py --start` / `--end` 做 mtime 防漂移检查。
