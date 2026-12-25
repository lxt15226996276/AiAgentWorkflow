# Changelog

## Unreleased

- Preserve the reasons behind revisions across handoffs. Optional read-only revision checks compare selected lines with a pinned snapshot and distinguish temporary exceptions from permanent replacements. Semantic review remains necessary.

- Session handoff checks now reject empty or heading-only ledgers. The new template uses a three-line goal, revision and next check in the existing session page. Legacy nonempty free-form ledgers remain supported. The optional start reminder only points to the local record. Source interpretation and actual session recovery still require independent verification.

- Optional local order and handoff checks in tools/lead_review.py. Verifies the current revision, two independent drafts when specified, limits, handoff records and evidence files. A matching packet is eligible for review only. No automatic dispatch.


All notable changes to **AiAgentWorkflow** will be documented in this file.

## [0.4.5] - 2026-12-22

### Added
- **所有权账本与安全拔桩（`tools/init_project.py`）**：初始化写入 `managed_files`（含 `sha256`、`template_sha256`、`origin`）、`preexisting_skipped` 与 `ledger_self_sha256`；新增默认预览的 `--eject [--dry-run|--apply]`，仅移除未改动的受管文件并保留既有业务文件、用户已改文件及已自定义账本；写入侧与拔桩侧均启用逐级 reparse/symlink 校验防目录联接穿透；`--skip-existing` 增量补装可刷新重新创建受管文件的哈希并在账本读写失败时 fail-closed 返回非零退出码与未登记清单。
- **模板内容漂移检测与紧缩摘要 CLI（`tools/diff_upgrade.py`、`tools/verify_workflow.py`）**：`diff_upgrade.py` 新增模板内容 SHA-256 漂移识别、`stack_profile` 回退、旧版无指纹模板 `unverifiable_legacy_template_files` 显式标记，并在缺失 `AGENTS.md` 时保留原 `--mode`/`--profile`；`verify_workflow.py` 新增 `--compact` 终端摘要（精确填充失败项 `failed_checks`），`--selftest` 扩充至 29 项故障与回归用例。

## [0.4.4] - 2026-12-22

### Added
- **碰壁五类分诊与可证伪方法论修订（`framework/constraints/solve-loop.md`、`docs/concepts.md`、`framework/project-template/Docs/Architecture/00-workflow-system.md`）**：明确 `hard_boundary` / `tool_debt` / `core_blocker` / `local_workaround` / `spec_contradiction` 五类障碍的可观测判据与唯一合法动作，并将方法论条款本身纳入 `keep / tighten / fix_tool / retire` 可证伪修订闭环（不给 S 级任务新增表单税）。
- **结构化坑单校验门禁（`framework/project-template/Docs/Current/pitfall-log.md`、`tools/verify_workflow.py`、`framework/profiles/generic/profile.json`）**：坑单模板升级为 `K-YYYY-MM-DD-001` 并新增 `客户端与模型`、`障碍类别`、`方法论处置` 三字段；`verify_workflow.py` 新增默认 `pitfall_schema_since = "2026-12-22"` 的闭集校验（兼容历史旧账，拒绝占位符、管道多选符与单段模型名），并扩充 `--selftest` 至 26 项故障注入用例。

## [0.4.3] - 2026-12-21

### Fixed
- **防伪造二进制扩展名绕过（`tools/verify_workflow.py`）**：对 `.png` / `.pdf` / `.zip` / `.jpg` / `.gif` / `.gz` 等二进制后缀先校验魔数文件头（Magic Header）及 PNG `IEND` 尾部载荷；任何将文本文件伪装成 `.png`/`.pdf` 的行为立即报 `spoofed_binary_extension` 并继续做全文脱敏扫描。
- **Git 跟踪清单与本地禁用词强校验（Fail-Closed）**：`--check-repo-leaks` 在 `.git` 存在但 `git ls-files` 执行失败时显式报 `git_ls_files_failed` 退出非 0（不再静默吞异常）；新增 `--require-forbidden-terms` 供本地发布前强制要求非空私有词表；`--selftest` 禁止在 `python -O`（断言关闭）下假绿，并扩充至 25 项故障注入用例。
- **直接脚本 `cp1252` UTF-8 兼容与 CI 逐行严格退出码**：`verify_workflow.py` 启动即重配 UTF-8 标准流并禁用 `.pyc` 字节码；`.github/workflows/ci.yml` 多命令冒烟步启用 `bash` `set -euo pipefail`；中英 `README` 自测计数与版本号统一对齐至 `0.4.3`。

## [0.4.2] - 2026-12-20

### Fixed
- **Unicode / 中文证据路径与嵌套失败标记（`W07`）**：完整解析含中文文件名的 `Docs/Current/evidence/...` 路径，并校验 `repository_gate.exit_code == 0`、`acceptance_complete == true` 与严格路径解析防 `.Docs` / 前导空格绕过。
- **全仓零回显脱敏门禁（`W08`）与 `cp1252` CLI 兼容（`W10`）**：扫描根目录全部文件（含 `NOTICE`/`LICENSE`/`CHANGELOG`），违规报告仅输出文件名、行号与规则 ID（零敏感原值回显），并在 `tools/cli.py` 与各子脚本启用 UTF-8 容错输出。

## [0.4.1] - 2026-12-20

### Added
- **`replicate` 模式 §4 可视化基线与评审维度归属**（由高保真复刻纯色底板事故复盘沉淀）：被复刻物必须有原版渲染参照图；多轨终审维度并集必须覆盖用户可见面；妥协披露=移交裁决；放行范围=取证范围；失败即门禁（指向 AgentUiUxFramework `R1_SpritelessOpaquePlates`）。
- **新约束包 `framework/constraints/replication-fidelity.md`**：复刻保真六条——可视化基线先行 / 美术来源白名单 / 评审维度并集 / 放行范围=取证范围 / 失败即门禁 / 源头取证双交付（静+动联采）。
- **全仓防泄漏门禁 `--check-repo-leaks`**：扫描 `CHANGELOG.md`、`README*`、`docs/`、`framework/`、`packages/`、`tools/`（含 `verify_workflow.py` 自身）与 `tests/`，支持外置 gitignored `local/forbidden-terms.local.txt` 与 `--forbidden-terms-file` 注入私有禁用词。

### Fixed
- **证据 JSON 严格类型与覆盖率校验（`tools/verify_workflow.py`）**：拦截 `bool`（`False`）与 `float`（`0.0`）冒充整数退出码 `0`、空白 `command`/`cwd` 及空 `commands`；输出并校验 `coverage`（`executed >= 1`、`compared >= 1`、`skipped_required == []`）。
- **初始化缺失约束静默跳过（`tools/init_project.py`）**：`manifests.json` 声明的推荐约束文件若缺失，写盘前直接报错退出非 0。
- **防漏档检查默认只读（`tools/session_ledger_check.py`）**：默认运行不写入/删除 `.ledger-pending.md`，仅显式传 `--write-marker` 时落盘标记文件。
- **纯文档仓画像纠偏（`packages/wiki-framework/tools/project_profiler.py`）**：显式区分 `docs_only`（0 源码 + 有文档）、`small_code`（1–9 源码）、`empty` 与 `code` 四类 `material_type`，不再将纯文档仓笼统标为“新建/空仓”。
- **版本号对齐**：`VERSION` 与 `pyproject.toml` 统一至 `0.4.1`。



## [0.4.0] - 2026-12-04

### Added
- **Mode × Track 二维正交解耦（打破“协作开发”钉死任务目标）**：`framework/project-template/AGENTS.md` 新增 §3.1 三条可混用作业轨道——`research`（只读研究/学习轨 R1–R4）、`design`（方案/契约轨 D1–D3）、`build`（开发/复刻轨 S/M/L + G0–G5）；项目 `Mode` 只管仓库边界与目录轻重，不再锁死任务类型。
- **辅助研究严谨性五条铁律**：新增 `framework/constraints/multi-agent-research-rigor.md` 与 `framework/project-template/Docs/Research/README.md`，强制 Caller+Callee 双端实读、否定性结论附全仓 grep 证据、行号绑定原码符号、R3 独立校验盲抽结论段（支持攒批整检 Batch R3）以及源码事实（E1）与静态推演（`#待确认`）物理隔离。
- **最低公约数无锁文件信箱**：新增 `framework/project-template/Docs/Current/agent-mailbox.md`，采用无锁消息号 `MSG-<Agent>-<HHMM>` 彻底消除多客户端并发写盘撞号问题。
- **Mode 真实实例化与多客户端 Skill 安装**：新增 `framework/modes/manifests.json`，`tools/init_project.py` 按 `--mode` 真正创建专属目录/文件与推荐约束包（`Docs/Architecture/constraints/`），并新增 `--all-client-skills` / `--skill-dir` 支持同时安装到 `.opencode/skills`、`.agents/skills`、`.cursor/skills`、`.claude/skills`。
- **母版自身宪法与下游差量升级检查**：新增母版根目录 `AGENTS.md` 与 `tools/diff_upgrade.py`（`aaw diff-upgrade --target <DIR>`）。
- **门禁强化（`tools/verify_workflow.py`）**：新增未渲染 `{{...}}` 占位符拦截、`--check-templates` 扩展覆盖 `tools/`、`--selftest` 扩至 15 项（新增 Profile `watch_paths`/`ledger_files` 契约、占位符故障注入与 Mode/多客户端 Skill 实例化回归）。

### Fixed
- **堵死“薄指针被跳过”与“只读研究豁免”漏洞**：`.cursor/rules/000-global-constraints.mdc`、`CLAUDE.md`、`GEMINI.md`、`.cursorrules`、`.rules`、`.github/copilot-instructions.md` 升级为首轮可执行进场门禁，强制回复首行输出 `[进场回执]`。
- **补齐 Profile 监听配置与防漏档绕过**：为 `generic` / `unity-2022` Profile 补齐 `watch_paths`（含 `Docs/Research`）与 `ledger_files`；`tools/session_ledger_check.py` 移除残留旧业务路径并改为优先检查主台账 `session-active.md`（防止仅改 `task-board.md` 掩盖漏交接）。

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
