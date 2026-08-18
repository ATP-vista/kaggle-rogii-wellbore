# Round 8 D-4 well-correction shell

状态：`GATE_FAILED / SHELL ONLY / DO NOT PUSH`

本目录以 exact-BYOD control `338352660` 为基座，保留原 58 个 cell，只追加一个
向量化逐井事后算术 cell。119/156-well LOOCV 的实测增益为 `-0.0099 ft`、目标
`r̄_w` 的 LOOCV R² 为 `-0.0404`，未通过预注册的 `>=0.08 ft` 门槛。系数状态已冻结为
`GATE_FAILED`；运行时会先移走 scorable `submission.csv`，再显式报错，不能产生
可提交文件。

以下是原预注册门槛，现已失败；不得换特征、搜阈值、非线性调参或改回
`APPROVED_LOOCV`：

- leave-one-well CV 增益 `>=0.08 ft`；
- beta 符号双向稳定；
- 特征仅来自运行内无真值的
  `delta_rmse_vs_base` / `delta_p95_vs_base`；
- 预注册单一 `clip_abs_ft`，不做阈值扫描或逐行调参。

构建命令：

```bash
.venv/bin/python scripts/build_round8_d4_well_correction_shell.py
```

边界：`pushed:false`、`submitted:false`。本目录不授权 cloud push/run 或竞赛提交。

置信度：`>0.999`，针对“当前构件逐 cell 保留 exact-BYOD 基座、只追加一个 cell、
metadata 四字段相等，且 pending/approved 两条本地冒烟路径符合 fail-closed 设计”。

证伪条件：重新计算显示源 cells 有任一变化、四项 metadata 任一不等、pending 路径仍
遗留 `submission.csv`，或 approved 路径改变行数/ID 顺序、产生 NaN/Inf、耗时
`>=120s`。真实 hidden 运行时与收益未执行，不能由本地三井冒烟证明。
