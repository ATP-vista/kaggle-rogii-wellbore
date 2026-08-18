# Codex Round 5 Report · private dev593 cloud 重放、best-of-N 迁移、预测平均

日期：2026-07-29。全轮零 Kaggle 竞赛提交、零额度探测、零 C-lockbox 访问。

## 结论先行

1. 用户随后明确授权把 dev593 ID 嵌入 private Kaggle diagnostic notebook 并执行。
   `[自测 PF-only cloud]` 六次有效自然 RNG 重放（R2–R7，R7 替代 input mount 损坏的
   R1）全部通过代码、井集合、产物与 metadata 审计；但它仅覆盖 exact R8
   `run_pf_ancc/run_pf_z` 分量，**不冒充完整 C1**。
2. `[自测 full OOF]` R1/R6 两次有效完整件 RMSE 为 `11.071636/11.294801`；K=2
   平均为 `11.050121`，比最好单次好 `0.021515`。但 R2–R5 四个新对象连续因 competition
   input 未挂载而得到 `train_wids=0`，故 full C1 的 K≥6 **未完成且不可估计**；已按停止
   规则停止重试。
3. `[自测 PF-only cloud]` 固定二分后，`pf_ancc` 的两半 RMSE 相关为
   `r=0.346187`（p=`0.501463`，Fisher 95% CI
   `[-0.647209,0.903819]`），`pf_z` 为 `r=0.885773`
   （p=`0.018826`，CI `[0.263968,0.987477]`）。两条路径方向不一致，证据不足以判定
   full-path best-of-N 是否迁移。
4. `[自测 PF-only cloud]` 六次逐行均值在两条分量上都严格优于最好单次：
   `pf_ancc 13.366038 vs 14.402415`，`pf_z 16.772843 vs 17.055528`。
5. `[自测 proxy]` 先前本地 593 井、6 次显式 PF seed 的替代诊断得到
   `corr(RMSE_A,RMSE_B)=-0.883189`，Fisher 95% CI
   `[-0.987178,-0.252890]`。在这个代理里，抽签差异表现为**两半井之间的 trade-off**，
   不支持“全局质量好坏会迁移”的 best-of-N 假设；但它也不能证明真实策略为假。
6. `[自测 proxy]` 六次逐行预测平均 RMSE `12.116767`，比最好单次
   `13.149222` 好 `1.032456`，严格触发 C3；K=2..6 仍持续改善。
7. `[推断，来自既有 paired 私测]` no-Gold 2× seed 的
   `m/m_control=1.455098 / 1.423179`；3× 为
   `2.182646 / 2.134768`。这里只报数字，不作部署决定。
8. `AGENTS.md` 的增量测量阈值已由 `<0.15` 更正为约 `0.065–0.08`；DYN 仍是
   “未证实”。
9. C5 当次情报已完整刷新；没有新候选四门全过。

## C1/C2 · private Kaggle 自然 RNG PF 分量 K=6

### 执行与审计边界

- 有效运行：PF-R2、R3、R4、R5、R6、R7；R7 是 R1 的预先声明替代。
- 原 PF-R1 V1/V2 各缺一个 competition train 文件；V3 readiness guard 连续
  13 次/120 秒均为 `missing_wells=593`，证明该 kernel object 没有挂载 competition
  input，三次均排除，不作为随机样本。
- 六次有效运行云端 code SHA 均为
  `6607ace44871a7718c95647f058849755f83072339b5eb4ed31a563f3c311f48`；
  dev593 ID SHA 均为
  `e7c6ed048b7f9e14f854c01bf978b8e7aee2bbc0673fbad448ac5e5d7d6463d0`。
- 每次 593 井、2,900,305 行、0 duplicate、0 NaN；四字段 metadata 逐项一致：
  `docker_image=dafd4ce…40b9`、GPU false、7 datasets、
  `kernel_sources=[AmgedAlfaqih/7-091-public]`；全部 private、关网。
- 没有生成或提交 competition `submission.csv`，没有 quota probe，没有 C-lockbox 访问。

完整机器审计见
`private_pf_replays/cloud_analysis/round5_cloud_pf_audit.json`，统计见
`private_pf_replays/cloud_analysis/round5_cloud_pf_c1_c2_analysis.json`。

### C1 固定二分结果

固定 seed=`20260729`，A=296 井/1,462,203 行，B=297 井/1,438,102 行。

| component | sd(A) | sd(B) | sd(full) | Pearson r | p | Fisher 95% CI |
|---|---:|---:|---:|---:|---:|---:|
| `pf_ancc` | 0.309105 | 0.491024 | 0.332866 | 0.346187 | 0.501463 | `[-0.647209,0.903819]` |
| `pf_z` | 0.192874 | 0.260786 | 0.220505 | **0.885773** | **0.018826** | `[0.263968,0.987477]` |

判读：`pf_z` 支持跨井 run-level 迁移，但 `pf_ancc` 的区间很宽且跨 0；同一完整
pipeline 的两个 PF 分量给出不一致答案，因此不得只挑正结果替 full-path 下结论。

置信度：保存字节、固定二分与相关计算为**高（>0.99）**；转移到完整 A1-noGold
为**低（约 0.30）**。证伪条件：六次有效 full-path dev593 OOF 在同一拆分上给出明确、
稳定且与上述任一分量不同的相关方向。

### C2 逐行平均结果

| component | 单次 RMSE 均值 | 最好单次 | 六次逐行均值 | vs 单次均值 | vs 最好单次 |
|---|---:|---:|---:|---:|---:|
| `pf_ancc` | 14.757117 | 14.402415 | **13.366038** | -1.391079 | -1.036377 |
| `pf_z` | 17.357325 | 17.055528 | **16.772843** | -0.584482 | -0.282685 |

全部组合的平均 RMSE 对两条分量都随 K=2→6 单调下降。固定 run 顺序的
`pf_ancc` 在 K=4 后有轻微回升，所以保留“六次平均严格获益”，不把每个前缀都描述为
单调改善。该结果仍只适用于 PF 输出，不等价于完整 kernel 加 seed 组。

## Full OOF exact C1/C2 · K=2 有效，K=6 被平台挂载故障阻断

用户授权后，六份代码完全一致的 full OOF private diagnostics 开始分三波执行。源件
`private_kernel_control_oof_arnav` 被限制到 exact dev593、强制重建特征并重训
LightGBM/CatBoost/Ridge，写出 `control_oof_arnav.parquet` 后在 submission cells 前主动停止。

首批 R1/R6 已通过终态验收：

| run | pooled RMSE | cloud elapsed to dump | parquet SHA | rows/wells |
|---|---:|---:|---|---:|
| R1 | 11.071636 | 7515.76s | `244d9894…7939` | 2,900,305 / 593 |
| R6 | 11.294801 | 7320.57s | `9e78d8fa…3a26` | 2,900,305 / 593 |

两份均满足：0 duplicate、0 NaN、exact dev593 ID SHA、云端 code SHA
`2ed4f906…32f8e`、private/关网、GPU true、8 datasets、`kernel_sources=[]`；上传 metadata
继续保持源件的 docker 字段缺席，云端终态都解析为同一实际 BYOD 镜像
`37c64f7d…d461`。日志明确在 OOF dump/complete 后才出现
`ROUND5_C1_PRIVATE_MEASUREMENT_COMPLETE_EXPECTED_STOP`，因此 Kaggle 的 `ERROR` 是设计终态，
不是训练失败。

R2/R3 在槽位释放后原样 V1 push，但两者都约 40 秒即失败；云端源码 SHA 与 metadata
仍完全一致，日志在 boundary 后报告 `C1 train_wids boundary mismatch: 0`。随后用尚未
执行的 R4/R5 新对象复核，二者再次得到同样的 `train_wids=0`。四个独立新对象连续重现，
而 metadata 仍声明 competition source，故归类为 **Kaggle competition input mount absent**，
不是模型、井 ID 或上传源码错误。四次均未进入特征构造或训练，不计入 K；按停止规则不再
创建替代对象。

因此 full OOF 的 C1 **NOT ESTIMABLE**：K=2 不满足预注册 `K≥6`，不报告两点相关系数。
可保留的 C2 局部结果是：R1/R6 逐行平均 RMSE `11.050121`，比单次均值
`11.183219` 好 `0.133097`，比最好单次 `11.071636` 好 `0.021515`。这是正方向但只有 K=2，
不能替代 K=2..6 曲线。完整审计见 `cloud_exact/round5_exact_oof_audit.json`，局部统计见
`cloud_exact/round5_partial_k2_analysis.json`。

置信度：两份有效 OOF 字节、K=2 平均计算与四份 `train_wids=0` 日志为**高（>0.99）**；
“挂载故障会持续”的判断为**中等（约 0.75）**，因为平台状态可自行恢复；full C1 策略结论
为**不可给出**。证伪条件：同 metadata/同 code SHA 的新 private run 再次看到 593 个 train
文件并完成测量；届时应继续补足到 K≥6，再计算预注册相关与置信区间。

## 本地先验代理 · 固定二分的显式 seed PF 分量

### 执行边界

执行件是本地纯 NumPy 的公开 `U=TVT+Z` PF 分量代理：

- 593 开发井、2,900,305 个 `TVT_input=NaN` 行；
- 500 particles；
- K=6，run seeds 为
  `2026072901..2026072906`；
- 每口井的实际 seed 为
  `sha256(run_seed:well)` 的首个 uint32（mask 到 signed int）；
- 二分 seed=`20260729`，A=296 井/1,462,203 行，
  B=297 井/1,438,102 行；
- 预测 parquet SHA
  `09fefd9b451e7013263643342a424ec3df5f88771a7f7e14abe9b7acfe1db358`。

它不等价于完整 R8/A1-noGold：没有重放 128-seed 在线程中的竞态、GBM/selector/Gold/DYN
全部分支，也不是 hidden-LB 输出。因此以下数字只能回答“显式 PF seed 扰动在 dev593
上的方向”，不能直接当成真实 ARM-A/ARM-B 的 private 迁移率。尤其每口井 seed 由
`run_seed:well` 独立哈希，结构上没有刻意注入跨井共享的 run-level 随机因子；所以这个
相关系数不是原 C1 问题的合格替代检验。

### 六次结果

| run | RMSE half-A | RMSE half-B | RMSE full |
|---|---:|---:|---:|
| 01 | 12.883954 | 13.413559 | 13.149222 |
| 02 | 13.583971 | 13.293682 | 13.440816 |
| 03 | 13.365458 | 13.429109 | 13.397057 |
| 04 | 14.263837 | 12.859490 | 13.585655 |
| 05 | 12.873641 | 13.754079 | 13.317479 |
| 06 | 13.382348 | 13.157919 | 13.271540 |

| 统计量 | 值 |
|---|---:|
| `sd(RMSE_A)` | 0.514695 |
| `sd(RMSE_B)` | 0.299363 |
| `sd(RMSE_full)` | 0.150256 |
| Pearson r | **-0.883189** |
| two-sided p | 0.019670 |
| Fisher 95% CI | `[-0.987178,-0.252890]` |

判读：在这个 PF 代理里，某个 run 在 half-A 变好时往往在 half-B 变差，符合井群/行特异
运气或 seed 路径 trade-off，不符合“统一全局质量因子”的方向。

置信度：

- 保存字节、固定二分、RMSE/corr 计算：**高（>0.99）**。
- 结论转移到完整 A1-noGold/真实 public→private：**很低（约 0.15）**。
- 证伪条件：取得 6 次完整 nonguard dev593 逐行预测后，若同样固定二分得到显著正相关
  （尤其 `r>0.6`），则本代理的策略判读被证伪。

## C2 · 预测平均曲线

固定 run 顺序的累计均值：

| K | 平均预测 RMSE | 对单次均值 13.360295 的变化 | 对最好单次 13.149222 的变化 |
|---:|---:|---:|---:|
| 2 | 12.633523 | -0.726772 | -0.515699 |
| 3 | 12.458781 | -0.901514 | -0.690441 |
| 4 | 12.333608 | -1.026687 | -0.815614 |
| 5 | 12.184170 | -1.176125 | -0.965052 |
| 6 | **12.116767** | **-1.243528** | **-1.032456** |

全部组合的均值也单调下降：

| K | 组合数 | 组合 RMSE 均值 | 最好组合 | 最差组合 |
|---:|---:|---:|---:|---:|
| 2 | 15 | 12.628929 | 12.459607 | 12.746393 |
| 3 | 20 | 12.375493 | 12.257565 | 12.475535 |
| 4 | 15 | 12.246810 | 12.170715 | 12.333608 |
| 5 | 6 | 12.168950 | 12.133413 | 12.213925 |
| 6 | 1 | 12.116767 | 12.116767 | 12.116767 |

代理上 K=2 已明显优于最好单次，K=5→6 仍改善约 `0.0674`，尚不能说已经完全收敛。

置信度：

- 这个 PF 代理上“平均优于单次”：**高（>0.99）**。
- 等价到完整 kernel 的“增加 PF seed 数”：**中低（约 0.55）**，因为真实 pipeline
  还有 likelihood normalization、selector、GBM、DYN 与线程非确定性。
- 证伪条件：完整 pipeline 的同井逐行 K-run 平均不再击败最好单次，或增加 seed 后因
  likelihood reweighting 产生系统性偏差。

## C3 · no-Gold seed ensemble 的配对 m 比值

C2 严格触发 C3。这里复用已经完成的两对 N=6 private hidden-path warmed-repeat，
保留每个 pass 的原始样本；用“2×/3× seed group 串行重复 selector+learned-likPF，
Gold 缺席”的分量线性口径计算。没有再启新 cloud job。

| repeat | `m_control` s/井 | `m_2x_noGold` | 2× ratio | `m_3x_noGold` | 3× ratio |
|---|---:|---:|---:|---:|---:|
| r1 | 112.609524 | 163.857854 | **1.455098** | 245.786781 | **2.182646** |
| r2 | 116.837330 | 166.280430 | **1.423179** | 249.420645 | **2.134768** |

置信度：串行工作量近似线性为**高（约 0.90）**，但这不是直接 2×/3× 分组执行。
证伪条件：两次直接 matched 2×/3× no-Gold warmed-repeat 因并行调度/缓存表现出显著
非线性，使上述 ratio 有实质变化。本报告按交接不作部署决定。

## C4 · 阈值更正

`AGENTS.md` 的“2026-07-28 出分率战略约束”已加 2026-07-29 更正：

- 六次真实 control-family LB 抽样为
  `6.566/6.524/6.446/6.565/6.577/6.503`；
- `sigma_LB=0.0501016`，两抽之差尺度 `0.0708543`；
- 专门辨认增量的工程门槛改为约 `0.065–0.08`；
- 80% power 近似每臂样本：
  `d=0.065 -> 9.3`、`d=0.08 -> 6.1`、`d=0.10 -> 3.9`；
- DYN `0.065` 只进入可测边界，仍未被证实；
- 换底座附录与对应拒绝措辞同步更新，不拿增量阈值挡底座。

置信度：样本统计计算**高**；`0.065–0.08` 是额度工程门槛而不是统计显著性的自然常数。
更多同族真实 LB 抽样若显著改变 `sigma_LB`，应重新计算。

## C5 · 当次情报

完整报告见 `C5_INTEL_SNAPSHOT.md`，摘要：

- `[公开]` 5,886 队；金/银/铜 `5.686/6.412/6.451`；
  官方页面显示我们 `6.446`、第 544；按 strict `<6.446` 计数为第 542，差异来自并列；
- 5 个今日对象全部 `PENDING`；剩余 0，未探额度；
- dateRun 第 1–11 页有记录，第 12 页 `Not found`；
- `my0705/...6-520` 当前 V3、Best `6.520 V1`，但当前源码含 Q0522、固定井/行数/
  统计签名，硬门槛 1 FAIL；
- Akiiro 当前 V10、Best `7.572 V9`，仍是 PF+beam+树模型重构，且没有声明并实测的
  hidden 锚点比值/逐井 F+c，硬门槛 2 FAIL；
- 7/7 dataset 依赖由 files 端点确认可访问；
- Recent Comments 没有新 organizer 规则/leak/overlap 合法性结论。

## 本轮明确没有做

- 没有 Kaggle 竞赛提交、没有 quota probe、没有打开或读取 C-lockbox。
- 没有把任何 private diagnostic 产物发布为 public，也没有上传独立 dataset；dev593 ID
  仅随用户明确授权的 private diagnostic notebook 上传。
- 没有启动竞赛提交路径；完整 OOF 六个 private 对象均只执行诊断边界，其中 R1/R6
  有效、R2–R5 因 competition input mount absent 被排除；连续四次后没有继续重试。
- 没有删改 metadata 四字段来绕过 push。
- 没有安装 numba 或改变本机/`.venv` 依赖状态。
- 没有直接跑新的 2×/3× seed-group cloud notebooks；C3 是既有两对完整 pass
  测量上的分量线性估计。
- 没有把 PF 代理的负相关写成对真实 public→private 迁移的最终定论，也没有决定部署。

## 主要产物

- `local_pf/round5_c1_dev593_pf_predictions.parquet`
- `local_pf/round5_c1_pf_replay_manifest.json`
- `local_pf/round5_c1_half_rmse.csv`
- `local_pf/round5_c2_cumulative_means.csv`
- `local_pf/round5_c2_all_combinations.csv`
- `local_pf/round5_c2_combination_summary.csv`
- `local_pf/round5_c1_c2_analysis.json`
- `C3_SEED_ENSEMBLE_RUNTIME.json`
- `C5_INTEL_SNAPSHOT.md`
- `NOT_EXECUTED.md`
- `private_pf_replays/cloud_analysis/round5_cloud_pf_audit.json`
- `private_pf_replays/cloud_analysis/round5_cloud_pf_c1_c2_analysis.json`
- `cloud_exact/round5_exact_oof_audit.json`
- `cloud_exact/round5_partial_k2_analysis.json`
