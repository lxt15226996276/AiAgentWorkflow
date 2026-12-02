# Changelog

All notable changes to **StationKeeperWorkflow** will be documented in this file.

## [0.1.0-dogfood] - 2026-12-02

### Added
- 抽离并建立独立开源骨架：`README.md`、`LICENSE`（MIT）、`NOTICE`、`BOOTSTRAP.md`；
- 通用版 `skills/station-keeper-workflow/SKILL.md`（去除了特定引擎与旧项目硬编码，保留六步闭环、红旗清单、动态证据纪律与四态分离）；
- 零业务泄漏的纯占位符 `templates/`（`AGENTS.md`、`opencode.jsonc`、6 客户端薄指针、`Docs/` 活文档与归档骨架）；
- 技术栈适配层 `profiles/unity-2022/`（将 Unity 缓存目录、G0 批处理编译命令与 `UnityDriveLock` + `editor.json` 兼容协议隔离在 profile 中）；
- 机器门禁脚本 `tools/verify_workflow.py`（支持 `--profile`、`--selftest` 7 项故障注入与模板泄漏检测）与最小合规夹具 `fixtures/pass-minimal/`。
