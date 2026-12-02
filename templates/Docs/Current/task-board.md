# 任务清单（Task Board）

> 活文档：M/L 级任务卡与结构化 `file_domains` Claim 登记表（S 级轻量任务无需单独建卡）。
> 状态四态分离：`已落盘` / `机器校验` / `运行或客户端实测` / `用户签收`，禁止混写。

## 进行中

### BOOTSTRAP-001 · 工作流初始接入与门禁自检

```yaml
id: BOOTSTRAP-001
title: 接入 AiAgentWorkflow（守站人工作流）并完成首次门禁校验
level: M
owner: "{{AGENT_NAME}}"
reviewers: [用户]
depends_on: []
file_domains:
  - AGENTS.md
  - Docs/**
  - opencode.jsonc
  - .opencode/skills/station-keeper-workflow/**
non_goals:
  - 不修改现有业务代码
acceptance:
  - python tools/verify_workflow.py 退出码 0（所有必需文件、链接、章节引用、权限回归与 bootstrap 证据全部通过）
evidence:
  - Docs/Current/evidence/bootstrap/README.md
  - Docs/Current/evidence/bootstrap/verify.json
rollback: "在干净工作树上执行 git revert <bootstrap_commit_sha>"
```

---

## 新建任务卡模板（复制使用）

```yaml
id: TASK-YYYY-MM-DD-001
title: 一句话描述目标
level: M # M 或 L
user_request_ref: "对应用户的原始要求（可选）"
owner: Agent名
reviewers: [用户]
depends_on: []
claim:
  owner: Agent名
  session: 会话ID
  resource: 占用的文件域或锁名
  status: active # active / released
  since: "YYYY-MM-DDTHH:MM:SS+08:00"
  expires: "YYYY-MM-DDTHH:MM:SS+08:00"
file_domains:
  - src/example/**
non_goals:
  - 明确本次不做什么
acceptance:
  - 可证伪的验收条件 1（含验证方式）
  - 可证伪的验收条件 2
evidence:
  - Docs/Current/evidence/<任务卡ID>/README.md
  - Docs/Current/evidence/<任务卡ID>/verify.json
rollback: "在干净工作树上可执行的回滚 commit 或备份路径"
```
