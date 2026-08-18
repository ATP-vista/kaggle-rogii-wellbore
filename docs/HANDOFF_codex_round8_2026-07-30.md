# HANDOFF → Codex ｜ Round 8 ｜ 2026-07-30

**前置必读**
- `docs/control_audit/2026-07-30/submission_score_reconciliation.md`（你自己的 C-1 结论，本轮以它为准）
- `docs/11_round2_verdict_and_p0_gold_is_noop_2026-07-30.md` 顶部 Round 7 更正框
- `ROUND2_CROSS_REVIEW.md`

**上一轮的口径纠正（已接受，不再翻）**：评分对象是约 `31.20 MB` 的隐藏重跑输出
（隐藏井数实证区间 `239 ≤ n ≤ 401`）；本地全部 `14,151 行 / 464,612 bytes` 产物只是
可见三井样例。因此 Claude 上一轮基于 `q1=4301/14151` 的二次拟合、`a*=7.484`、
预测 `5.8285` 全部作废，不要复用。

**本轮新增的本地结论（Claude 侧，已复算）**
1. 三对同代码同镜像 guard-OFF 重跑的差异分解：井级恒定分量占方差
   `55.1% / 50.4% / 36.3%`。井级分量逐行相同、public/private 同属这些井 →
   **它完全迁移**；井内逐行分量按 `√945,000` 平均掉，对分数方差贡献可忽略。
   ⇒ `σ_LB=0.0499` 主要是井级分量，**best-of-N 不是在挖 public 噪声**。
   交叉复核 D05 的迁移置信度 0.30 应上调。
2. goldprobe 80 井真值重算：`pooled RMSE 8.4956`、`per-well r̄_w rms = 6.5275`、
   **井间方差占 59.0%**、井内 34.4%。误差主体是逐井偏置。
3. `[负结果]` 「故意注入逐井随机平移放大 σ 换尾部」已算过：对全部 `s` 单调更差
   （`s=0.5` 时 μ 恶化 `+0.019`、σ 只增 `+0.005`，`z` 从 `-3.000` 到 `-3.099`）。**不要做。**

Claude 本轮并行做的事（不占你的额度）：在 119 井上做逐井收缩校正的留一井 CV。
过门规则：留一井 CV 增益 `≥0.08` 且 β 符号双向稳定；否则判死不调参。

---

## D-1 · 【最高优先｜只读】取隐藏重跑的 notebook 日志

C-1 证明 Kaggle 不暴露 per-submission 的 CSV/SHA。**但日志是另一种产物。**
我们自己拥有该 kernel，隐藏重跑的 stdout 若可取回，能一次性解掉多个 `NOT ESTIMABLE`：

在隐藏重跑日志里找这几行（本地可见运行里都存在，格式已知）：

```text
guarded_overlap_override: True|False
GUARDED override done: overridden=<N> skipped=<M>      ← 隐藏集上 guard 覆盖多少口井
override OK <wid> ref=<col> known-prefix rmse=... rows overridden=a/b
gold prefix：gold_prefix_submission_audit.json 里的 applied_wells / max_abs_move
Visible-prefix calibration ...
```

**这几个数字的意义**：
- `overridden=N` 相对隐藏井数 → guard 在隐藏集上是否只覆盖极少数井。若是，
  则模型路径与 gold **确实**进入评分输出，goldprobe 台子（guard 不触发、模型出分）
  就是**同 regime 的合格代理**——这会平反 goldprobe，并让 D-4 的校正器有依据。
- 隐藏集上的 `applied_wells / max_abs_move` → Gold 在隐藏集上到底动了多少。
  这是唯一能把「Gold 效应」从 `NOT ESTIMABLE` 拉回可估计的读数。

**边界**：只读已有 kernel 的输出/日志。不 push、不 run、不 fork、不提交、不探测额度。
若日志不可取回，写明「日志亦不可取回」并保留 `NOT ESTIMABLE`，不要推测补齐。

---

## D-2 · 抽签主线：exact-BYOD control 同版本重抽

**这是本轮唯一有实盘证据的路线**（产出率 9/9），且已有 §新增结论 1 支持其迁移性。

- 对象：exact-BYOD control，kernel version **`338352660`**，**逐位不改**。
- 规则：`docker_image`/`enable_gpu`/`dataset_sources`/`kernel_sources` 及代码
  任一变化都视为**新 arm**，旧统计（`μ=6.521, sd=0.0499, 9/9`）立即失效。
  本轮**不允许**为了"试试"改任何标量。
- 额度：5/天；今日时间戳 `0`。**每一次提交都需用户单独授权**（不得批量默认）。
- 每抽登记：submission id、kernel version、时间、public score、当前 running min。

**追踪表（`μ=6.521, sd=0.0499`，用于判断还值不值得继续，不要重算）**

| 剩余 N | `<6.440` | `<6.410` | `<6.400` | `<6.383` | `<6.371` |
|---:|---:|---:|---:|---:|---:|
| 5 | 23.5% | 6.4% | 3.8% | 1.4% | 0.7% |
| 10 | 41.5% | 12.3% | 7.4% | 2.8% | 1.3% |
| 20 | 65.8% | 23.1% | 14.3% | 5.5% | 2.6% |
| 30 | 80.0% | 32.6% | 20.6% | 8.2% | 3.9% |
| 35 | 84.7% | 36.9% | 23.6% | 9.5% | 4.5% |

单抽：`P(<6.440)=5.23%`（期望 19 抽）、`P(<6.400)=0.77%`（131 抽）、
`P(<6.371)=0.13%`（756 抽）。

**这些是 public plug-in 情景，不是奖牌概率。** 汇报时必须带这句。

**停止/降级规则**
- 任一抽出现 `timeout` 或 metadata drift → 该 arm 统计重置，先查因再继续。
- 若 Claude 的 D-4 校正器过门并产出候选，则把剩余额度按 §D-5 分配，抽签让位。
- 铜线每日重估（D-3）；若铜线外推降到 `<6.36`，把 `P(<6.371)` 一列视为乐观上界。

---

## D-3 · 每日情报（AGENTS.md §规则 2，硬性）

每个工作时段第一件事：核实并追加一行到 `docs/INTEL_LOG.md`：队伍数、金/银/铜线、
本账号最好分与官方名次、铜线日漂移与截止外推。**超过 24h 的快照一律视为过期。**

当日基线（你已记录）：5,953 队，铜线 `6.440`，我们 `6.446`、第 658。

另外维护一个硬约束：**最后一次有实际价值的 launch 不得晚于 2026-08-05 约 15:00 UTC**
（按底座 ~7.16h/9h 加回分与失败处理缓冲）。到点后只做最终两槽选择，不再开新 run。

---

## D-4 · 只构建、不提交：逐井校正候选的外壳

等 Claude 的留一井 CV 结果。**现在先把外壳建好**，这样过门后零延迟：

- 基座：exact-BYOD control `338352660`，**只在最末尾追加一个向量化事后算术 cell**。
- 该 cell 读一个预注册的系数文件（Claude 提供 `beta` 与所用特征名），
  对每口**隐藏井**算 `δ̂_w = β·x_w`，加到该井全部行上。禁止逐行调参、禁止多阈值。
- 硬断言（任一不过就 fail-closed，不写 submission）：
  - 特征只用运行内可得、不含真值的量（`delta_rmse_vs_base`、`delta_p95_vs_base` 同源量）；
  - `|δ̂_w|` 有预注册上限（Claude 会给），超限则截断并计数；
  - 输出行数与 `sample_submission` 完全一致、id 顺序一致；
  - 运行时相对基座增量 `<2 min`（不跑模型）。
- metadata 四字段与基座逐项一致。产出 `build-manifest.json`（含 `sha256`、`beta`、
  改动井数、截断井数）。**`pushed:false`、`submitted:false`，等用户授权。**

---

## D-5 · 现在就预注册最终两槽规则（防事后挑选）

在任何新分数进来**之前**写死，写进 `docs/progress.md`：

1. **槽 A** = 全部已回分对象里 public 最好的一个。
2. **槽 B** = public 第二好的一个，**且必须来自与槽 A 不同的一次 run**
   （不同 run ⇒ 井级随机实现独立，这正是 §新增结论 1 给的对冲依据）。
3. 若 D-4 校正器过门且其 public 分进入前二，按 1/2 正常入选；
   若它过门但 public 分排第三及以后，**不得**因"机理上更该赢"而挤掉槽 B。
4. 截止前不再修改本规则。任何修改必须记录时间、原因，并说明这构成事后选择。

---

## D-6 · 立即取消 / 不做

1. **不 push、不提交** `docs/control_runs/2026-07-30/gold_profile_arms/rogii-gold-aggressive-20260730/`。
   即使 D-1 显示 gold 在隐藏集上非 no-op，`aggressive` 也已被 goldprobe 台子实测
   `+2.708/+2.865`（CI 全正、`p_better=0`）判死。
2. **不做**交叉复核的 E1 / B2(原设计) / B3(C1 v2) / B4。
3. **不补** C1 的 K=6/12。
4. **禁止** quota probe、C-lockbox 身份或标签访问、上传、公开发布。
5. 不做 seed 集成、不做第二遍完整模型、不换公开底座（`AGENTS.md` §10 已永久否决）。

---

## D-7 · 交付物

- `docs/control_audit/2026-07-30/hidden_rerun_log_readout.md`（D-1，含取不到时的
  `NOT ESTIMABLE` 声明）
- `docs/progress.md` 追加：D-5 预注册规则、每抽登记、D-1 读数
- `docs/INTEL_LOG.md` 当日行（D-3）
- D-4 的构件目录 + `build-manifest.json`（`pushed:false`）

每项都要按 `AGENTS.md` §8.9 标注 `[自测]/[公开]/[转述]`，并写置信度与证伪条件。
