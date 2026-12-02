# AiAgentWorkflow（守站人工作流）

> **一套可接入多类型项目、由多项目实战持续反哺演进的多 AI 协作工作流框架**：用**六层约束 + 三闭环 + 证据分级（E0–E4）+ 验收门禁（G0–G5）+ 可机检校验器 + 防漏档钩子**，让每一班不同的 AI（Antigravity、Codex、Claude Code、DeepSeek、OpenCode、Cursor、Zed、Copilot）都能**先核身份、秒读进度、定界开工、留证交班、机器防复发**。

> **当前版本：`v0.2.1`**  
> **核心飞轮**：同一个唯一母本接入不同项目（学习练手 / 原型孵化 / 双仓复刻 / 存量迭代） → 老项目自动画像探测并按需生成自适应 Wiki（`wiki-framework/`） → 各项目实战沉淀去业务化反哺回母本（见 [FEEDBACK.md](FEEDBACK.md) 与 [wiki-framework/FEEDBACK.md](wiki-framework/FEEDBACK.md)） → 补门禁发版并回馈所有项目。

---

## 为什么做它（与一般 Prompt 模板的区别）

大多数 AI 协作模板只停留在“写一份规范让模型记住”，结果很快遇到四个现实问题：

1. **AI 失忆与入口膨胀**：聊天结束上下文清零；把记录全堆在单个文件里很快膨胀到上万字符。
2. **“应该可以”式假完工**：只看静态分析或自我感觉就报完成，不留可复验的命令、退出码与证据。
3. **多客户端/多模型各自为政**：切个工具就换一套规则，甚至把跨项目路径弄混改错工程。
4. **踩坑只道歉不进化**：同样的错下次照犯。

**StationKeeperWorkflow 的解法：**

- **单一规则源 + 全客户端薄指针**：所有规则只写在一个 `AGENTS.md`（完整哲学在架构体系页），`CLAUDE.md`、`GEMINI.md`、`.cursor/rules/`、`.rules`、`.github/copilot-instructions.md` 全部只做 5–10 行指针。
- **S / M / L 三级快车道**：小修走 S 级快车道（不堆重文档，但仍须过验证门禁）；中大型改动才建任务卡与计划文档。
- **门禁 G 与证据 E 分离**：明确区分 `G0–G5` 检查范围与 `E0–E4` 可信度等级，严禁拿静态检查冒充运行通过；状态强制四态分离（已落盘 / 机器校验 / 客户端实测 / 用户签收）。
- **契约式交接 + 防膨胀归档**：`session-active.md` 只保留「当前班次 + 本班 S 级流水 + 最近 1 条历史摘要」，旧班次自动沉淀到 `IterationLogs/` 与 `Archive/`。
- **进化单位 = 门禁**：内置 [tools/verify_workflow.py](tools/verify_workflow.py) 与正反例回归测试（`--selftest`），把踩过的坑变成下一次自动报红的机器检查。

---

## 仓库结构

```text
AiAgentWorkflow/
├── README.md                  # 本说明
├── LICENSE                    # MIT License
├── NOTICE                     # 上游灵感与开源许可溯源
├── CHANGELOG.md               # 版本演进记录
├── BOOTSTRAP.md               # 5 分钟接入任意新/老项目（支持 Mode × Profile）
├── FEEDBACK.md                # 多项目实战反哺框架协议
├── modes/                     # 4 种项目形态模式（learning / prototype / replicate / brownfield）
├── constraints/               # 5 个去业务化通用专项约束包（实据/解耦/闭环/会话/临时层）
├── skills/
│   ├── station-keeper-workflow/
│   │   └── SKILL.md           # 通用操作手册 Skill（接班→分级定界→排障→验证→交接→评审）
│   └── project-wiki-forge/
│       └── SKILL.md           # 内置通用 Wiki 锻造 Skill（画像探测→自适应生成→门禁审计）
├── wiki-framework/            # 独立可复用的项目知识库子框架（自适应裁剪 + 审计 + 独立反哺协议）
│   ├── README.md / FEEDBACK.md
│   ├── references/            # 通用 13 层职责模型、输出契约、质量门禁
│   ├── templates/             # 总览 / 单页 / 已核验事实与历史纠正模板
│   └── tools/                 # project_profiler.py（画像探测）+ wiki_audit.py（结构与行号审计）
├── templates/                 # 零业务耦合的通用模板（含 {{PLACEHOLDER}} 占位符）
├── profiles/                  # 技术栈适配包（generic / unity-2022 / web-minigame / learning-minimal）
├── tools/
│   ├── verify_workflow.py     # 通用机器门禁脚本（支持 --profile 与 --selftest）
│   └── session_ledger_check.py# 通用会话防漏档检查器（支持 Codex/ZCode/Claude hooks）
└── fixtures/
    └── pass-minimal/          # 最小合规项目夹具（回归验证基准）
```

---

## 快速上手

### 1. 先跑框架自检（30 秒确认工具链）

```bash
python tools/verify_workflow.py --root fixtures/pass-minimal
python tools/verify_workflow.py --selftest
```

### 2. 为你的项目接入本工作流

将 [BOOTSTRAP.md](BOOTSTRAP.md) 的内容发给任意支持读写文件与命令的 AI Agent，告诉它你的项目根目录与技术栈（如纯通用项目、或指定 `--profile profiles/unity-2022/profile.json`），AI 会按指南为你：

1. 生成项目定制的 `AGENTS.md` 与多客户端薄指针；
2. 初始化 `Docs/` 活文档骨架；
3. 按需挂载通用 Skill；
4. 用 `verify_workflow.py` 跑通首次落地自检并留档。

### 3. 配合多 Agent 通信（可选推荐）

如果你同时在多个桌面端（如 Antigravity + Codex + Claude Code + DeepSeek / OpenCode）协作，推荐接入 MCP 信箱（如 [mcp_agent_mail_rust](https://github.com/Dicklesworthstone/mcp_agent_mail_rust)）与编排驾驶舱，结合本工作流的**单驾驶锁 + 文件域 Claim** 实现跨端无复制粘贴协作。

---

## 门禁能力边界（诚实声明）

`tools/verify_workflow.py` **能检查**：
- 必需工作流文件存在性；
- Markdown 内部相对链接（含本地 Skill）0 断链；
- `AGENTS.md §x.y` 章节引用存在性（支持跳过明确标记的历史评审附录）；
- `opencode.jsonc` 解析与基于 OpenCode v2.4.2 路径子集的正则护栏回归；
- `evidence/` 中 JSON 结果的结构完整性、真实命令记录与 `exit_code == 0`；
- `templates/` 与 `skills/` 无未清理的特定业务项目泄漏。

它 **不能替代**：真实编译器（G0）、Play Mode 运行（G3）、并发锁竞争实测或各客户端实机自动加载验证。
