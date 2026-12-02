# BOOTSTRAP.md — 将 AiAgentWorkflow（守站人工作流）接入目标项目

> 把本文件连同你的目标项目路径交给任意 AI Agent，即可自动完成「守站人工作流」落地与首次机器门禁自检。

## 0. 输入参数（接手前必须向用户或项目确认）

1. `TARGET_ROOT`：目标项目根目录（**禁止在外层壳目录或只读参考目录写入**）。
2. `PROJECT_NAME` / `PROJECT_ID`：项目名与稳定小写标识（例如 `my-game-unity2022`）。
3. `MODE`：项目形态模式（见 `modes/README.md`）：
   - `learning`：学习/手敲练习型（极简入口 + 进度表 + 防漂移，推荐搭配 `profiles/learning-minimal/profile.json`）
   - `prototype`：从 0 到 1 原型孵化型（含 `Docs/Design/` + 试玩冒烟验证）
   - `replicate`：双仓复刻/深度学习全链路型（只读蓝图仓保护 + 切片门禁）
   - `brownfield`：中大型存量项目持续迭代型（可选 `project-wiki-forge` 建/校 `Docs/wiki/` + 专项约束包 + 防漏档钩子）
4. `TECH_STACK` 与 `PROFILE`：技术栈适配包（`generic`、`profiles/unity-2022/profile.json`、`profiles/web-minigame/profile.json`、`profiles/learning-minimal/profile.json`）。
5. `IS_GIT_REPO`：目标目录是否已是 Git 仓库；若非 Git 仓库，大改前必须先提示备份。

## 1. 接入执行步骤（由 AI 执行）

### Step 0：已有文件冲突检查与保护（强制前置）

在写入任何文件前，必须先检查 `TARGET_ROOT` 是否已存在以下任意路径：
- `AGENTS.md`、`CLAUDE.md`、`GEMINI.md`、`.cursorrules`、`.cursor/rules/`、`.rules`、`.github/copilot-instructions.md`、`opencode.jsonc`
- `Docs/`、`.opencode/skills/station-keeper-workflow/`

**冲突处理规则**：
1. 若目标已存在旧规则、任务卡或交接文档：**严禁静默覆盖**；先列出冲突清单并做本地备份（或确认在 Git 干净提交上操作），再与用户确认采用「合并保留原有条目」还是「备份后替换」。
2. 若存在无法自动合并的自定义约束冲突，**立即停下来向用户报告**。

### Step 1：按技术栈选择 Profile 并实例化模板

- 在完成 Step 0 冲突检查后，从本框架仓复制以下文件到 `TARGET_ROOT`：
  - `templates/AGENTS.md` → `TARGET_ROOT/AGENTS.md`
  - `templates/opencode.jsonc` → `TARGET_ROOT/opencode.jsonc`（若宿主使用 OpenCode）
  - `templates/pointers/CLAUDE.md` → `TARGET_ROOT/CLAUDE.md`
  - `templates/pointers/GEMINI.md` → `TARGET_ROOT/GEMINI.md`
  - `templates/pointers/.cursorrules` → `TARGET_ROOT/.cursorrules`
  - `templates/pointers/000-global-constraints.mdc` → `TARGET_ROOT/.cursor/rules/000-global-constraints.mdc`
  - `templates/pointers/.rules` → `TARGET_ROOT/.rules`
  - `templates/pointers/copilot-instructions.md` → `TARGET_ROOT/.github/copilot-instructions.md`
  - `templates/Docs/**` → `TARGET_ROOT/Docs/**`（含 `Docs/Current/task-board.md` 中的 `BOOTSTRAP-001` 任务卡）
  - **完整复制 Skill 目录（含许可溯源）**：`skills/station-keeper-workflow/`（含 `SKILL.md` 与 `NOTICE`） → `TARGET_ROOT/.opencode/skills/station-keeper-workflow/`（若需支持 Codex 项目自动发现，可同时复制到 `.agents/skills/station-keeper-workflow/`）。
- 若选择了 `profiles/<stack>/`（如 `profiles/unity-2022/profile.json`），将其中的引擎缓存目录（`Library/`、`Temp/`、`obj/`、`Logs/`、`UserSettings/`）、G0 编译命令与驾驶锁约定写入 `AGENTS.md`、`opencode.jsonc` 和 `Docs/Architecture/project-conventions.md`（不改变 `Docs/` 标准文件名）。
- 在 `TARGET_ROOT/workflow.profile.json` 落盘接入账本（记录 `"framework": "AiAgentWorkflow"`、`"framework_version": "0.2.0"`、`"mode"`、`"stack_profile"`、`required_files`、`watch_paths`、`ledger_files`），作为后续校验与平滑升级的唯一依据。
- 若 `MODE == learning` 且选用 `profiles/learning-minimal/profile.json`：只需实例化极简骨架（`AGENTS.md`、`CLAUDE.md`、`GEMINI.md`、`workflow.profile.json`、`Docs/Current/project-fingerprint.md`、`Docs/Current/session-active.md` 及课程进度表），不强行塞入重型架构目录。
- 若 `MODE == brownfield`（存量老项目）且缺少代码知识库：推荐在接入完成后按需调用跨项目 Wiki 技能（如 `project-wiki-forge`）在 `Docs/wiki/` 生成 Obsidian 双链知识库与事实校正页。
- **未确定的技术栈字段一律写 `#待确认`**，不得编造。

### Step 2：检查本地 `.gitignore` 兼容性

- 确保运行时锁目录 `Docs/Current/.locks/` 已加入目标仓库 `.gitignore`。
- 若 `.gitignore` 忽略 `*.log`，请在 `Docs/Current/evidence/README.md` 写明「原始 `.log` 本地留存、同目录输出小型 `verify.json` / `g0-summary.json` 入库」。

### Step 3：固化初始基线并跑通门禁

1. 若 `TARGET_ROOT` 是 Git 仓库，建议先提交工作流初始基线（**未提交的工作流文件不得作为回滚锚点**）。
2. 使用本框架仓的校验脚本对目标项目跑通首次校验，并将结果落盘到 `TARGET_ROOT/Docs/Current/evidence/bootstrap/verify.json`（与 `Docs/Current/task-board.md` 中的 `BOOTSTRAP-001` 对应）：

```bash
python <FRAMEWORK_ROOT>/tools/verify_workflow.py \
  --root <TARGET_ROOT> \
  --profile <FRAMEWORK_ROOT>/profiles/<stack>/profile.json \
  --task-id BOOTSTRAP-001 \
  --skip-self-json Docs/Current/evidence/bootstrap/verify.json \
  --json-out <TARGET_ROOT>/Docs/Current/evidence/bootstrap/verify.json
```

3. 再不带 `--skip-self-json` 全量复跑一次，确认 `exit_code == 0`。

### Step 4：老项目/存量代码自动画像探测与 Wiki 生成（按实况自适应）

接入完成后，对 `TARGET_ROOT` 运行内置画像探测器（只读）：

```bash
python <FRAMEWORK_ROOT>/wiki-framework/tools/project_profiler.py --root <TARGET_ROOT>
```

根据探测结果自动决策（绝不盲建空 Wiki）：
1. **`recommended_wiki_tier == "skip"`**（新建空仓 / `learning` 极简仓）：跳过建 Wiki，待业务模块成型后再渐进沉淀。
2. **`existing_wiki` 非空**（项目已有 `Docs/wiki/00-总览.md`）：**禁止覆盖**，改为按需运行 `<FRAMEWORK_ROOT>/wiki-framework/tools/wiki_audit.py --wiki-root <TARGET_ROOT>/Docs/wiki --project-root <TARGET_ROOT>` 做增量审计。
3. **`MODE == brownfield` 或 `recommended_wiki_tier` 为 `light` / `standard` / `full` 且无现有 Wiki**：按内置技能 `skills/project-wiki-forge/SKILL.md` 与 `wiki-framework/` 自动生成自适应档位的 `Docs/wiki/`（含 `00-总览.md` 与 `已核验事实与历史纠正.md`），并以 `wiki_audit.py --strict` 验收。

## 2. 客户端生效与安装边界说明（务必如实告知用户）

| 客户端 | 项目内入口 | Skill 发现位置 | 备注 |
|---|---|---|---|
| OpenCode | `AGENTS.md` + `opencode.jsonc` | `.opencode/skills/`（全局兼容 `~/.agents/skills/`，项目优先） | 实机未验证前不得宣称护栏已端到端拦截 |
| Codex | `AGENTS.md`（从 Git 根向上查找） | `.agents/skills/` | 仅放在 `.opencode/skills/` 不能承诺 Codex 原生自动发现 |
| Claude Code | `CLAUDE.md`（指针） | `.claude/skills/` / `~/.claude/skills/` | 指针文本仅提示阅读，非自动全文导入 |
| Cursor | `.cursor/rules/*.mdc` + `.cursorrules` | `.cursor/skills/` / `~/.cursor/skills-cursor/` | `alwaysApply` 仅自动注入指针本身 |
| Gemini CLI / Antigravity | `GEMINI.md` / `AGENTS.md` | `.agents/skills/` / `~/.agents/skills/` | 两客户端加载细节独立，互不替代签收 |
| Zed / Copilot | `.rules` / `.github/copilot-instructions.md` | — | Zed `.rules` 可能优先于 `AGENTS.md`，须实机核对 |

> **全局安装原则**：本 `BOOTSTRAP.md` 不自动修改用户全局目录（如 `~/.agents/skills/`、`~/.claude/`）；如需全局安装通用 Skill，须由用户明确授权后再执行。
