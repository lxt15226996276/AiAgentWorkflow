# BOOTSTRAP.md — 将 StationKeeperWorkflow 接入目标项目

> 把本文件连同你的目标项目路径交给任意 AI Agent，即可自动完成「守站人工作流」落地与首次机器门禁自检。

## 0. 输入参数（接手前必须向用户或项目确认）

1. `TARGET_ROOT`：目标项目根目录（**禁止在外层壳目录或只读参考目录写入**）。
2. `PROJECT_NAME` / `PROJECT_ID`：项目名与稳定小写标识（例如 `my-game-unity2022`）。
3. `TECH_STACK` 与 `PROFILE`：语言/引擎技术栈（如通用项目，或 `profiles/unity-2022/profile.json`）。
4. `IS_GIT_REPO`：目标目录是否已是 Git 仓库；若非 Git 仓库，大改前必须先提示备份。

## 1. 接入执行步骤（由 AI 执行）

### Step 1：按技术栈选择 Profile 并实例化模板

- 从本框架仓的 `templates/` 复制以下文件到 `TARGET_ROOT`（**不得破坏目标项目已有源码**）：
  - `templates/AGENTS.md` → `TARGET_ROOT/AGENTS.md`
  - `templates/opencode.jsonc` → `TARGET_ROOT/opencode.jsonc`（若宿主使用 OpenCode）
  - `templates/pointers/CLAUDE.md` → `TARGET_ROOT/CLAUDE.md`
  - `templates/pointers/GEMINI.md` → `TARGET_ROOT/GEMINI.md`
  - `templates/pointers/.cursorrules` → `TARGET_ROOT/.cursorrules`
  - `templates/pointers/000-global-constraints.mdc` → `TARGET_ROOT/.cursor/rules/000-global-constraints.mdc`
  - `templates/pointers/.rules` → `TARGET_ROOT/.rules`
  - `templates/pointers/copilot-instructions.md` → `TARGET_ROOT/.github/copilot-instructions.md`
  - `templates/Docs/**` → `TARGET_ROOT/Docs/**`
  - `skills/station-keeper-workflow/SKILL.md` → `TARGET_ROOT/.opencode/skills/station-keeper-workflow/SKILL.md`（若需支持 Codex 项目自动发现，可同时镜像或链接到 `.agents/skills/station-keeper-workflow/SKILL.md`）
- 若选择了 `profiles/<stack>/`（如 `profiles/unity-2022/profile.json`），按其中的目录保护规则、G0 编译命令与驾驶锁约定替换模板中的 `{{...}}` 占位符。
- **未确定的技术栈字段一律写 `#待确认`**，不得编造。

### Step 2：检查本地 `.gitignore` 兼容性

- 确保运行时锁目录 `Docs/Current/.locks/` 已加入目标仓库 `.gitignore`。
- 若 `.gitignore` 忽略 `*.log`，请在 `Docs/Current/evidence/README.md` 写明「原始 `.log` 本地留存、同目录输出小型 `verify.json` / `g0-summary.json` 入库」。

### Step 3：固化初始基线并跑通门禁

1. 若 `TARGET_ROOT` 是 Git 仓库，建议先提交工作流初始基线（**未提交的工作流文件不得作为回滚锚点**）。
2. 使用本框架仓的校验脚本对目标项目跑通首次校验，并将结果落盘到 `TARGET_ROOT/Docs/Current/evidence/bootstrap/verify.json`：

```bash
python <FRAMEWORK_ROOT>/tools/verify_workflow.py \
  --root <TARGET_ROOT> \
  --profile <FRAMEWORK_ROOT>/profiles/<stack>/profile.json \
  --task-id BOOTSTRAP-001 \
  --skip-self-json Docs/Current/evidence/bootstrap/verify.json \
  --json-out <TARGET_ROOT>/Docs/Current/evidence/bootstrap/verify.json
```

3. 再不带 `--skip-self-json` 全量复跑一次，确认 `exit_code == 0`。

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
