# CONTRIBUTING — 多项目实战反哺框架协议

> **核心飞轮**：同一个 `AiAgentWorkflow` 接入多个不同项目 → 各项目实战踩坑与沉淀 → 去业务化提炼并补门禁 → 反哺回母本发新版本 → 下游项目按 `workflow.profile.json` 按需升级。

## 1. 什么值得反哺回母本？

当某个接入项目出现以下任一沉淀时，进入反哺候选：

| 类型 | 典型信号 | 归属目录 |
|---|---|---|
| **通用纪律/约束** | 在 ≥2 个项目或不同技术栈上都踩过同款坑（如信息只活在聊天里、临时层和修复混改、进度表和代码漂移） | `framework/constraints/` 或 `framework/project-template/AGENTS.md` |
| **项目形态模式** | 出现一类稳定的项目目的，需要不同的目录轻重或验收节奏（如学习练手、原型孵化、双仓复刻、存量迭代） | `framework/modes/` |
| **技术栈适配** | 新引擎/语言的构建命令、缓存目录护栏、实测通道（如 Unity、H5/小游戏、Web、C++） | `framework/profiles/<stack>/` |
| **机械门禁脚本** | 同类错误靠文档约束拦不住，需要自动脚本检测 | `tools/`（如 `verify_workflow.py`、`session_ledger_check.py`） |

**不应反哺的内容**：特定业务术语、具体项目路径、个人账号/密钥、单项目一次性的临时脚本。

## 2. 反哺五步流程

1. **在实战项目先跑通**：先在真实项目里验证该规则/脚本确实解决了痛点（至少有 E2/E4 证据，不把拍脑袋想法直接塞进母本）。
2. **彻底去业务化**：剥离具体项目名、绝对路径、业务实体、私人 IP/账号，替换为通用抽象或占位符。
3. **归位到正确层级**：
   - 所有项目必遵 → `framework/project-template/` 或 `framework/constraints/`
   - 仅某类项目目的需要 → `framework/modes/`
   - 仅某种语言/引擎需要 → `framework/profiles/<stack>/`
   - 机械化检查 → `tools/`
4. **补反证门禁**：
   - 运行 `python tools/verify_workflow.py --check-templates` 确认零业务泄漏；
   - 运行 `python tools/verify_workflow.py --selftest` 确认故障注入全拦截；
   - 对至少 1 个真实下游项目复跑 `verify_workflow.py`，确认不破坏既有接入。
5. **发版与记录**：更新 `CHANGELOG.md`、提交 Git、打语义化标签（如 `v0.2.0`）。

## 3. 下游项目如何平滑升级（不破坏私有资产）

每个接入项目根目录应维护一份轻量的 `workflow.profile.json`，至少包含：

```json
{
  "framework": "AiAgentWorkflow",
  "framework_version": "0.2.0",
  "mode": "learning",
  "stack_profile": "unity-2022",
  "name": "my-project"
}
```

升级下游项目时：
1. 比对下游 `framework_version` 与母本 `CHANGELOG.md` 差异；
2. 只增量合并新增的通用约束、门禁脚本或字段；
3. **严禁覆盖**项目已有的 `session-active.md` 进度记录、`pitfall-log.md` 历史坑记录与业务专用目录。
