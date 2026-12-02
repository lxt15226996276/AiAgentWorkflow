# 项目模式（Modes）选型索引

> 同一套 `AiAgentWorkflow` 内核，按**项目的最终目的**选择不同轻重档位，避免“杀鸡用牛刀”或“该管的没管住”。

| Mode | 适用项目目的 | 核心特征与增量能力 | 推荐搭配 Profile |
|---|---|---|---|
| [`learning`](learning.md) | **个人学习 / 课程手敲 / 技术练手** | 极简入口 + 学习进度表 + 课程唯一源 + 学习红线（如反例不代写）+ 防进度漂移 | `learning-minimal`（或叠加 `unity-2022` 等） |
| [`prototype`](prototype.md) | **从 0 到 1 独立原型 / 商业想法验证** | 增加 `Docs/Design/`（调研/GDD/素材清单）+ 快速冒烟与端到端试玩验证 + 覆盖契约 | `web-minigame` / `unity-2022` / `generic` |
| [`replicate`](replicate.md) | **双仓复刻 / 深度学习旧工程全链路** | 只读蓝图仓硬保护 + 旧→新链路契约映射 + 切片开发与强门禁验收 | `unity-2022` / `generic` |
| [`brownfield`](brownfield.md) | **中大型存量项目持续迭代与交付** | 可选 `project-wiki-forge` 建/校 `Docs/wiki/` + 专项约束包 + 临时层物理隔离 + 防漏档钩子 | `unity-2022` / `generic` |

## 选型原则

1. **宁轻勿重，按需升级**：学习/练手仓先用 `learning`，演变成正式产品时再平滑升到 `prototype` 或 `brownfield`。
2. **所有 Mode 共享同一套进场协议**：无论哪种 Mode，任何客户端/模型进来第一件事都是读 `AGENTS.md` → `Docs/Current/project-fingerprint.md` → `Docs/Current/session-active.md`，干完活必须回写进度。
