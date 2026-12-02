# Profile: `web-minigame`（H5 / Canvas / 微信小游戏适配包）

> 适用于零依赖原生 JS + Canvas 2D、轻量 H5 试玩原型或微信小游戏项目。

## 验证分级建议

- **G0 / E2（逻辑冒烟）**：纯逻辑层单测/冒烟脚本（如 `node test/smoke.js`）。
- **G3 / E4（浏览器实测）**：本地静态服务器（`127.0.0.1`）+ 真实浏览器点击/帧推进/多分辨率（如 `375x667`、`320x568`）截图核验。
- **平台专项（E4）**：涉及微信小游戏 `game.json`、安全区、触控或真机存储时，必须由微信开发者工具或真机实测确认；未测项必须显式列为限制。

## 推荐搭配 Mode

- `framework/modes/prototype.md`（含 `Docs/Design/` 调研/GDD/素材选材单 与 `Docs/Testing/` 试玩证据目录）
