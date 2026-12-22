# 坑清单（Pitfall Log）

> 当场登记，不靠记忆。同类错误第二次出现 → 升级为 L 级并必须沉淀为机器门禁/检查脚本；跨项目通用坑 → 抽回框架仓 `AiAgentWorkflow`。

## 登记模板

```markdown
## K-YYYY-MM-DD-001 <一句话标题>

- **客户端与模型**：如 codex / model-id（必填，禁止留空）
- **障碍类别**：`hard_boundary` | `tool_debt` | `core_blocker` | `local_workaround` | `spec_contradiction`
- **现象**：看到了什么异常
- **根因**：为什么会发生（定位到具体层：感知/判断/执行/协作/环境）
- **影响面**：波及哪些文件/模块
- **反例**：如果规则无效或回退，在什么输入下必然报红
- **防再犯门禁**：新增的检查脚本 / 规则 diff
- **方法论处置**：`keep` | `tighten` | `fix_tool` | `retire`（说明验证或修订了哪条判据/门禁）
- **证据**：日志或任务卡链接
- **状态**：已修 / 观察中
```
