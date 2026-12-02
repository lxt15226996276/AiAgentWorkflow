# 技术栈适配包（Profiles）

> 框架核心（`framework/project-template/`、`framework/modes/`、`framework/constraints/`、`framework/skills/`）坚持**零业务、零特定引擎假设**；所有引擎/语言相关细节均沉在 `framework/profiles/` 中按需注入。

| Profile | 适用技术栈 | 说明 |
|---|---|---|
| [`generic`](generic/README.md) | 通用项目 / 任意语言 / 文档仓 | 与 `tools/verify_workflow.py` 内置默认配置严格对齐 |
| [`unity-2022`](unity-2022/README.md) | Unity 2022.x + C# + uGUI | Unity 缓存目录护栏、G0 编译命令、并发驱动锁（`UnityDriveLock`） |
| [`web-minigame`](web-minigame/README.md) | H5 / Canvas 2D / 微信小游戏 | Node 冒烟 + 本地静态服务浏览器实测 + 微信开发者工具边界 |
| [`learning-minimal`](learning-minimal/README.md) | 个人学习 / 跟课手敲仓 | 极简跨客户端入口 + 进度防漂移，无重型架构负担 |
