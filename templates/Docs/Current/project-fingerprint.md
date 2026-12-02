# 项目身份 / Project Fingerprint

> 审查、分析、执行或子智能体任务启动前必须读取。用**稳定项目标识 + 技术栈签名**校验身份（不因换机 clone / git worktree 的绝对路径变化而误判停工）。

## 1. 稳定身份标识（硬校验）

| 字段 | 值 |
|---|---|
| 稳定项目 ID | `{{PROJECT_ID}}` |
| 项目名称 | `{{PROJECT_NAME}}` |
| 仓库根标记 | 同时存在 `AGENTS.md`、`Docs/Current/project-fingerprint.md` 及 `{{ROOT_MARKER}}` |
| 技术栈签名 | `{{TECH_STACK}}` |
| 协作框架 | StationKeeperWorkflow |
| 最后更新 | `{{DATE}}` |

## 2. 本机观察值（非硬性停工条件，仅作参考）

| 字段 | 观察值 |
|---|---|
| 当前开发机目录 | `{{LOCAL_PATH_OBSERVED}}` |
| Git Origin | `{{GIT_ORIGIN_OBSERVED}}` |
| 本机只读参考（如有） | `{{READONLY_REFS}}` |

## 3. 身份校验规则

1. 核对当前工作目录同时满足第 1 节的**仓库根标记**与**技术栈签名**。
2. 若当前处于外层壳目录或命中其他项目，必须停下来明确写入边界后再继续。
3. 校验输出格式（并同步勾选 `session-active.md` 的 `## 已读`）：

```text
✓ 当前项目：{{PROJECT_NAME}}（id={{PROJECT_ID}}）
```
