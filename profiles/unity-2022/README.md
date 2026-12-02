# Unity 2022 Profile

适用于 Unity `2022.x` + C# + uGUI 项目（含兼容中文命名习惯的活文档映射，例如 `[REDACTED-PRIVATE-TERM]`）。

## 注入内容

1. **缓存目录保护**：`Library/`、`Temp/`、`obj/`、`Logs/`、`UserSettings/`（根目录与嵌套目录均在 `opencode.jsonc` 中显式拦截）。
2. **G0 编译规范**：禁止用仅含 UI 包工程的 `.sln` 冒充业务代码编译；Editor 关闭走 `-batchmode -nographics -quit` + `g0-summary.json`，Editor 打开走 `unityMCP` 或人工 Recompile。
3. **双层驾驶锁兼容协议**：Editor 在线以 `EditorPrefs` `UnityDriveLock:<ProjectName>` 为准并镜像到 `Docs/Current/.locks/editor.json`；Editor 离线以 `editor.json` 原子锁为准（拿锁前同时检查 `Temp/UnityLockfile`）。
