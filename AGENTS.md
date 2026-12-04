# AGENTS.md — AiAgentWorkflow（母版仓库开发与反哺宪法）

> 本文件约束在 **`AiAgentWorkflow` 框架母版仓库** 内工作的所有 Agent（不分客户端与模型）。
> 下游项目的模板位于 `framework/project-template/AGENTS.md`；请勿混淆两者。

## 1. 进场必读（严禁跳过）

1. 本文件（`AGENTS.md`）。
2. `CONTRIBUTING.md` — 多项目实战反哺五步协议与归属层级。
3. `README.md` 与 `CHANGELOG.md` — 当前版本与架构边界。
4. 回复首行输出 `[进场回执] 轨道: research/design/build | 仓: AiAgentWorkflow | 证据等级: E0-E4`。

## 2. 硬性不变量

1. **零业务泄漏**：`framework/`、`packages/`、`tools/`（除黑名单定义外）严禁出现任何特定业务项目名、个人磁盘绝对路径、内网 IP 或账号。
2. **单一事实源**：`framework/profiles/generic/profile.json` 必须与 `tools/verify_workflow.py` 的 `DEFAULT_PROFILE` 保持完全一致。
3. **不破坏下游兼容**：改动默认校验规则或模板前，必须评估存量下游项目（`workflow.profile.json`）兼容性。
4. **进化单位 = 门禁**：每新增一条约束或修复一个漏洞，必须同步在 `tools/verify_workflow.py` 的 `--selftest` 补充故障注入反证用例。

## 3. 交卷硬门禁（缺一不可）

修改本仓库任何文件后，报“完成”前必须实跑并给出真实退出码（全 0 才算通过）：

```bash
python tools/verify_workflow.py --check-templates
python tools/verify_workflow.py --selftest
```

禁止擅自 `git push` 或打 tag；修改完成后输出 `git diff --stat` 与验证结果等待用户签收。
