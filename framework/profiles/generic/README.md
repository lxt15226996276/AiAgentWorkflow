# Profile: `generic`（默认通用适配包）

> 适用于任意编程语言、后端服务、CLI 工具、脚本库或文档仓，无特定引擎假设。

## 设计说明

- 本目录下的 `profile.json` 与 `tools/verify_workflow.py` 内置的 `DEFAULT_PROFILE` 保持严格一致（由 `--selftest` Case 10 强制校验，防止双源漂移）。
- 默认权限护栏拦截 `.git/*`、`dist/*`、`build/*` 以及破坏性 Git 命令（`git clean` / `git push` / `git reset` / `git checkout`）。
- 接入时运行：

```bash
python tools/init_project.py --target <TARGET_ROOT> --name <PROJECT_NAME> --profile generic
```
