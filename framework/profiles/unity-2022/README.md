# Unity 2022 Profile

适用于通过 `tools/init_project.py` 或 `docs/bootstrap.md` 接入的全新 Unity `2022.x` + C# + uGUI 项目（与 `framework/project-template/` 标准文件名完全一致，开箱通过校验）。

> 若项目采用自定义或中文命名的 `Docs/` 文件（例如 `任务清单.md`），请在项目本地维护自己的 `workflow.profile.json` 覆盖 `required_files` 与 `task_board_file`，勿直接修改通用 Profile。

## 注入内容

1. **缓存目录保护**：`Library/`、`Temp/`、`obj/`、`Logs/`、`UserSettings/`（根目录与嵌套目录均在 `opencode.jsonc` 中显式拦截）。
2. **G0 编译规范**：禁止用仅含 UI 包工程的 `.sln` 冒充业务代码编译；Editor 关闭走 `-batchmode -nographics -quit` + `g0-summary.json`，Editor 打开走 `unityMCP` 或人工 Recompile。
3. **双层驾驶锁兼容协议**：Editor 在线以 `EditorPrefs` `UnityDriveLock:<ProjectName>` 为准并镜像到 `Docs/Current/.locks/editor.json`；Editor 离线以 `editor.json` 原子锁为准（拿锁前同时检查 `Temp/UnityLockfile`）。
