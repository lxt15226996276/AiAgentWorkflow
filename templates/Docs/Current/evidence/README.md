# 验证证据目录（Evidence）

本目录用于存放任务验收的结构化校验摘要与运行证据（G0 构建摘要、G1/G2 静态对账 JSON、G3 冒烟截图/录屏摘要、测试报告等）。

## 1. 目录与命名规范

- 按任务卡建子目录：`Docs/Current/evidence/<任务卡ID>/`
- 每个证据子目录必须包含：
  - `README.md`：说明命令原文、运行环境、门禁 G、证据等级 E（E0–E4）与未验证边界。
  - `verify.json` / `g0-summary.json`：机器可读的结构化校验结果（须含 `task_id`、`timestamp`、`evidence_level`、`exit_code`、`commands`）。

## 2. 大日志与 `.gitignore` 规则

- 若项目 `.gitignore` 忽略 `*.log`，原始大日志保留在本地同目录不入库，同目录必须产出小型摘要 JSON（含命令、退出码、原件 SHA-256 哈希与本机可取回路径）。
- **严禁造假**：所有证据只记录当下真实重跑结果与真实时间戳，严禁补造历史实测记录。
