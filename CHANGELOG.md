# Changelog

All notable changes to **AiAgentWorkflow** will be documented in this file.

## [0.2.0] - 2026-12-02

### Added
- **项目形态分层（`modes/`）**：新增 `learning`（学习手敲）、`prototype`（从 0 到 1 原型孵化）、`replicate`（双仓复刻/深度学习链路）、`brownfield`（存量中大型项目持续迭代，含可选 `project-wiki-forge` 知识库入口）。
- **通用专项约束包（`constraints/`）**：反哺沉淀 5 个零业务假设的实战约束包（`real-data-first`、`decouple-first`、`solve-loop`、`session-discipline`、`temp-layer-discipline`）。
- **新增技术栈 Profile（`profiles/`）**：补充 `web-minigame`（H5 / Canvas 2D / 微信小游戏）与 `learning-minimal`（极简学习仓，杜绝跨客户端失忆与进度漂移）。
- **通用会话防漏档检查器（`tools/session_ledger_check.py`）**：按 `workflow.profile.json` 比对工程改动与台账 mtime，支持 `--start` / `--end` / `--codex-json` / `--zcode-json`。
- **多项目反哺协议（`FEEDBACK.md`）**：明确「母本接入 → 多项目实战 → 去业务化反哺 → 补门禁发版 → 下游按 `workflow.profile.json` 平滑升级」闭环。

### Changed
- `tools/verify_workflow.py` 扩展 `--check-templates` 覆盖 `modes/`、`constraints/`、`profiles/`，并扩展业务词防泄漏黑名单。
- `BOOTSTRAP.md` 支持按 `MODE × PROFILE` 接入并落盘 `workflow.profile.json` 版本账本。

## [0.1.1-dogfood] - 2026-12-02

### Fixed
- 修复 `BOOTSTRAP.md` 存量文件冲突保护、`profiles/unity-2022/profile.json` 标准文件名对齐、`task-board.md` 预置 `BOOTSTRAP-001` 与磁盘全量 `evidence/**/*.json` 扫描、`SKILL.md` 附带 `NOTICE` 复制。

## [0.1.0-dogfood] - 2026-12-02

### Added
- 抽离并建立独立开源骨架：`README.md`、`LICENSE`（MIT）、`NOTICE`、`BOOTSTRAP.md`；
- 通用版 `skills/station-keeper-workflow/SKILL.md`（去除了特定引擎与旧项目硬编码，保留六步闭环、红旗清单、动态证据纪律与四态分离）；
- 零业务泄漏的纯占位符 `templates/`（`AGENTS.md`、`opencode.jsonc`、6 客户端薄指针、`Docs/` 活文档与归档骨架）；
- 技术栈适配层 `profiles/unity-2022/`（将 Unity 缓存目录、G0 批处理编译命令与 `UnityDriveLock` + `editor.json` 兼容协议隔离在 profile 中）；
- 机器门禁脚本 `tools/verify_workflow.py`（支持 `--profile`、`--selftest` 7 项故障注入与模板泄漏检测）与最小合规夹具 `fixtures/pass-minimal/`。
