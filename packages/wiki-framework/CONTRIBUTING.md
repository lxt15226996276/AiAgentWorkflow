# Wiki Framework 反哺协议

> 与主框架 [`CONTRIBUTING.md`](../../CONTRIBUTING.md) 同频：每个老项目/新项目在生成与维护 `Docs/wiki/` 时踩过的坑、总结出的语言先验与审计规则，去业务化后反哺回 `packages/wiki-framework/`。

## 可反哺的 4 类资产

1. **项目画像规则（`tools/project_profiler.py`）**：新增语言后缀、引擎目录特征（如 Unreal / Godot / Rust / Monorepo）、新的忽略目录（构建产物/第三方依赖）。
2. **分层先验与反例（`references/layer-model.md`）**：新增跨项目通用的职责层判定信号与常见误判案例。
3. **Wiki 审计规则（`tools/wiki_audit.py`）**：新增源码锚点正则、多类文件归属校验、过期统计检测。
4. **文档模板与维护机制（`templates/`）**：例如从存量实战提炼出的 `fact-correction.md`（已核验事实与历史纠正页），防止过期文档误导后续 AI。

## 反哺红线

- 严禁把具体项目的类名、绝对路径、业务名词写进 `packages/wiki-framework/` 或 `framework/skills/project-wiki-forge/`；
- 每次反哺后必须运行 `python tools/verify_workflow.py --check-templates` 验证零业务泄漏。
