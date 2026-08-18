# A1 私有执行验收报告（我们的改动）

日期：2026-07-27  
私有 kernel：`jinzhouli/rogii-v41-devisualized-dynq0261-private-timed@V2`  
终态：`KernelWorkerStatus.COMPLETE`  
结论：**PASS，可供用户审阅**。未授权、也未执行竞赛提交。

V1 因当时 SOP 的旧 `>=2×` 断言主动以 `ERROR` 结束；用户随后以同族成功运行实证
撤销该条件。V2 只把验收门槛替换为 `T_200 < 9h + 同族成功锚点`，预测候选不变，
并自然运行至 `COMPLETE`。本文完全取代 V1 的旧 BLOCK 结论。

## 三项硬验收

1. **自然完成**：V2 终态 `COMPLETE`；无 `NameError`，被删除 cell 没有造成保留代码
   缺少定义。
2. **逐字节预测同一**：V2 `submission.csv` SHA-256 为
   `3aa70259ad4c4064783c42893d94d3cbc82c1c1a07597edd480c51f647ab1d01`，与目标完全一致。
3. **运行时门槛**：`F + 200c = 4.585716 h < 9h`；同族锚点是
   `jinzhouli/rogii-public-6-451-control-notebook-20260725@v1`，其 3 井 `809.406s`、
   隐藏重跑已 `COMPLETE` 并自测得分 `6.566`。本次 3 井 `924.112659s`，
   本次/锚点比值 `1.141717`（慢 `14.1717%`）。

## F/c 与逐井循环计时

- `T_total,3 = 924.112659 s`
- `T_well,3 = 237.326901 s`
- `c = 79.108967 s/井`
- `F = 686.785758 s`
- `F + 200c = 16,508.579164 s = 4.585716 h`
- `9h / T_200 = 1.962616`

固定训练侧逐井循环（均计入 `F`）：

| 循环 | 井数 | 秒 |
|---|---:|---:|
| legacy offset imputer | 773 | 45.833095 |
| legacy dense imputer | 773 | 8.912594 |
| learned plane imputer | 773 | 7.970183 |
| learned dense imputer | 773 | 7.483525 |

测试侧逐井循环（合计进入 `T_well,3`）：

| 循环 | 井数 | 秒 |
|---|---:|---:|
| ridge Savitzky-Golay | 3 | 0.021787 |
| selector PF | 3 | 120.597203 |
| projection | 3 | 0.042904 |
| learned lik-PF parallel | 3 | 29.599689 |
| learned features parallel | 3 | 5.127589 |
| learned Savitzky-Golay | 3 | 0.005081 |
| overlap probe | 3 | 0.018884 |
| guarded contact override | 3 | 0.105811 |
| gold calibration | 3 | 81.145826 |
| gold profile output（3 profiles 合计） | 3 each | 0.052835 |
| gold contact override（3 profiles 合计） | 3 each | 0.296033 |
| model-package TCN | 3 | 0.298778 |
| model-package Savitzky-Golay | 3 | 0.008762 |
| PF branch report | 3 | 0.003604 |
| DYNQ0261 applied subset | 1 | 0.002116 |

可选 oracle ladder、selector sensitivity、heel rule 报告均由 flag 禁用；
`fig_tracker_vs_truth` 只剩未调用定义，调用点已删除。完整机器可读分项见
`kaggle_output_v2/runtime_extrapolation.json`。

## 完整 diff、Markdown 头与 SHA

A1 审阅候选相对 V41 原版删除 6 个纯可视化/重报告 code cell，新增 1 个说明 cell。
新增 cell 是 `markdown`，没有 `execution_count`，不会执行、定义或修改任何变量。
V2 的 helper/summary code cell 只属于私有验收件，不在提交候选中。

- 完整预测候选 diff：`../v41_devisualized_dynq0261_review/v41_devisualized_source.diff`
- A1 审阅 notebook SHA-256：
  `b35245ed78b5b277a4859937e845c7dfd4678e1f188d88c6ec1c4f1898a69dcd`
- 完整 diff SHA-256：
  `334544813560662ab4380090321070d8205950a4e6523b0ad4d21fd88a558ab9`
- V2 私有计时 notebook SHA-256：
  `660dcdb015b496f3cb766be21d73ff4fc18c06118a04388ce0a9602cfc863d38`
- V2 `submission.csv` SHA-256：
  `3aa70259ad4c4064783c42893d94d3cbc82c1c1a07597edd480c51f647ab1d01`

## Seed 集成结案

`2×128 = 11.67h`、`3×128 = 16.18h`，均超过 9h。Seed 集成永久否决；不尝试
`2×64` 或其他缩组抢救。

## 置信度与反证

置信度：**高（0.995）**。证据来自同一私有 V2 的自然终态、下载产物、逐字节 SHA 和
不重叠计时事件。

能证明本结论错误的证据：Kaggle V2 状态记录不是 `COMPLETE`；下载的 V2 submission
重算 SHA 不等于目标；或计时事件存在重叠/漏掉仍会随隐藏井数扩展的逐井循环。
