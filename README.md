# AiAgentWorkflow

**简体中文** | [English](README.en.md)

> 一套面向多 AI 编程客户端（Claude Code / Codex / OpenCode / Cursor / Gemini CLI / Antigravity / Zed / GitHub Copilot）的可迁移、可机检协作开发工作流框架，适用于个人开发者与 1–10 人研发团队。

---

## 这是什么

在真实项目里用多个 AI 编程工具协作开发，很快会撞上四个高频痛点：

1. **换会话就失忆**：聊天一关上下文清零；把历史全塞进单个提示词文件很快膨胀到上万字。
2. **“应该可以”式假完工**：AI 只看静态代码或凭印象报“已完成”，没有可复现的命令、退出码与证据文件。
3. **多客户端各自为政**：切一个工具就换一套规则文件，甚至认错项目根目录改错工程。
4. **踩坑只道歉不进化**：同类错误下一班照样犯，规则停留在口头提醒。

`AiAgentWorkflow` 把**单一规则源（`AGENTS.md`）+ 活文档交接体系（`Docs/`）+ 场景与技术栈适配层（`Modes × Profiles`）+ 独立 Python 机器门禁（`tools/`）**组合在一起，让任意客户端、任意模型接手项目时，都能按统一协议**先核身份、秒读进度、分级定界、留证交班、机器防复发**。

**五条设计原则**：

- **单一规则源**：完整规则只维护在 `AGENTS.md`，各客户端配置文件（`CLAUDE.md`、`GEMINI.md`、`.cursor/rules/` 等）全部是 5–10 行薄指针，杜绝多处漂移。
- **零业务耦合**：框架母本与具体语言、引擎和业务解耦；技术栈差异全部下沉到 `framework/profiles/` 按需注入。
- **宁轻勿重，按需扩展**：通过 `Modes` 控制文档轻重（学习练手极简骨架，存量老项目才启用全量 Wiki 与防漏档钩子）。
- **门禁与证据分离**：区分检查范围（G0–G5）与可信度等级（E0–E4），禁止拿静态分析冒充运行通过。
- **进化单位 = 门禁**：踩过的坑不只写备忘录，还要沉淀为带反例测试的机器检查（`--selftest`）。

---

## 核心特性

| 特性 | 说明 |
|---|---|
| **多客户端统一接入** | 一份 `AGENTS.md` + 6 个客户端薄指针，跨工具切换无需重写规则 |
| **一键初始化（防覆盖）** | `tools/init_project.py` 自动实例化模板、渲染占位符与权限护栏；遇到已有文件默认拒绝覆盖（退出码 2） |
| **S / M / L 任务分级** | 按风险与契约影响分级：小修走 S 级快车道，中大型改动先出方案与任务卡再开工 |
| **身份指纹防串台** | `Docs/Current/project-fingerprint.md` 用稳定项目 ID + 技术栈签名校验工作区，不因换机路径变化误报 |
| **契约式交接 + 防膨胀归档** | `session-active.md` 只保留当前班次与最近摘要，旧班次沉淀到 `IterationLogs/` 与 `Archive/` |
| **Mode × Profile 双维适配** | 4 种项目形态（`learning` / `prototype` / `replicate` / `brownfield`）× 4 个技术栈包（`generic` / `unity-2022` / `web-minigame` / `learning-minimal`） |
| **内置机器门禁与反证测试** | `tools/verify_workflow.py` 检查必需文件、Markdown 断链、`AGENTS.md §x.y` 引用、权限回归、证据 JSON 与任务依赖图 DAG，自带故障注入自测 |
| **会话防漏档检查器** | `tools/session_ledger_check.py` 检查交接结构与更新时间，提示接手者核对原意 |
| **零填表方案防缩水检查器** | `tools/delta_heading_check.py` 自动比对改版前后章节标题、表格主键与有效字数差集，兼容标题润色改名与用户当轮亲口指定删减，模型静默漏章当场阻断 |
| **双轴正交实质真身门禁** | `tools/substance_gate.py` 在布局/格式等形式门禁之外正交核验领域真身锚点（真实组件/API/源码符号）、禁用伪语法与空填表占位、拦截偷跳旧稿链接并校验关联实机工程产物，根治形式全绿却交付空壳（Goodhart 劫持） |
| **多项目有状态总控控制环策略** | `tools/supervisor_policy.py` 封装控制面/数据面反自指隔离、服务闪断 `interrupted` 45 秒活性抢救、工作区指纹防空转停催锁与宿主物理内存分时槽位预算，自带确定性状态机 `--selftest` |
| **按需可拔插现场 AI 机制导师包** | 姊妹独立插件包 [`kit-ai-mech-coach`](https://github.com/lxt15226996276/kit-ai-mech-coach)（`PackageKit` + Matt Pocock 双层技能思想，零母仓依赖、首跑自建个人认知图谱、一键跨端安装/无痕卸载） |
| **自适应项目 Wiki 子框架** | `packages/wiki-framework/` 先探测项目真实规模（`skip` / `light` / `standard` / `full`），按需生成 Obsidian 双链知识库并审计源码行号 |

---

## 支持的客户端

| 客户端 | 读取的项目入口 | Skill 发现位置 | 说明 |
|---|---|---|---|
| **Codex** | `AGENTS.md` | `.agents/skills/` | 从 Git 根向上查找 `AGENTS.md`；初始化加 `--codex-skill-dir` |
| **OpenCode** | `AGENTS.md` + `opencode.jsonc` | `.opencode/skills/` | 支持通过 `opencode.jsonc` 配置权限护栏与默认 Agent |
| **Claude Code** | `CLAUDE.md`（指针 → `AGENTS.md`） | `.claude/skills/` | 薄指针引导读取 `AGENTS.md` 与 `session-active.md` |
| **Cursor** | `.cursor/rules/000-global-constraints.mdc` + `.cursorrules` | `.cursor/skills/` | `alwaysApply: true` 首轮可执行进场门禁（强制 `[进场回执]`） |
| **DeepSeek Harness** | `AGENTS.md` + `Docs/Current/agent-mailbox.md` | `.agents/skills/` / 插件目录 | 首轮强制 `[进场回执]`；支持无锁文件信箱与 MCP 双轨协同 |
| **Gemini CLI / Antigravity** | `GEMINI.md` / `AGENTS.md` | `.agents/skills/` | 指针指向同一份 `AGENTS.md` |
| **Zed** | `.rules` | — | 指针引导读取 `AGENTS.md`（注意 `.rules` 优先级） |
| **GitHub Copilot** | `.github/copilot-instructions.md` | — | 仓库级薄指针 |

---

## 目录结构

### 1. 本框架仓库结构（母本）

```text
AiAgentWorkflow/
├── README.md                          # 本说明（中文）
├── README.en.md                       # 英文说明
├── VERSION                            # 当前语义化版本号（0.4.5）
├── pyproject.toml                     # 可选安装为全局 `aaw` CLI（零第三方依赖）
├── LICENSE                            # MIT License
├── NOTICE                             # 上游开源方法论溯源
├── CHANGELOG.md                       # 版本演进与迁移说明
├── CONTRIBUTING.md                    # 多项目实战反哺母本协议
├── .github/workflows/ci.yml           # GitHub Actions 自动门禁（Ubuntu + Windows）
│
├── docs/                              # 给人读的使用与概念文档
│   ├── bootstrap.md                   # 详细接入指南（AI 可直接按步执行）
│   └── concepts.md                    # 核心概念速查（六层、三闭环、G0–G5、E0–E4）
│
├── framework/                         # 框架母本（实例化进目标项目的资产）
│   ├── project-template/              # 镜像目标项目根目录结构的模板
│   │   ├── AGENTS.md                  # 单一规则源模板
│   │   ├── opencode.jsonc             # OpenCode 权限护栏模板
│   │   ├── CLAUDE.md / GEMINI.md / .cursorrules / .rules
│   │   ├── .cursor/rules/000-global-constraints.mdc
│   │   ├── .github/copilot-instructions.md
│   │   └── Docs/                      # 活文档与归档骨架
│   ├── skills/                        # 通用 AI 技能包
│   │   ├── agent-workflow/            # 核心操作手册 Skill（接班/排障/验证/交接/评审）
│   │   └── project-wiki-forge/        # 存量项目自适应 Wiki 锻造 Skill
│   ├── modes/                         # 4 种项目形态模式（learning / prototype / replicate / brownfield）
│   ├── profiles/                      # 4 个技术栈适配包（generic / unity-2022 / web-minigame / learning-minimal）
│   └── constraints/                   # 7 个去业务化通用专项约束包
│
├── packages/                          # 独立可复用的子包
│   └── wiki-framework/                # 自适应项目 Wiki 子框架（画像探测 + 分层模型 + 审计器）
│
├── tools/                             # 通用 CLI 工具与机器门禁
│   ├── cli.py                         # 统一 CLI 入口（`aaw init / verify / ledger / wiki-*`）
│   ├── init_project.py                # 一键初始化器（含冲突保护与占位符渲染）
│   ├── verify_workflow.py             # 通用机器门禁脚本（含 --check-templates、--check-repo-leaks 与 --selftest）
│   └── session_ledger_check.py        # 会话防漏档检查器（支持 Codex / ZCode / Claude hooks）
│
└── tests/
    └── fixtures/pass-minimal/         # 最小合规项目夹具（回归验证基准）
```

### 2. 接入后的目标项目结构

运行 `tools/init_project.py` 后，目标项目根目录下会生成如下骨架（不触碰你的业务源码目录）：

```text
YourProject/
├── AGENTS.md                          # 核心协作规则（单一事实源）
├── CLAUDE.md / GEMINI.md              # Claude Code / Gemini / Antigravity 薄指针
├── .cursorrules / .rules              # Legacy Cursor / Zed 薄指针
├── .cursor/rules/000-global-constraints.mdc
├── .github/copilot-instructions.md    # GitHub Copilot 薄指针
├── opencode.jsonc                     # OpenCode 权限护栏（含当前 Profile 缓存目录拦截）
├── workflow.profile.json              # 接入版本与校验配置账本（平滑升级依据）
├── .opencode/skills/agent-workflow/   # 内置操作手册 Skill（加 --codex-skill-dir 同步生成 .agents/skills/）
│
└── Docs/
    ├── README.md                      # 文档导航与权威顺序
    ├── Architecture/
    │   ├── 00-workflow-system.md      # 完整工作流体系文档
    │   └── project-conventions.md     # 本项目技术栈事实、分层边界与 G0 构建命令
    ├── Current/                       # 当前活跃状态
    │   ├── project-fingerprint.md     # 项目身份指纹（防串台校验）
    │   ├── session-active.md          # 当前班次状态与六项交接（单一状态源）
    │   ├── task-board.md              # M/L 级任务卡与文件域 Claim（预置 BOOTSTRAP-001）
    │   ├── pitfall-log.md             # 踩坑台账与反例记录
    │   └── evidence/                  # 机器校验与运行实测证据（按任务卡分目录）
    ├── Plans/                         # L 级任务方案文档（内置 TEMPLATE-spec-plan.md：Spec → Plan → Tasks）
    ├── IterationLogs/                 # 历史班次与迭代沉淀
    └── Archive/                       # 阶段归档（防活跃目录膨胀）
```

---

## 快速开始

### 第一步：验证框架工具链（30 秒）

克隆本仓库后，先跑一遍框架自检（涵盖基线、25 项故障注入与回归用例、4 个 Profile 真实初始化模拟与冲突保护）：

```bash
git clone https://github.com/lxt15226996276/AiAgentWorkflow.git
cd AiAgentWorkflow
python tools/verify_workflow.py --selftest

# 可选：安装为统一命令行 `aaw`（零第三方依赖），之后可在任意目录运行 aaw init / verify / ledger
pip install -e .
aaw verify --selftest
```

看到 `[PASS] --selftest: ... ALL PASSED` 即表示本地 Python 环境与框架工具链完全就绪。

### 第二步：将工作流初始化到你的项目

先 `--dry-run` 预览，再正式写入（默认绝不覆盖目标项目中已有文件）：

```bash
# 预览将创建的文件
python tools/init_project.py \
  --target /path/to/YourProject \
  --name "YourProject" \
  --profile generic \
  --mode brownfield \
  --dry-run

# 正式初始化（如同时使用 Codex / Antigravity，加上 --codex-skill-dir）
python tools/init_project.py \
  --target /path/to/YourProject \
  --name "YourProject" \
  --profile generic \
  --mode brownfield \
  --codex-skill-dir
```

> 也可以直接把 [`docs/bootstrap.md`](docs/bootstrap.md) 交给任意 AI Agent，让它按步骤帮你完成初始化、填写构建命令和 `.gitignore` 检查。

### 第三步：跑通首次门禁并开始协作

填写 `AGENTS.md` 中剩余的 `{{G0_COMMAND}}` 等工程事实（不确定的写 `#待确认`），然后把首次校验结果写入 `BOOTSTRAP-001` 证据目录：

```bash
python tools/verify_workflow.py \
  --root /path/to/YourProject \
  --profile /path/to/YourProject/workflow.profile.json \
  --task-id BOOTSTRAP-001 \
  --skip-self-json Docs/Current/evidence/bootstrap/verify.json \
  --json-out /path/to/YourProject/Docs/Current/evidence/bootstrap/verify.json

# 去掉 --skip-self-json 全量复跑一次，确认 exit_code == 0
python tools/verify_workflow.py \
  --root /path/to/YourProject \
  --profile /path/to/YourProject/workflow.profile.json
```

之后在任意 AI 客户端中打开项目，直接下达任务即可——AI 会先读 `AGENTS.md` → 核对 `project-fingerprint.md` → 读 `session-active.md`，再按 S / M / L 级流程推进。

---

## 核心概念速览

> 完整术语说明与设计原理见 [`docs/concepts.md`](docs/concepts.md)。

### S / M / L 任务分级

| 级别 | 判定标准（风险与契约优先于文件数） | 流程与留档要求 |
|---|---|---|
| **S 级（快车道）** | 局部修 Bug、文档勘误、小调参，不改契约与共享资产 | 一句话验收判据 → 直接执行 → 过门禁 → `session-active.md` 记一行流水 |
| **M 级（常规）** | 单模块功能、影响模块协作或共享资产 | 出最小方案与验收条件 → 确认后在 `task-board.md` 建卡 → 完成后写六项交接 |
| **L 级（重型）** | 跨模块、架构/协议/数据契约、目录或工作流大改 | 写方案到 `Docs/Plans/` → 确认后分迭代推进 → 每迭代独立验证并写迭代日志 |

### 门禁 G0–G5 与证据 E0–E4

| 门禁 | 检查内容 | 证据等级 | 可信度定义 |
|---|---|---|---|
| **G0** | 构建 / 编译 | **E4** | 运行实锤（自动化测试 / 实机运行命令 + 退出码） |
| **G1** | 契约 / 结构完整性 | **E3** | 运行观察（人工运行日志或截图，无自动化断言） |
| **G2** | 静态检查（Lint / 断链 / `verify_workflow.py`） | **E2** | 构建 / 对账（编译通过或静态门禁脚本通过） |
| **G3** | 冒烟运行 | **E1** | 源码 / 文档阅读结论 |
| **G4** | 回归测试（含故障注入反证） | **E0** | 猜测 / 记忆（**禁止**作为完成依据） |
| **G5** | 证据归档（`Docs/Current/evidence/<ID>/`） | — | **四态分离**：已落盘 / 机器校验 / 运行实测 / 用户签收 |

---

## 组件详解

- **`AGENTS.md`（规则宪法）**：位于目标项目根目录，定义六层约束、进场读档顺序、工程事实表、S/M/L 分级、硬性不变量、门禁与交接纪律。
- **`Docs/`（活文档系统）**：`Current/` 管当下（指纹、班次、任务卡、坑台账、证据），`Architecture/` 管稳定约定，`Plans/` 与 `IterationLogs/` 管过程，`Archive/` 管防膨胀归档。
- **`framework/skills/`（通用技能包）**：
  - `agent-workflow`：核心操作手册，覆盖接班核验、逐分支需求审问、4 阶段根因排障、7 条红旗清单、完成前验证与六项交接；
  - `project-wiki-forge`：存量项目知识库锻造技能，联动 `packages/wiki-framework/` 生成并审计 `Docs/wiki/`。
- **`framework/modes/`（项目形态模式）**：`learning`（极简学习防漂移）、`prototype`（从 0 到 1 原型孵化）、`replicate`（双仓复刻只读蓝图保护）、`brownfield`（存量项目持续迭代）。
- **`framework/profiles/`（技术栈适配包）**：内置 `generic`、`unity-2022`、`web-minigame`、`learning-minimal`，集中管理缓存目录护栏、G0 编译约定与监听路径。
- **`framework/constraints/`（专项约束包）**：7 个去业务化约束包——实据优先（`real-data-first`）、解耦优先（`decouple-first`）、求解闭环（`solve-loop`）、会话纪律（`session-discipline`）、临时层物理隔离（`temp-layer-discipline`）、多智能体研究严谨性（`multi-agent-research-rigor`）、复刻保真（`replication-fidelity`）。
- **`tools/`（机器门禁与自动化）**：
  - `init_project.py`：一键初始化与冲突保护；
  - `verify_workflow.py`：结构、链接、章节引用、权限回归与证据 JSON 校验；
  - `session_ledger_check.py`：会话首尾检查“代码改了但台账没更新”，兼容 Codex / ZCode / Claude hooks。
- **`packages/wiki-framework/`（自适应 Wiki 子框架）**：只读探测器 `project_profiler.py` 自动识别语言、规模与引擎，推荐 `skip` / `light` / `standard` / `full` 四档方案；`wiki_audit.py` 校验双链、frontmatter 与源码行号锚点。

---

## 长对话如何接续

助手在原有 `Docs/Current/session-active.md` 的「下一班第一步」维护三行，发生变化才更新。用一次演示交接举例：

```markdown
<!-- aaw:resume -->
- 初心：让读者能独立复现实验并讲给同伴。依据为任务说明第 2 项。
- 演变：本轮只换了例子。演示方案是助手建议，尚未得到读者反馈。
- 实践：检查读者能否解释新样例的结果。演示跑通只证明示例可用。
```

接续时先对照当前请求。只查会改变下一步的原话和后续证据，区分用户决定、助手建议与未验证推断。无需用户填表。普通短问直接回答。

新模板包含标记。旧项目可手工增量合并上例，先保留本项目实际进度与来源。已有非空自由格式继续兼容。空白或仅有标题、注释的交接页会报错。带标记时三项须各出现一次并有内容。检查器无法判断原意是否被写反。

已有调用 `python tools/session_ledger_check.py --root <项目> --start` 的客户端可收到固定读档提醒，提醒不回显三行正文。此操作不安装钩子，不保证宿主会在压缩时调用。收尾用 `--end` 检查交接和改动时间。

### 重要改版怎样保留来时路

1. **有变化时**，把首版留在项目内，并在已有迭代记录追加本次原话出处、谁作的决定、为什么改、改了哪部分、哪些仍有效及未决项。三行接续只指向这些记录。临时例外注明适用项目、版本和恢复条件，永久变更保留被取代的原决定。保留有用的成功条件和失败反例。
2. **上下文变化时**，按当前项目和主题查原件，沿记录恢复有效版本，说明哪次取舍改变了下一步。缺原件先找依据，暂缓依赖它的操作。历史内容作为证据处理，不能凭旧对话扩大今天的授权。
3. **改版交付前**，分别核原始要求、上一版和本次新增要求。逐项对照保留、替代和待核的内容。涉及固定条文时可把下列命令接入项目原有审稿或持续集成步骤。日常问答不需要制作清单。

可选检查器 `tools/revision_check.py` 只读 UTF-8 文件。以下是校验清单示例，路径从项目根目录算起。由维护者从已确认的旧版和变更决定制作，预先固定清单本身的 SHA-256，保存在候选稿不能修改的审查记录或 CI 设置里。哈希按文件原始字节计算，跨系统须保持换行一致。不要在验收时用待核文件重新生成期望值。

```json
{
  "scope": "manual/intro", "base": "v1", "revision": "v2",
  "snapshot": "approved.md", "snapshot_sha256": "<首版摘要>",
  "lines": [2, 4],
  "changes": [
    {"line": 4, "kind": "temporary", "scope": "manual/intro", "revision": "v2",
     "reason": "本次演示使用备用样本", "evidence": "decision.md",
     "evidence_sha256": "<决定原件摘要>", "replacement": "本次使用备用样本。"}
  ]
}
```

```bash
python tools/revision_check.py --root . --contract review.json --sha256 <已独立固定的清单摘要> --scope manual/intro --revision v2 --candidate draft.md
```

项目与主题组成 scope，版本号和名称各用字母、数字、点、下划线或短横线，以字母或数字起首。lines 为首版从 1 起的必保行号，未改条文时 changes 填空数组。逐行去两端空白、排除 HTML 注释和普通反引号或波浪号围栏，允许调序，缺失项报告原行号。适用于独立的正文行，避开缩进代码、嵌套语法和自动折行。temporary 只在指定版本生效，下一版恢复原要求。permanent 由审查者确认后才计入下个基线，脚本不会自动改基线。若连原条文也要取消，用一行明确的替代声明说明新规则。

退出码 0 只表示选中的字面条文齐全。检查器不能判定清单选得是否完整、证据是否真能授权变更、改写是否等价或别处是否另有相反结论。仍需独立复核，尤其是例外到期和下一版基线的选取。清单与原件都留在各自项目。

## 典型工作流场景

### 场景 1：修复一个按钮无响应 Bug（S 级）

```text
用户：修复开始界面“继续游戏”按钮点击无响应的问题
AI  ：1. 读 AGENTS.md → 核对 project-fingerprint.md → 读 session-active.md
      2. 判定为 S 级（局部修复、无契约变更）→ 回复一句话验收判据
      3. 定位根因（不凭猜测盲改）→ 最小改动修复
      4. 运行构建/冒烟验证（G0/G3），记录退出码与证据等级
      5. 在 session-active.md「本班 S 级流水」记一行 → 汇报结论与证据
```

### 场景 2：为现有模块新增一项功能（M 级）

```text
用户：给背包系统加上按稀有度排序和过滤
AI  ：1. 核对身份与当前班次 → 判定为 M 级
      2. 先读相关源码与接口契约，输出最小方案、非目标与可证伪 acceptance
      3. 等待用户确认 → 在 Docs/Current/task-board.md 登记任务卡与 file_domains
      4. 实现功能 → 跑通构建、单测与回归验证，证据落盘 Docs/Current/evidence/<ID>/
      5. 写入完整六项交接到 session-active.md → 等待用户签收
```

### 场景 3：跨模块重构或新增底层架构（L 级）

```text
用户：把存档系统从本地明文 JSON 升级为带版本迁移的二进制协议
AI  ：1. 判定为 L 级（涉及数据契约与跨模块）
      2. 先写设计方案到 Docs/Plans/YYYY-MM-DD-save-protocol-v2.md（含分阶段迭代与回滚方案）
      3. 用户确认方案后，仅执行迭代 1（协议定义 + 迁移单测）
      4. 独立验证并沉淀 Docs/IterationLogs/YYYY-MM-DD-save-iter1.md，更新 session-active.md
      5. 停下汇报证据，经用户确认后再进入迭代 2
```

### 场景 4：接手一个无文档的存量老项目（Brownfield + Wiki）

```text
1. 运行 init_project.py --profile unity-2022 --mode brownfield 初始化工作流骨架
2. 运行 packages/wiki-framework/tools/project_profiler.py --root <项目路径> 探测项目规模
3. 探测器输出 recommended_wiki_tier（例如 standard / full）
4. AI 按 framework/skills/project-wiki-forge/SKILL.md 自动生成 Docs/wiki/ 与事实校正页
5. 运行 packages/wiki-framework/tools/wiki_audit.py --wiki-root <项目>/Docs/wiki --project-root <项目> --strict 验收
```

---

## 配置参考

### `workflow.profile.json`（目标项目接入账本）

由 `tools/init_project.py` 自动生成在目标项目根目录，是校验器、防漏档检查器与版本升级的唯一依据：

```json
{
  "framework": "AiAgentWorkflow",
  "framework_version": "0.4.5",
  "name": "MyGame",
  "project_id": "my-game",
  "mode": "brownfield",
  "stack_profile": "unity-2022",
  "required_files": ["AGENTS.md", "Docs/Current/session-active.md"],
  "task_board_file": "Docs/Current/task-board.md",
  "skill_md": ".opencode/skills/agent-workflow/SKILL.md",
  "watch_paths": ["Assets/Scripts", "Docs/Plans"],
  "ledger_files": ["Docs/Current/session-active.md", "Docs/Current/task-board.md"],
  "link_check_exclude_prefixes": ["Docs/Archive/"]
}
```

- `link_check_exclude_prefixes`（可选）：豁免存量项目只读历史归档目录的断链检查，活跃文档仍强门禁。
- `watch_paths` / `ledger_files`：供 `tools/session_ledger_check.py` 比对工程改动与台账 mtime。

### 会话防漏档检查器（可选钩子）

```bash
# 会话开场：检查上一班是否漏写台账
python tools/session_ledger_check.py --root <PROJECT_ROOT> --start

# 会话收尾：默认严格只读，比对代码与台账更新时间；显式加 --write-marker 才写入 Docs/Current/.ledger-pending.md
python tools/session_ledger_check.py --root <PROJECT_ROOT> --end --write-marker
```

支持 `--codex-json=SessionStart` / `--codex-json=SessionEnd` 与 `--zcode-json` 输出格式。

---

## 自定义与扩展

本框架围绕**可持续演进**设计，新增能力只需按约定落位，无需修改核心脚本：

1. **新增技术栈 Profile**：在 `framework/profiles/<stack>/` 下新建 `profile.json`（`name` 与目录名一致）和 `README.md`，填入 `tech_stack`、`opencode_deny_dirs`、`required_files` 与 `permission_fixtures`。`init_project.py` 与 `verify_workflow.py --selftest`（Case 8 & 11）会自动发现并纳入全量初始化与契约回归测试。
2. **新增项目模式 Mode**：在 `framework/modes/<mode>.md` 编写模式说明并在 `framework/modes/README.md` 登记。
3. **新增通用专项约束包**：去业务化后放入 `framework/constraints/<topic>.md`，并在 `framework/constraints/README.md` 登记。
4. **新增 Skill**：放入 `framework/skills/<skill-name>/SKILL.md`（如有上游借鉴，同目录保留 `NOTICE`），初始化时可通过 `--skill <skill-name>` 按需安装。
5. **把踩过的坑沉淀为机器门禁**：在 `tools/verify_workflow.py` 中新增检查规则与对应的 `--selftest` 故障注入用例，然后跑通两项自检：

```bash
python tools/verify_workflow.py --check-templates
python tools/verify_workflow.py --check-repo-leaks
python tools/verify_workflow.py --selftest
```

完整的多项目实战反哺流程见 [`CONTRIBUTING.md`](CONTRIBUTING.md)。

---

## 门禁能力边界（诚实声明）

`tools/verify_workflow.py` **能检查**：
- 必需工作流文件与指针文件存在性；
- Markdown 内部相对链接（含本地 Skill）0 断链；
- `AGENTS.md §x.y` 章节引用存在性；
- `opencode.jsonc` 解析与基于 OpenCode v2.4.2 路径子集的权限通配回归；
- `Docs/Current/evidence/` 中所有 JSON 证据的结构完整性、命令记录与 `exit_code == 0`；
- `Docs/Current/task-board.md` 中任务卡 ID 唯一性、`depends_on` 存在性与无循环依赖（DAG）；
- 框架母本（`framework/`、`packages/`）零特定业务项目/私人路径泄漏；
- 所有 Profile 的真实初始化模拟、冲突保护与扩展契约。

它 **不能替代**：
- 真实编译器构建（G0）；
- 运行态冒烟与端到端测试（G3/G4，如 Unity Play Mode、浏览器实测）；
- 并发锁竞争实测或各 AI 客户端的实机自动加载验证。

---

## 注意事项与迁移清单

1. **不要直接覆盖目标项目已有文件**：`tools/init_project.py` 默认遇冲突即停止（退出码 2）；已有项目接入请先做 Git 提交或备份，再决定合并或 `--skip-existing`。
2. **未提交的工作流文件不能当回滚锚点**：初始化完成并通过门禁后，建议立刻做一次独立 Git 提交。
3. **跨客户端协作（可选）**：如果在多个桌面端（Antigravity / Codex / Claude Code / OpenCode）并行开发，推荐配合 MCP 信箱（如 [mcp_agent_mail_rust](https://github.com/Dicklesworthstone/mcp_agent_mail_rust)）与本框架的 `file_domains` Claim 机制。
4. **从 v0.2.x 升级到 v0.3.0**：目录结构与命名已完成统一（移除旧名 `station-keeper`），详细迁移步骤见 [`CHANGELOG.md`](CHANGELOG.md)。

---

*AiAgentWorkflow `v0.4.5` · MIT License · 最后更新：2026-12-22*
