# Wiki Framework（项目知识库子框架）

> 本目录是 `AiAgentWorkflow` 内置的**独立、可复用、按项目实况自适应裁剪**的 Obsidian Wiki 知识库子框架。
> **核心理念**：Wiki 不是死板抄目录的模板，而是**先用探测器分析实际项目画像 → 再按项目规模与技术栈动态裁剪章节与分层 → 生成可审计的双链知识库 → 实战踩坑反向反哺本子框架**。

## 1. 工作流程（分析先行，绝不盲生）

```text
1. 画像探测（只读）: python packages/wiki-framework/tools/project_profiler.py --root <TARGET_ROOT>
       ↓ 输出语言分布、源码规模、入口特征、是否含服务端/前端/引擎、推荐档位
2. 档位与分层裁剪: 按画像自动选择 light / standard / full，裁剪不适用的层（如纯前端不建服务端章）
       ↓
3. 锻造生成: 按 framework/skills/project-wiki-forge/SKILL.md 生成 Docs/wiki/（含 00-总览.md 与事实校正页）
       ↓
4. 机器审计: python packages/wiki-framework/tools/wiki_audit.py --wiki-root <WIKI> --project-root <TARGET_ROOT> --strict
       ↓
5. 实战反哺: 见 packages/wiki-framework/CONTRIBUTING.md（新语言/新引擎解析与分层规则回流母本）
```

## 2. 三档自适应规模（由 `project_profiler.py` 自动推荐）

| 档位 | 适用项目实况 | 生成内容 |
|---|---|---|
| **`skip`（不建空 Wiki）** | 空仓、新建冷启动、极简学习练习仓（源码 < 10 文件） | 跳过；仅保留 `Docs/Current/`，待模块成型后再渐进建 Wiki |
| **`light`（轻量 Wiki）** | 小型原型 / 工具 / H5 小游戏（10–80 个源码文件） | `00-总览.md` + 架构与模块页 + 关键调用链 + 开发与验证指南 + 事实校正页 |
| **`standard`（标准 Wiki）** | 中型项目（80–400 个源码文件） | 完整目录（速览/架构/模块/调用链/开发指南/维护）+ `wiki_audit.py` 源码锚点审计 |
| **`full`（全量脚本分层 Wiki）** | 大型存量/双端老项目（> 400 个源码文件或用户要求“每个脚本分层”） | Standard 全部内容 + `10-脚本分层/`（脚本主层/兼层总表 + 方法级 CSV + 混合类解剖） |

## 3. 目录结构

- `references/layer-model.md` — 通用 13 层职责模型（可按项目裁剪）
- `references/output-contract.md` — Obsidian 双链、标签、事实校正与源码锚点契约
- `references/quality-gates.md` — 机器 + 人工验收门禁
- `templates/` — `overview.md`、`page.md`、`fact-correction.md`
- `tools/project_profiler.py` — 只读项目画像探测器
- `tools/wiki_audit.py` — 通用 Wiki 结构与源码行号锚点审计器
- `CONTRIBUTING.md` — Wiki 子框架反哺协议
