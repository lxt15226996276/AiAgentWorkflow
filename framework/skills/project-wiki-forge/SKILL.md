---
name: project-wiki-forge
description: "AiAgentWorkflow 内置通用项目 WIKI 锻造技能：先运行 project_profiler.py 分析目标项目真实规模与技术栈，再按 skip/light/standard/full 自适应生成 Obsidian 双链知识库（架构/分层/调用链/开发指南/事实校正/可选脚本分层），并用 wiki_audit.py 做只读门禁审计。"
---

# project-wiki-forge（AiAgentWorkflow 内置通用版）

> **核心原则**：Wiki 是一个**按项目实况自适应裁剪的子框架**（见 `packages/wiki-framework/README.md`），绝不盲套固定目录，也不改目标项目的任何业务源码。

## 1. 触发时机

- 按 `docs/bootstrap.md` 接入存量/老项目（`mode=brownfield`）且尚未建立 `Docs/wiki/00-总览.md`；
- 用户要求把任意代码仓整理成 Obsidian 双链知识库、架构/调用链文档或脚本分层总表；
- 已有 Wiki 需要做死链、源码行号漂移与事实校正审计。

## 2. 六步执行协议

### ① 画像探测（强制前置，只读）

动手写任何 Wiki 文档前，先运行探测器摸清项目实况：

```bash
python <FRAMEWORK_ROOT>/packages/wiki-framework/tools/project_profiler.py --root <TARGET_ROOT>
```

根据输出的 `recommended_wiki_tier`（`skip` / `light` / `standard` / `full`）与 `stack`（是否双端、主要语言、已有 Wiki）向用户一句话预告产出范围与非目标：
- 若为 `skip`（空仓/冷启动/极简学习仓）：跳过建空 Wiki，告知用户待模块落地再渐进建库。
- 若已有 `Docs/wiki/00-总览.md`：**严禁覆盖重写**，改为增量补齐缺失模块或执行审计纠偏。

### ② 架构与分层裁剪

- 读取 `<FRAMEWORK_ROOT>/packages/wiki-framework/references/layer-model.md`，按项目实际技术栈裁剪职责层（例如纯前端/小游戏裁掉服务端层，纯后端裁掉 UI/表现层）。
- 先核实真实入口（`main` / `Boot` / `Awake` / `game.js` / 路由）与关键契约（配置表、协议、资源路径），输出事实表，禁止先入为主猜架构。

### ③ 生成 Obsidian 双链知识库

- 套用 `<FRAMEWORK_ROOT>/packages/wiki-framework/templates/`（`overview.md`、`page.md`、`fact-correction.md`）生成 `Docs/wiki/`：
  - 每篇必须包含 frontmatter（`tags` 含 `类型/*`、`系统/*`、`created`、`verified`）；
  - 关键结论必须附 `相对路径:行号` 源码锚点；未运行实测项标 `#待确认`；
  - 必须生成 `已核验事实与历史纠正.md`，标明核验日期与边界。
- 仅当档位为 `full`（>400 源码文件）或用户明确要求“每个脚本分层”时，才生成 `10-脚本分层/`（脚本主/兼层总表 + 方法级 CSV + 混合类解剖）。

### ④ 机器审计门禁（必须跑通）

```bash
python <FRAMEWORK_ROOT>/packages/wiki-framework/tools/wiki_audit.py \
  --wiki-root <TARGET_ROOT>/Docs/wiki \
  --project-root <TARGET_ROOT> \
  --strict
```

检查：死链为 0、frontmatter 齐全、代码围栏平衡、总览全登记无孤页、源码锚点存在且行号不越界；另抽样 5–10 个源码文件核对描述一致性。

### ⑤ 风险与止损

- 显式声明静态源码分析与运行态实测的边界；
- 同一解析/生成脚本连续失败 2 次即停，先在小样本验证再全量跑。

### ⑥ 反哺母本

若在本项目建 Wiki 过程中发现了新的语言后缀、引擎目录特征、分层误判案例或审计规则，按 `<FRAMEWORK_ROOT>/packages/wiki-framework/CONTRIBUTING.md` 去业务化反哺回 `AiAgentWorkflow`。
