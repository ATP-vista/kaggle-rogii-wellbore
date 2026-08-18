# C-lockbox 预注册声明

状态：**SEALED / 未开启**  
预注册日期：2026-07-25  
井名单：`data/processed/C_LOCKBOX_DO_NOT_PEEK.json`

## 目的与边界

本锁箱从全部 773 口训练井的排序后井 ID 中，以固定 seed `20260725`
无放回均匀抽取 180 井。抽样过程只读取文件名，不读取标签、特征或预测。
其余 593 井作为后续开发集。

这不是统计意义上从未接触过的纯净 holdout：Gate2、seed sweep、selector、
G3.2 和 P1 已经报告过覆盖同一 773 井池的聚合 OOF 结果。因此 C 只能提供
“自 2026-07-25 起停止继续窥视”的程序性约束，不能消除既往信息。

旧 B-heldout 已因 Gate2 blend、seed sweep、selector、G3.2、P1 多次查看而
正式退役为开发集，不再承担最终确认职责。

## 开启条件

C 只允许开启一次，而且必须同时满足：

1. 候选已经在 593 井开发集上完成同口径 OOF；
2. 相对同口径基线的按井 bootstrap 95% CI 下界大于 0；
3. pooled RMSE 改善至少 0.15 ft；
4. catastrophic well 数量不增加（固定阈值：per-well RMSE ≥ 20 ft）；
5. 相对 Track A control 的逐行误差相关系数小于或等于 0.85；
6. 运行时间、内存、失败井和 fallback 均满足 Kaggle 9 小时离线约束；
7. 所有超参数的选择集合与选择时间已经写入候选报告；
8. 候选代码和预测已冻结，开启后不因 C 结果进行任何调参。

## 开启与作废

- 开启时必须生成不可覆盖的 `data/processed/C_LOCKBOX_OPENED.json`，
  记录候选名、代码/预测 SHA-256、时间和唯一一次结果。
- 无论结果好坏，首次开启后本 C 立即作废，不能再次作为确认集。
- 若开启前条件未满足，候选报告中的 C 项必须写 `SEALED / NA`。
- 若开启后继续调整模型，调整后的模型没有最终 holdout 证据，必须明确标注。
