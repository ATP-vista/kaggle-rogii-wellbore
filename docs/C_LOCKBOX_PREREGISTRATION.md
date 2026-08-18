# C-lockbox 预注册声明（benchmark-excluded redraw）

状态：**CONTAMINATED / NOT CONFIRMATORY（名单仍 SEALED / 未开启）**  
预注册日期：2026-07-25  
权威锁箱名单：`data/processed/C_LOCKBOX_DO_NOT_PEEK.json`  
权威开发名单：`data/processed/C_DEVELOPMENT_WELLS_593.json`  
SHA-256 清单：`data/processed/C_LOCKBOX_SPLIT_SHA256SUMS.txt`

## 2026-07-30 confirmatory 状态更正

GOLDPROBE 两次均从全部 `773` 口训练井抽取评测井并读取 TVT，没有先应用 dev593
allowlist。在当前 `dev593 + C180 = 773` 的预注册定义下，这使 C 的 confirmatory
身份失效；状态统一改为 **`CONTAMINATED / NOT CONFIRMATORY`**。

本次只做聚合协议判定：**没有读取锁箱名单、没有追溯被抽中的 C 身份、没有加载或输出
C 标签**。名单文件继续 sealed，也不得为追溯污染而打开。GOLDPROBE 产物只保留为带
scope 标签的探索性 bytes，不能用于 confirmatory claim。

## 2026-07-26 赛季使用状态说明

当前预计：**本赛季不启用，继续 NOT CONFIRMATORY / NA**。最终候选 A/B 均为公开
引擎；本地没有这些 final-stack 引擎的同口径 OOF，因此无法满足下方“开启条件”
第 1 条，也不能对 C 作有效的候选确认。该状态说明不修改、不放宽任何预注册
门槛；若截止前仍没有冻结候选的权威 593 井同口径 OOF，C 将保持未开启至赛季
结束。此次只追加状态说明，未读取锁箱名单、未加载锁箱井真值或预测、未评分。

## 本次重抽与旧 C 作废原因

旧 C 使用 seed `20260725`，直接从全部 773 井抽取 180 井。[自测] 复核发现，
其中 31 井已经属于历史 150 井 benchmark（A-tune 15 井、B-heldout 16 井）。
因此旧 C 已被既往 benchmark 开发污染，不能承担最终确认职责，现正式作废。

旧文件没有删除，已原样归档：

- `data/processed/archive/2026-07-25/C_LOCKBOX_DO_NOT_PEEK__RETIRED_benchmark-overlap-31__sha256-9a839f53.json`
- `docs/archive/2026-07-25/C_LOCKBOX_PREREGISTRATION__RETIRED_benchmark-overlap-31__sha256-312b6e3b.md`
- `src/archive/2026-07-25/create_lockbox__RETIRED_samples-all-773__sha256-58a2c01a.py`

## 新拆分的固定定义

历史 benchmark 的唯一来源是
`data/processed/gate2_features_w773_sample2026_p500_s8_benchmark_oof_per_well.csv`
中的 `well,split` 两列；本次不读取对应 pickle，不读取 TVT、特征或预测。

1. [自测] 全部训练井：773；
2. [自测] 剔除历史 benchmark 150 井后，候选池：623；
3. 固定新 seed：`2026072501`；
4. 从排序后的 623 井候选池无放回均匀抽取 180 井作为新 C-lockbox；
5. [自测] 候选池余下 443 井，加历史 benchmark 150 井，组成 593 井开发集；
6. 新 C 与历史 benchmark 的交集必须恒为 0。

固定名单摘要：

- C-lockbox `well_ids_sha256`：
  `3e7d5e6b218178f7fd40d16e517ac220467f099cfc60b64f8e44696b2bacb2c5`
- 593 开发集 `well_ids_sha256`：
  `e7c6ed048b7f9e14f854c01bf978b8e7aee2bbc0673fbad448ac5e5d7d6463d0`

## B-heldout 退役声明

B-heldout 已被以下五组实验查看，正式退役为开发集，不再承担最终 held-out
职责：

1. Gate2 blend；
2. seed sweep；
3. selector；
4. G3.2；
5. P1。

## 开启条件

C 只允许开启一次，而且必须同时满足：

1. 候选已经在权威 593 井开发集上完成同口径 OOF；
2. 相对同口径 gate3 基线的按井 bootstrap 95% CI 下界大于 0；
3. pooled RMSE 改善至少 0.15 ft；
4. catastrophic well 数量不增加（固定阈值：per-well RMSE ≥ 20 ft）；
5. 相对 Track A control 的逐行误差相关系数小于或等于 0.85；
6. 运行时间、内存、失败井和 fallback 均满足 Kaggle 9 小时离线约束；
7. 所有超参数的选择集合与选择时间已经写入候选报告；
8. 候选代码和预测已冻结，开启后不因 C 结果进行任何调参。

## 开启与作废

- 任何开发评估必须先按权威 593 名单筛井，再加载真值或预测；禁止对新 C
  中任何候选井出分。
- 开启时必须生成不可覆盖的 `data/processed/C_LOCKBOX_OPENED.json`，
  记录候选名、代码/预测 SHA-256、时间和唯一一次结果。
- 无论结果好坏，首次开启后本 C 立即作废，不能再次作为确认集。
- 若开启前条件未满足，候选报告中的 C 项必须写 `SEALED / NA`。
- 若开启后继续调整模型，调整后的模型没有最终 holdout 证据，必须明确标注。

## 统计边界与重大判断

本 C 是程序性锁箱，不是统计意义上从未接触过的纯净 holdout：此前已有覆盖
全部 773 井池的聚合 OOF 报告。本次重抽只能保证自本预注册起，历史 benchmark
井不会进入 C，且 C 不再参与候选开发。

重大判断：新拆分满足当前 P0 的 benchmark-excluded C-lockbox 定义。  
置信度：高。  
反证条件：历史 benchmark 权威名单不是上述 CSV 的 150 个唯一 `well`，训练井
权威全集不是当前 `data/raw/train` 的 773 个唯一水平井文件，或任一验证不变量
（大小、互斥、并集、哈希、确定性）失败。
