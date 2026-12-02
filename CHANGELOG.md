# Changelog

All notable changes to **AiAgentWorkflow** will be documented in this file.

## [0.3.0] - 2026-12-02

### Changed (Breaking — Directory Restructure & Unified Naming)
- **统一产品命名**：对外与内部统一使用 `AiAgentWorkflow`，移除混用的 `守站人工作流` / `StationKeeperWorkflow` / `station-keeper` 命名；核心 Skill 更名为 `agent-workflow`，体系文档更名为 `Docs/Architecture/00-workflow-system.md`，OpenCode 默认角色更名为 `workflow-agent`。
- **专业化仓库目录分层**：
  - `templates/`、`skills/`、`modes/`、`profiles/`、`constraints/` 统一归入 `framework/`；
  - `framework/project-template/` 改为**镜像目标项目根目录结构**（指针文件直接位于 `.cursor/rules/`、`.github/` 等实际位置，不再平铺在 `pointers/`）；
  - `wiki-framework/` 迁至 `packages/wiki-framework/`（独立子包，避免与顶层 `tools/` 重名）；
  - `fixtures/` 迁至 `tests/fixtures/`；
  - `BOOTSTRAP.md` 迁至 `docs/bootstrap.md`，`FEEDBACK.md` 迁至 `CONTRIBUTING.md`。

### Added
- **一键初始化器 `tools/init_project.py`**：支持 `--target` / `--name` / `--profile` / `--mode` / `--dry-run` / `--skip-existing` / `--codex-skill-dir`，默认拒绝覆盖已有文件（冲突退出码 2），自动渲染占位符、写入 Profile 缓存目录护栏与 `workflow.profile.json`。
- **统一 `aaw` CLI 与 GitHub Actions CI**：新增 `tools/cli.py` 与零依赖 `pyproject.toml`（支持 `pip install -e .` 后全局运行 `aaw init / verify / ledger / wiki-profile / wiki-audit`）；新增 `.github/workflows/ci.yml` 在 Ubuntu + Windows 上自动跑通门禁与 CLI 冒烟。
- **Spec → Plan → Tasks 模板与任务依赖图 DAG 校验**：在 `framework/project-template/Docs/Plans/` 新增 `TEMPLATE-spec-plan.md`；在 `tools/verify_workflow.py` 新增 `task-board.md` 依赖图机检（校验 ID 唯一性、幽灵依赖与循环依赖，并补齐 `--selftest` Case 12–13）。
- **`framework/profiles/generic/`**：将默认通用 Profile 实体化，并在 `tools/verify_workflow.py --selftest` 中新增 Case 8–11（全 Profile 真实初始化模拟、冲突保护反证、generic 双源防漂移、Profile 扩展契约校验）。
- **完善文档体系**：全新重写 `README.md`（附英文版 `README.en.md`）、新增 `docs/concepts.md` 术语速查与根目录 `VERSION` 文件。

### Migration from v0.2.x
已接入 v0.2.x 的下游项目若需升级到 v0.3.0：
1. 将项目内 `.opencode/skills/station-keeper-workflow/` 重命名为 `.opencode/skills/agent-workflow/`（如有 `.agents/skills/` 同步重命名）；
2. 将 `Docs/Architecture/00-station-keeper-system.md` 重命名为 `Docs/Architecture/00-workflow-system.md`，并更新指针文件与 `Docs/README.md` 中的引用；
3. 更新 `workflow.profile.json` 中的 `framework_version`（`"0.3.0"`）、`required_files` 与 `skill_md`；
4. 运行 `python <FRAMEWORK_ROOT>/tools/verify_workflow.py --root <TARGET_ROOT> --profile <TARGET_ROOT>/workflow.profile.json` 确认退出码为 0。

## [0.2.1] - 2026-12-02

### Added
- **独立可复用的 Wiki 知识库子框架（`wiki-framework/`）**：
  - 新增只读项目画像探测器 `wiki-framework/tools/project_profiler.py`：自动分析目标项目的语言分布、源码规模、引擎/双端特征与已有 Wiki 状态，推荐 `skip` / `light` / `standard` / `full` 四档自适应裁剪方案；
  - 内置去业务化通用审计器 `wiki-framework/tools/wiki_audit.py`（支持 C#/C++/JS/TS/Python/Go/Rust 源码行号锚点与死链校验）；
  - 内置通用 13 层职责模型、输出契约、质量门禁、Obsidian 模板（含 `fact-correction.md` 已核验事实与历史纠正页）及独立反哺协议 `wiki-framework/FEEDBACK.md`；
  - 内置通用技能 `skills/project-wiki-forge/SKILL.md`，开箱支持老项目自动生成与审计 `Docs/wiki/`，不再依赖本机全局目录。
- **存量项目历史归档断链豁免**：`tools/verify_workflow.py` 支持在 `workflow.profile.json` 中可选配置 `link_check_exclude_prefixes`（如 `["Docs/Archive/"]`），同时继续强门禁活跃文档。

### Changed
- `BOOTSTRAP.md` 新增 Step 4：接入老项目时自动运行 `project_profiler.py` 并按需触发 `project-wiki-forge`。
- `tools/verify_workflow.py --check-templates` 扩展扫描 `wiki-framework/`，确保零业务泄漏。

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
