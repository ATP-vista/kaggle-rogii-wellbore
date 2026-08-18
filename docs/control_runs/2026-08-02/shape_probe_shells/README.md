# Round 11 S2 bend-shrink carriers — 2026-08-02

本目录保存三个代码逐字节相同、但 Kaggle 私有 ref / run / `scriptVersionId` 相互独立的
S2 bend-shrink 载体。冻结来源为 Round 10 的 `a=-0.55,c=+1` S2 壳；只改
`id/title/code_file`，未改 notebook bytes、参数或 metadata 四字段。

| draw | kernel ref | V1 scriptVersionId | submission id | 云端审计 |
|---:|---|---:|---:|---|
| 1 | `jinzhouli/rogii-round11-s2-neg055-draw-1-20260802` | `339591613` | `55175426` | `draw_1/cloud_audit_v1.json` PASS |
| 2 | `jinzhouli/rogii-round11-s2-neg055-draw-2-20260802` | `339591650` | `55175431` | `draw_2/cloud_audit_v1.json` PASS |
| 3 | `jinzhouli/rogii-round11-s2-neg055-draw-3-20260802` | `339593485` | `55175436` | `draw_3/cloud_audit_v1.json` PASS |

共同冻结 notebook SHA-256：
`692091fcb33ed5fecd511ab8d6df746b1ac8454772a8cd6dbd0d0acf351f3378`。
三份可见 3 井输出 SHA-256 均为
`de16ae4999fb7a3265fbb83ab2dcc8301fabf6d963576c8f1c415a0ffcb290af`；这只证明
可见载体一致，不能外推 hidden output 相同。

共同 fail-closed 结果：14,151/14,151 行施加；`K=200`；
`rms(v_raw)=38.08153421233887`；`mean(u)=-3.21e-17`；`RMS(u)=1`；
`<u_S2,u_S1>/n=-3.21e-17`；组合差值最大 CSV 误差 `2.73e-12 ft`；原 58 cells
逐 cell 不变；四项 metadata 全保真。S2 后处理增量分别为
`0.089927/0.089201/0.101298s`，远低于 2 分钟门槛。

分数边界：批后只做过一次无分数字段的官方注册读取，三条当时均为 `PENDING`；随后按
用户 `2026-08-02` 14:40Z 的出分通知做一次 target-ID 回分，三条为
`6.544/6.603/6.515` 且均 `COMPLETE`，private score 为空。冻结分析见
`../round11_score_readout_20260802.md`。
