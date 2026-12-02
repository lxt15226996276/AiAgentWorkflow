# 项目接入指南（Bootstrap）

> 将本文件连同目标项目路径交给任意支持文件读写与命令执行的 AI Agent，或直接运行 `tools/init_project.py`，即可在 5 分钟内完成 `AiAgentWorkflow` 落地与首次机器门禁自检。

---

## 0. 接入前确认的 5 个参数

| 参数 | 说明 | 示例 |
|---|---|---|
| `TARGET_ROOT` | 目标项目根目录（**禁止**在外层壳目录或只读参考目录写入） | `D:/Projects/MyGame` |
| `PROJECT_NAME` / `PROJECT_ID` | 项目名与稳定小写标识 | `MyGame` / `my-game` |
| `MODE` | 项目形态模式（见 [`framework/modes/README.md`](../framework/modes/README.md)） | `learning` / `prototype` / `replicate` / `brownfield` |
| `PROFILE` | 技术栈适配包（见 [`framework/profiles/README.md`](../framework/profiles/README.md)） | `generic` / `unity-2022` / `web-minigame` / `learning-minimal` |
| `IS_GIT_REPO` | 目标目录是否已是 Git 仓库；若非 Git 仓库，大改前必须先提醒备份 | `true` / `false` |

---

## 1. 推荐接入方式：一行命令初始化（自动冲突保护）

使用内置初始化器 `tools/init_project.py` 先做 `--dry-run` 预览，确认无冲突后再正式写入：

```bash
# 1. 预览将要创建的文件（不写入磁盘）
python <FRAMEWORK_ROOT>/tools/init_project.py \
  --target <TARGET_ROOT> \
  --name "<PROJECT_NAME>" \
  --profile <PROFILE> \
  --mode <MODE> \
  --dry-run

# 2. 正式实例化（默认绝不覆盖已有文件；若存在冲突会以退出码 2 停止并列出清单）
python <FRAMEWORK_ROOT>/tools/init_project.py \
  --target <TARGET_ROOT> \
  --name "<PROJECT_NAME>" \
  --profile <PROFILE> \
  --mode <MODE> \
  --codex-skill-dir
```

常用可选参数：
- `--codex-skill-dir`：同时将 Skill 安装到 `.agents/skills/`（供 Codex / Gemini CLI / Antigravity 自动发现）；
- `--skill project-wiki-forge`：同时在项目中安装 Wiki 锻造 Skill；
- `--skip-existing`：仅补齐缺失文件，已存在的自定义文件原样保留。

> **冲突保护红线**：若目标项目已存在 `AGENTS.md`、`CLAUDE.md`、`Docs/` 等文件，**严禁静默覆盖**。应先确认在干净 Git 提交或本地备份上操作，再由用户决定「保留合并」还是「备份替换」。

---

## 2. 完善项目事实与 `.gitignore`

1. **填写剩余占位符**：打开 `AGENTS.md`、`Docs/Current/project-fingerprint.md` 与 `Docs/Architecture/project-conventions.md`，填入构建命令（`{{G0_COMMAND}}`）、代码根目录（`{{SOURCE_ROOT}}`）、只读参考（`{{READONLY_REFS}}`）等真实值；**不确定的字段一律写 `#待确认`，禁止编造**。
2. **检查 `.gitignore`**：
   - 将运行时锁目录 `Docs/Current/.locks/` 加入目标仓库 `.gitignore`；
   - 若 `.gitignore` 忽略 `*.log`，在 `Docs/Current/evidence/README.md` 写明「原始 `.log` 本地留存，同目录输出小型 `verify.json` 入库」。
3. **可选接入防漏档钩子**：在 `workflow.profile.json` 中配置 `watch_paths` 与 `ledger_files`，并通过 `tools/session_ledger_check.py --root <TARGET_ROOT> --start/--end` 在会话首尾防漏写台账。

---

## 3. 固化基线并跑通首次门禁

1. 若 `TARGET_ROOT` 是 Git 仓库，建议先提交工作流初始基线（**未提交的工作流文件不得作为回滚锚点**）。
2. 运行校验器并把结果写入 `Docs/Current/evidence/bootstrap/verify.json`（对应 `task-board.md` 中的 `BOOTSTRAP-001` 任务卡）：

```bash
python <FRAMEWORK_ROOT>/tools/verify_workflow.py \
  --root <TARGET_ROOT> \
  --profile <TARGET_ROOT>/workflow.profile.json \
  --task-id BOOTSTRAP-001 \
  --skip-self-json Docs/Current/evidence/bootstrap/verify.json \
  --json-out <TARGET_ROOT>/Docs/Current/evidence/bootstrap/verify.json
```

3. 再不带 `--skip-self-json` 全量复跑一次，确认 `exit_code == 0`：

```bash
python <FRAMEWORK_ROOT>/tools/verify_workflow.py \
  --root <TARGET_ROOT> \
  --profile <TARGET_ROOT>/workflow.profile.json
```

---

## 4. 存量项目自动画像与 Wiki 知识库（按实况自适应）

接入完成后，对 `TARGET_ROOT` 运行只读画像探测器：

```bash
python <FRAMEWORK_ROOT>/packages/wiki-framework/tools/project_profiler.py --root <TARGET_ROOT>
```

根据探测输出自动决策（**绝不盲建空 Wiki**）：
- **`recommended_wiki_tier == "skip"`**（新建空仓 / 极简学习仓）：跳过建库，待业务模块成型后再渐进沉淀；
- **`existing_wiki` 非空**（已有 `Docs/wiki/00-总览.md`）：**禁止覆盖**，改为按需运行 `packages/wiki-framework/tools/wiki_audit.py` 做增量审计；
- **`MODE == brownfield` 或 `recommended_wiki_tier` 为 `light` / `standard` / `full` 且无现有 Wiki**：按 [`framework/skills/project-wiki-forge/SKILL.md`](../framework/skills/project-wiki-forge/SKILL.md) 与 [`packages/wiki-framework/README.md`](../packages/wiki-framework/README.md) 生成自适应档位的 `Docs/wiki/`，并以 `wiki_audit.py --strict` 验收。

---

## 5. 客户端生效与安装边界说明（务必如实告知用户）

| 客户端 | 项目内入口 | Skill 发现位置 | 生效边界说明 |
|---|---|---|---|
| OpenCode | `AGENTS.md` + `opencode.jsonc` | `.opencode/skills/`（全局兼容 `~/.agents/skills/`） | 实机未验证前不得宣称护栏已端到端拦截 |
| Codex | `AGENTS.md`（从 Git 根向上查找） | `.agents/skills/` | 仅放在 `.opencode/skills/` 不能承诺 Codex 自动发现 |
| Claude Code | `CLAUDE.md`（薄指针） | `.claude/skills/` / `~/.claude/skills/` | 指针文本仅提示阅读，非自动全文导入 |
| Cursor | `.cursor/rules/*.mdc` + `.cursorrules` | `.cursor/skills/` / `~/.cursor/skills-cursor/` | `alwaysApply` 仅自动注入指针本身 |
| Gemini CLI / Antigravity | `GEMINI.md` / `AGENTS.md` | `.agents/skills/` / `~/.agents/skills/` | 两客户端加载细节独立，互不替代签收 |
| Zed / GitHub Copilot | `.rules` / `.github/copilot-instructions.md` | — | Zed `.rules` 可能优先于 `AGENTS.md`，须实机核对 |

> **全局目录红线**：本接入流程不会自动修改用户的全局目录（如 `~/.agents/skills/`、`~/.claude/`）；如需全局安装通用 Skill，须经用户明确确认后再执行。
