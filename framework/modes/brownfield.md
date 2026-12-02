# Mode: `brownfield`（存量中大型项目持续迭代型）

> 适用于：已开发过半或上线维护中的中大型工程，日常工作涵盖新章节/新功能拓展、活动/演示版、性能优化与 Bug 修复。

## 1. 核心目标

在庞大存量代码与多客户端接力环境下，做到**不猜旧逻辑、不改坏存量、不漏写台账、不把临时演示代码混进正常修复**。

## 2. 推荐增量能力

1. **知识库托底（内置 `packages/wiki-framework` 自适应生成）**：首次接入存量项目时，先运行 `python <FRAMEWORK_ROOT>/packages/wiki-framework/tools/project_profiler.py --root <TARGET_ROOT>` 分析项目真实规模与技术栈，再按内置 `framework/skills/project-wiki-forge/SKILL.md` 在 `Docs/wiki/` 生成/校验 Obsidian 双链知识库（含 `00-总览.md` 与 `已核验事实与历史纠正.md`），并用 `packages/wiki-framework/tools/wiki_audit.py` 做源码锚点审计。
   - 若存量项目存在只读的历史归档目录（如 `Docs/Archive/`），可在 `workflow.profile.json` 配置 `"link_check_exclude_prefixes": ["Docs/Archive/"]`，排除历史断链干扰，同时保持活跃文档强门禁。
2. **专项约束包必装**：接入 `framework/constraints/` 下的 5 个通用约束包（`real-data-first`、`decouple-first`、`solve-loop`、`session-discipline`、`temp-layer-discipline`）。
3. **防漏档机械钩子**：接入 `tools/session_ledger_check.py`，在会话开场（`--start`）与收尾（`--end`）自动检查代码改动与台账更新时间，拦截“改了代码没回写台账”。
4. **大文件与资产红线**：禁止直读超大序列化资产文件，先搜索定位再局部读取。
