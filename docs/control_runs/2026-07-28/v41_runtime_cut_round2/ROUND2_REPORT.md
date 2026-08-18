# V41 runtime cut · Round 2 report（2026-07-28）

> 范围：执行 `docs/HANDOFF_codex_runtime_cut_round2_2026-07-28.md` 的 R5–R8。
> 本轮只做本地离线分析和 private Kaggle measurement kernels；**未作竞赛提交，未触碰 C-lockbox**。

## 结论摘要

1. **撤回“Gold 可免费删除”。** 3 口可见井的 balanced profile 命中 0 井，是因为
   `rank_margin >= 0.10` 门槛未通过，不是 Gold 结构中性。773 口 train 井的轻量代理估计
   balanced 会命中 `446/773 = 57.70%`（Wilson 95% `54.18%–61.13%`）。该比例仅是低置信度
   代理；`v41_runtime_cut_minimal_review` 必须按**预测改动候选**管理，不得作为等价件提交。
2. **隐藏形态预测具有明显 run-to-run 非确定性。** 同代码、同镜像的三次 no-gold 运行在三口
   已知真值井上的 RMSE-to-truth 为 `5.92185 / 5.71770 / 5.84222`；两两绝对分差中位数
   `0.12452`、最大 `0.20415`，均大于待解释的 `0.042`。因此现有证据足以说明
   `6.566 vs 6.524` 可以完全由抽签解释，不能把这 `0.042` 单独归因给 docker。
3. **R6 没有识别出隐藏井数，反而确认前提冲突。** pass 2..6 平台边际成本
   `m=132.827 s/井`，代入近似 `6.6h` 锚点得到 `n=175.79`，落在既有工程区间
   `[239,401]` 外。不得硬凑或收紧区间；旧的 `F + n*c` 外推继续不得作为运行时决策依据。

## R5 · Gold balanced 触发条件与 773 井代理

### 3 井精确触发逻辑

balanced profile 的硬门槛为：

- `best_gain >= 1.0`
- `best_objective <= 12`
- 三切分聚合后的 `consistency >= 0.80`
- `rank_margin >= 0.10`

任一门槛失败，`_gold_alpha` 返回 0。本次三口井其余主要门槛均通过，但
`rank_margin` 分别只有 `0.05332500097 / 0.02022516559 / 0.00042334050`，因此 balanced
选择为 `applied_wells=0`。这只证明“这三口井上没有移动”；aggressive profile 对 3/3 井
产生移动（RMSE vs anchor `3.356686`，max abs `8.3321 ft`），conservative 对 2/3 井产生
移动（RMSE `0.981867`，max abs `3.2733 ft`），直接反证 Gold 的结构中性。

### 773 口 train 井代理

离线脚本 `scripts/audit_gold_balanced_train_proxy.py` 对 773 口 train 井复用了同一三切分聚合
和上述 balanced 阈值；为控制成本，候选池只含 poly-U fits 与 carry default，**不是完整
PF/surface Gold replay**。

- 命中：`446/773 = 0.5769728331`
- Wilson 95% 区间：`[0.5418483592, 0.6113360223]`
- 单门槛通过计数：`best_objective<=12: 753`；`best_gain>=1: 634`；
  `consistency>=0.8: 560`；`rank_margin>=0.1: 678`
- 其余门槛均过、仅 margin 失败：78 井

解释边界：这个结果足以否定“从 3 井零命中推广到隐藏集零命中”，但 `57.70%` 不能当成
隐藏集或完整 Gold 的精确影响比例。完整 773 井 PF/surface replay 未做：按本轮 3 井约
153 秒的 Gold 实测线性估算，单次将超过 11 小时，不符合本轮的有界测量目标。

**置信度：** 3 井零命中的直接原因高；“删 Gold 会改变隐藏预测”中；`57.70%` 作为精确
比例低。**可证伪：** 完整、同版本的 773 井 PF/surface Gold replay 显示 balanced 仍为
0 命中，或隐藏规模同运行 paired audit 显示删除前后逐位相同。

## R6 · warmed-repeat 边际斜率

私有测量 kernel：`jinzhouli/rogii-v41-warmed-repeat-n6-20260728a`。四项 metadata 保持
`dafd4ce…40b9`、`enable_gpu=false`、原 7 个 datasets、原 Amged kernel source；测量改动为
对同样 3 口井的 selector、Gold、learned-likPF 各重复 N=6 遍并逐 pass 计时【我们的改动】。

运行在 2840 秒左右以预期旧 SHA 断言收尾；`WARMED_REPEAT_REPORT` 已在断言前写盘并打印。
上传件与云端执行件均为 45 个 code cells，拼接 code-source SHA 同为
`939664a96779066b3c0324510d870ec45b0c140590c261f6ca4c83b311e7c0fa`。云端终态 metadata
逐项确认 `dafd4ce…40b9`、GPU/Internet false、原 7 个 datasets、原 1 个 kernel source。

| 循环 | pass 1 (s/3井) | pass 2..6 中位平台 (s/3井) | pass1−平台 (s) |
|---|---:|---:|---:|
| selector | 186.697804 | 186.748213 | -0.050409 |
| Gold | 151.488177 | 150.867364 | 0.620813 |
| learned likPF | 63.076800 | 60.866782 | 2.210018 |
| **合计** | **401.262782** | **398.482360** | **2.780422** |

- `m = 398.482359735 / 3 = 132.827453245 s/井`
- `n = 3 + 22950.6/m = 175.7851`
- 以每个对齐 pass 2..6 的三循环合计计算，`m` 范围 `130.960–134.236 s/井`，对应
  `n=173.97–178.25`。这只是**同三井重复的运行内波动范围**，不是包含锚点误差和井间异质性的
  统计置信区间。
- `n=175.79` 明确落在 `[239,401]` 外。若强制使用该 `m`，锚点在 `n=239/292/401`
  对应约 `8.93/10.89/14.91h`，与“约 6.6h 且自然完成”及 A1 实际完成不能同时成立。
- 若保持 `6.6h` 与 `[239,401]`，所需平均 `m` 只能在 `57.66–97.25 s/井`，显著低于这三口
  样例井的 `132.83 s/井`。

因此本轮**不识别、不收紧 n**。三大循环内 pass-1 预热总额仅 `2.78s/3井`，不能解释旧
`F/c` 的大幅漂移；最可能失效的是“这三口样例井的平台成本等于隐藏井总体均值”或
“control 隐藏耗时精确为 6.6h”之一，线性模型在同三井的 pass 2..6 反而相当稳定。登录态
Submission Details 只有 `Succeeded · 3d ago` 与 `Score: 6.566`，没有精确隐藏运行时，故
`6.6h` 仍标 `[存疑]` 近似锚点。

**置信度：** 三井平台 `m` 与预热差额高；由此反解的 `n=175.79` 作为真实隐藏井数低；
“前提冲突、不能用当前模型判运行时”高。**可证伪：** 取得官方隐藏井数与 control 精确秒数，
并在具有代表性的隐藏规模或分层 train 井样本上测得平均 `m`，三者满足同一线性关系；若重复
实验显示 pass 2..6 平台不稳定，则本次 `m` 本身也被推翻。

## R7 · 非确定性约束落地

已写入：

- `AGENTS.md` §8 的“2026-07-28 非确定性约束”：同代码同镜像 no-gold 两跑最终预测差
  `0.318898 ft` RMSE、14151 行全变；上游 sp45 projection 差 `0.972535 ft`。
- 同条款规定跨独立运行 diff 不得用于单变量归因；必须同运行 paired，或至少 2–3 次独立
  重复并报告分布。
- `docs/progress.md` 登记 best-of-N 具有量化依据，但不构成竞赛提交授权。

同时已修正 `AGENTS.md` 内把历史 `+0.062` 写成稳定 docker 位移、把 sp45 当逐位环境指纹的
旧矛盾表述。

**置信度：高。可证伪：** 固定代码、镜像和输入的多次 nonguard 运行恢复逐位一致，并能
证明现有差异来自对比/归档错误而非模型路径本身。

## R8 · RMSE-to-truth 抽签尺度

对三口与 public sample 重复、因而有 train 真值的井（`000d7d20 / 00bbac68 / 00e12e8b`），
使用同一 no-gold 代码与同一 `dafd4ce…40b9` 镜像独立跑三遍。14151 行 pooled 结果：

| 运行 | RMSE-to-truth |
|---|---:|
| v1 | 5.9218483986 |
| v2 | 5.7177031979 |
| v3 | 5.8422219821 |

- 均值：`5.8272578595`
- 运行间样本标准差点估计：`0.1028919796`
- 两两绝对 RMSE 分差：`0.204145 / 0.079626 / 0.124519`；中位 `0.124519`
- 三次范围宽：`0.204145`
- 标准差的 χ² 95% 区间：`[0.053572, 0.646649]`（n=3，极宽）
- 对应预测间 RMSE：`0.318898 / 0.200704 / 0.246956 ft`

这里把“LB 尺度抽签方差”的点估计定义为三次 RMSE-to-truth 的样本标准差，即约
`0.103 RMSE`；用更直观的两次提交分差口径，中位绝对差约 `0.125`。两者都明显大于
`0.042`，所以 `6.566 vs 6.524` **完全可以**由 run-to-run 抽签产生。这个实验没有独立识别
docker 的平均效应，故结论是“无需 docker 即可解释”，不是“docker 效应已彻底不存在”。

**置信度：中。** 方向与数量级清晰，但只有三口井、三次运行，且这三口是 public-sample
重复井。**可证伪：** 在覆盖 773 井结构的更大 train 子集上做同配置多次独立重复，得到
RMSE-to-truth 运行间标准差约 `0.005`、且 95% 区间排除 `0.042`；或同运行严格配对实验
识别出稳定的 docker 平均位移约 `0.042`。

## 本轮明确没做

- 没有作任何竞赛提交、额度探测、C-lockbox 查看或提交。
- 没有完整重放 773 井 PF/surface Gold；R5 的 `57.70%` 是轻量候选池代理。
- 没有得到 control 隐藏运行的精确秒数；`~6.6h` 仍是近似转述/存疑锚点。
- 没有用三口井 R8 结果冒充 773 井或隐藏集的精确方差分布。
- 没有把 best-of-N 的统计依据转化成自动提交授权。

## 产物

- `gold_train_proxy/gold_balanced_train_proxy_773.csv`
- `gold_train_proxy/gold_balanced_train_proxy_summary.json`
- `r8_truth_repeats/r8_run_rmse_to_truth.csv`
- `r8_truth_repeats/r8_per_well_rmse_to_truth.csv`
- `r8_truth_repeats/r8_pairwise_differences.csv`
- `r8_truth_repeats/r8_truth_repeat_summary.json`
- `warmed-repeat/kaggle_output_v1/warmed_repeat_report.json`
- `warmed-repeat/kaggle_output_v1/rogii-v41-warmed-repeat-n6-20260728a.log`
- `warmed-repeat/cloud_pull_v1/`（云端 notebook 与 metadata）
