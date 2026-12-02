# 通用分层模型（默认 13 层，按项目实况裁剪）

> **核心原则**：层是“职责”，不是“目录”。一个文件可以承担多个职责；脚本分主层与兼层，方法只给一个主层。
> **裁剪原则**：先跑 `tools/project_profiler.py` 看项目真实技术栈——例如纯客户端/单机项目裁掉“网络/协议”与“服务端”，纯后端裁掉“视图/UI”与“表现/特效”。

| # | 职责层 | 定义 | 通用判定信号（示例） |
|---|---|---|---|
| 1 | **入口/启动** | 进程、场景或应用启动点 | `main`、`Boot`、`Entry`、`AppInit`、`Awake/Start` |
| 2 | **流程/状态** | 大阶段推进、主循环、状态机 | `StateManager`、`FSM`、`ChangeState`、`Tick/HeartBeat` |
| 3 | **控制/编排** | 接收输入/请求并协调下游 | `Controller`、`Ctrl`、`Handler`、`OnClick`、`Dispatch` |
| 4 | **模型/数据** | 纯数据容器、状态读写与查询 | `Model`、`Data`、`State`、`DTO`、`Get/Set/Add/Remove` |
| 5 | **视图/UI** | 界面渲染、布局与交互控件 | `View`、`Window`、`Panel`、`Widget`、`Show/Hide/Render` |
| 6 | **网络/协议** | 连接、收发、编解码与消息分发 | `Network`、`Socket`、`Http`、`Rpc`、`Proto`、`SendMsg` |
| 7 | **核心领域/业务** | 项目核心玩法、规则、算法或实体 | `Domain`、`Engine`、`Combat`、`Rule`、`AI`、`Sim` |
| 8 | **表现/多媒体** | 特效、音频、相机、动画与材质 | `Effect`、`Audio`、`Camera`、`Animator`、`Shader` |
| 9 | **资源/资产** | 加载、卸载、对象池与热更新 | `Resource`、`Asset`、`Loader`、`Bundle`、`Pool` |
| 10 | **配置/静态表** | 配置解析、表格读取与校验 | `Config`、`Table`、`Reader`、`Parser`、`Schema` |
| 11 | **平台/宿主适配** | SDK、渠道、浏览器/小游戏/OS 差异 | `Platform`、`Sdk`、`Adapter`、`Bridge`、`Login/Pay` |
| 12 | **存储/持久化** | 数据库、缓存、本地存档与序列化 | `Storage`、`Db`、`Save`、`Cache`、`Repository` |
| 13 | **工具/基础设施** | 日志、事件总线、数学/集合与通用工具 | `Util`、`Helper`、`EventBus`、`Logger`、`Singleton` |

## 常见误判提醒

- `Update / Tick` 不一定是同一层，要看方法体实际在驱动状态机、渲染还是业务逻辑；
- `Manager` 不是层名（例如 `AudioManager` 属于表现层，`ResourceManager` 属于资源层）；
- 自动生成代码与第三方库必须排除在自有脚本统计之外。
