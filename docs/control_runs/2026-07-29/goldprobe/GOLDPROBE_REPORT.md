# GOLDPROBE 报告 · gold 三档在留出训练井上的配对打分

> ⚠️ **2026-07-30 第三方审阅更正（本警告优先于下文原始结论）：**
> 构件从 competition `train/` 所见的全部 `773` 口井随机抽 `80` 口，而当前划分为
> dev593+C180；`[自测]` 单次完全避开 C 的概率仅 `1.600844×10^-10`。
> 因此下文“零 C-lockbox 访问”不成立，当前结果只能视为
> **C-contaminated、pre-branch 的探索性证据**；“gold 线已探完”与 oracle
> “约 `1.16` 可提取价值”均已撤回。不要打开 C 身份追溯污染范围。
> 完整审阅、反证条件与下一步见 `docs/10_codex_third_party_review_2026-07-30.md`。

日期：2026-07-29（UTC）。**零竞赛提交、零额度探测；当时记录的“零 C-lockbox
访问”已由上方 2026-07-30 更正撤回。**

## 结论先行

1. **`aggressive` 必须否决。** 两个独立 80 井样本一致：比 `balanced` 差
   `+2.71 / +2.87` RMSE，井级 bootstrap CI `[+1.32,+4.26]` / `[+1.68,+4.04]`，
   `p_better=0`。机理清楚：它多打的那 49/58 口井 base 本来就不差
   （`7.30/7.75`），被它推到 `11.18/11.34`，即 **`+3.87/+3.59`**。
   这个幅度是任何残余偏差的 6–13 倍，不是噪声。
2. **gold 的自我验证统计对"这次修正会不会有帮助"没有预测力。**
   119 口可识别位移的井里，帮到的 vs 帮倒忙的中位数几乎相同：
   `gain 2.17/1.96`、`consistency 1.00/1.00`、`rank_margin 0.0194/0.0154`、
   `best_score 1.50/1.41`。`α=0.36` 时只有 `42/119` 口被改善。
3. **逐井最优 α 中位数为 `-0.046`**，54% 的井要负 α，只有 22% 想要 `α>0.36`。
   全局 α 曲线最优乘数为 `0.02 / 0.00`——本台子上任何正向修正都是净损失。
4. ⚠️ **本台子复现不出 LB 上那 `0.97`。** `balanced - base` 在两次分别为
   `+0.468`（CI `[+0.004,+1.022]`）与 `+0.021`（CI `[-0.671,+0.735]`），
   而隐藏集实测是 `-0.97`。**这是一个未解决的矛盾，因此本报告对
   `balanced vs off` 不作结论**；只有 `aggressive vs balanced` 的判决被认为可用，
   理由见下。

## 执行边界与审计

- 源件：我们实际抽签的对象
  `jinzhouli/rogii-arnav-control-byod-pin-20260728a@v1`
  （notebook SHA `d3f8258e24ef…cb90`）。
- 改动仅两处：add-only prologue 造影子竞赛根；11 处数据根字面量重定向。
  其余 pipeline 逻辑零改动，diff 见 `notebook_code.diff`。
- 四字段 metadata 逐项未改：`docker_image=37c64f7d…d461`、`enable_gpu=true`、
  8 datasets、`kernel_sources=[]`；private、关网。
- 影子台构造：`train/` 软链 693 口，`test/` 物化 80 口留出井并删去 7 个仅训练集列
  （header 为 `MD,X,Y,Z,GR,TVT_input`，与真实 test 井逐字相同），
  `sample_submission.csv` 按已验证的 `{well}_{row_index}` 规则重建。
- `[自测]` **守卫零触发**：两次日志均为
  `GUARDED override done: overridden=0 skipped=0` 与
  `gold contact override done: overridden=0`，报告文件 1 字节。
  这是 `AGENTS.md` §8 要求的 guard-off 消融台，无抄真值污染。
- 两次运行的 eval 井集合 SHA 分别为 `86f574df062a…` / `50e0c7784828…`，互相独立。
- 终态为 `ERROR`，原因是 **gold 之后**的 model-package 阶段：外部
  `pilkwang/rogii-model-package/feature_builders/build_features.py` 自己解析竞赛根，
  对不上影子 `sample_submission`，抛
  `Feature builder missing 397192 sample ids`。gold 三档产物、`submission.csv`、
  moves CSV 与 truth parquet 均已在此之前写完，故测量未受影响；
  notebook 内的 epilogue 未执行，打分改在本地由
  `scripts/analyze_goldprobe.py::build_predictions` 从同样的产物重建。

## 主结果

| run | wells | rows | base_anchor | conservative | balanced | aggressive |
|---|---:|---:|---:|---:|---:|---:|
| A (seed 20260729) | 80 | 397,192 | **8.0276** | 8.2149 | 8.4956 | 11.2039 |
| B (seed 20260730) | 80 | 383,162 | **8.3996** | 8.5029 | 8.4204 | 11.2854 |

配对对比（井级 bootstrap，4000 次；井内行强相关故按井重抽）：

| 对比 | run A | run B |
|---|---|---|
| `balanced - base` | `+0.468` CI `[+0.004,+1.022]` | `+0.021` CI `[-0.671,+0.735]` |
| `conservative - balanced` | `-0.281` CI `[-0.659,+0.086]` | `+0.083` CI `[-0.452,+0.698]` |
| **`aggressive - balanced`** | **`+2.708`** CI `[+1.324,+4.262]` | **`+2.865`** CI `[+1.684,+4.044]` |

## 触发率：真实候选池与 poly 代理差很多

| profile | run A | run B | 平均 \|move\| A/B (ft) |
|---|---:|---:|---|
| conservative | 40/80 | 39/80 | 0.941 / 0.664 |
| balanced（现用） | **18/80** | **14/80** | 0.769 / 0.728 |
| aggressive | 67/80 | 72/80 | **4.075 / 3.828** |

`[自测]` 先前 773 井 poly 代理预测 balanced 触发率 `57.7%`，真实池下只有 `17–23%`。
原因是完整 154 候选池里前两名常常数值重复，`rank_margin` 中位仅 `1.63e-02`，
72% 的井低于 balanced 独有的 `min_margin=0.10`。
**所以 balanced 之所以不灾难，是因为它开火极少**，而不是因为它选得准。
aggressive 相对 balanced 是约 4 倍井数 × 约 5 倍位移。

## 按井分层：aggressive 砸的是本来就好的井

| 井组 | run A base → aggressive | run B base → aggressive |
|---|---|---|
| balanced 触发的（难井） | `11.456 → 14.520` | `11.952 → 13.510` |
| balanced 未触发的 | `6.829 → 10.138` | `7.619 → 10.854` |
| **aggressive 独有的** | **`7.303 → 11.175` (+3.87)** | **`7.750 → 11.336` (+3.59)** |

gold 的闸门确实在挑难井（触发井 base `11.5/12.0` vs 未触发 `6.8/7.6`），
这点是合理的；但在难井上 balanced 的修正接近抛硬币
（run A 帮到 `5/18`，中位 `+0.947`；run B 帮到 `7/14`，中位 `-0.143`；
单井 delta 跨度 `-7.5` 到 `+9.1`）。

119 口可识别位移井上的池化 RMSE：
`base 8.5222` → `α=0.36: 9.6665` → `α=0.56: 10.8806`；
**oracle（逐井 truth-selected α，不可达）为 `7.3630`**。
`[已撤回]` 原文据此写成“候选方向里存在约 `1.16` 的价值”；2026-07-30 审阅证明
该差主要是 oracle optimism，不能解释为可提取信号。

## 追加：唯一有预测力的信号也提不出可用增量

既然 oracle 说方向里有约 `1.16` 的价值，逐一检验了所有**无泄漏、预测时可得**的
井级信号与「`α=0.36` 时是否真的改善」的 Spearman 相关（n=119）：

| 信号 | ρ |
|---|---:|
| **`delta_rmse_vs_base`** | **−0.426** |
| **`delta_p95_vs_base`** | **−0.419** |
| `rows` | +0.109 |
| `best_score` | +0.104 |
| `rank_margin` | −0.127 |
| `gain` | −0.091 |
| `known_prefix` / `prefix_frac` / `default_score` / `max_move_clip` | \|ρ\| ≤ 0.09 |

即：**候选与 base 的分歧越大，修正越是帮倒忙**——这是唯一实质信号，而 profile 自带的
闸门统计全部无力。但把它转成阈值后收益并不成立：

| `delta_rmse_vs_base` 阈值 | 触发井 | 池化 RMSE |
|---|---:|---:|
| 不修正（α=0） | 0 | **8.5222** |
| ≤3 | 30 | 8.5247 |
| ≤5 | 51 | 8.5702 |
| **≤8** | 72 | **8.4760** |
| ≤12 | 91 | 8.6010 |
| ≤30 | 118 | 9.8362 |
| 全部 α=0.36 | 119 | 9.6665 |
| as-shipped `balanced`（自带闸门） | 18+14 | 8.7918 |

最好的事后阈值只比「什么都不做」好 `0.046`，且随阈值**非单调**（`≤3` 好、`≤5` 变差、
`≤8` 又变好），这是在 119 口井上拟合噪声的典型形态，不是真实边界。
另外现有闸门本就几乎不生效：`delta_soft=30` 只对 `1%` 的井起作用，`p95_hard=75` 为 `0%`。

`[已撤回]` **“gold 这条线已探完”不能由本台子推出。** 本台只到 pre-branch，
且存在 C/artifact 污染；精确边界和下一步见顶部更正。

## 未解决的矛盾（明确记录，不掩盖）

隐藏集实测 `gold off = +0.97`（ARM-B `mu=7.4943` n=3 vs ARM-A `mu=6.5266` n=8，
`t=31.4`），本台子却给出 `balanced ≈ base`。已排除的解释：

- `[2026-07-30 更正]` **只排除了显式路由依赖，没有排除 loss interaction**：
  `_BH_SKIP_EXISTING = False` 使 branch 不读取 gold moves，但对两臂施加同一 branch
  位移仍会通过 RMSE 非线性改变 `balanced-base` contrast；本台未运行到该阶段。
- **守卫抄真值**：本台子守卫零触发，已排除。
- **纯统计功效不足**：两次 CI 半宽约 `0.7`，`-0.97` 落在两个 CI 之外，
  所以不只是功效问题。

仍存疑的解释（未验证）：pipeline 加载的预训练 artifacts
（`Loaded lightgbm-1..3 / catboost-1..2`，自报 overall RMSE `10.47–10.77`）
是在全部 773 口训练井上拟合的，我们的 80 口"留出"井仍在它们的训练集内，
可能让 base 偏乐观从而系统性惩罚一切修正。`[2026-07-30 更正]` 触发井上最终 base
虽高达 `11.5/12.0`，pretrained learned trajectory 仍显著优于 SP45，故该数字不能
反驳 artifact 泄漏。

**因此**：`balanced vs off` 在本台子上**不可结论**，隐藏集的 `0.97` 仍是当前最佳证据，
继续按 `balanced` 出件。而 `aggressive vs balanced` 的判决被认为可用，因为它的损害
（`+3.6/+3.9`）出现在 base 本来就好的井上，量级远超任何 base 偏差所能解释的范围，
且两个独立样本方向与幅度一致。

## 置信度与证伪条件

- 产物字节、守卫零触发、配对计算：**高（>0.99）**。
- 「`aggressive` 在隐藏集上也更差」：**中高（约 0.85）**。
  证伪条件：一次 `aggressive` 竞赛抽签回分不劣于 `mu_A=6.5266` 的 `2 sigma` 区间。
- 「gold 闸门统计无预测力」：在本台子上**高（>0.95）**；转移到隐藏集**中（约 0.6）**。
- `[已降级]` 「`balanced` 精确值 `0.97`」混有 arm/family、post-stage 与 public-split
  口径，当前只能确认 gold-off arm 灾难性更差，不能把 `0.97` 当精确可迁移因果效应。

## 主要产物

- `rogii-goldprobe-{a,b}-20260729/kaggle_output_v1/`（三档提交、moves、truth、日志）
- `rogii-goldprobe-a-20260729/goldprobe_analysis.json`
- `goldprobe_per_well_alpha.csv`（119 井逐井最优 α 与闸门统计）
- `rogii-goldprobe-{a,b}-20260729/kaggle_output_v1/goldprobe_alpha_curve.csv`
