# 项目约定（Project Conventions）

> 本文件记录 `{{PROJECT_NAME}}`「已经确认」的工程事实与约定。未确认内容一律标注 `#待确认`，不得当成既定规则。

## 1. 项目现状

| 项 | 事实 |
|---|---|
| 项目名称 | `{{PROJECT_NAME}}` |
| 技术栈 | `{{TECH_STACK}}` |
| 代码根目录 | `{{SOURCE_ROOT}}` |
| 只读参考（如有） | `{{READONLY_REFS}}` |

## 2. 分层边界

- 业务层依赖基础设施层；基础设施层不得反向依赖业务层。
- 通用框架不承载业务语义。
- UI / 渲染层只读核心状态，不反向篡改业务逻辑。

## 3. G0 构建与测试命令

```text
{{G0_COMMAND}}
```

- 证据入库规则：若 `.gitignore` 忽略 `*.log`，原始大日志保留在本地 `Docs/Current/evidence/<任务卡ID>/`，同目录必须输出小型结构化摘要 JSON（含命令、退出码、原件哈希与可取回路径）。

## 4. 独占资源驾驶锁约定

- `{{DRIVE_LOCK_POLICY}}`

## 5. 机器门禁

- 工作流校验：`python tools/verify_workflow.py`（或指向框架仓并传入对应 `--profile`）。
