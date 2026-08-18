# Round-2 交叉复核的处置意见 ＋ Round 7 更正：Gold 仅在本地可见三井上是 0.000 ft no-op

> ⚠️ **2026-07-30 Round 7 C-1 更正（本警告优先于全文）：**
> Kaggle 官方提交记录证明，评分对象是约 `31.20 MB` 的隐藏重跑输出；本地
> `b192…/3aa7…/fdf4…` 仅属于 `464,612 bytes / 14,151 rows` 的可见三井运行。
> 因此本文把 hidden public score 配给本地位移 `a=2.000/2.261` 的 §6.2–§6.5
> **口径错误，全部撤回**；`a*=7.484`、预测 `5.9872/5.8285` 与“全部可控表面是一维
> 平移”均为 `NOT ESTIMABLE`。同一 BYOD kernel version `338352660` 的七次 submission
> 仍得到七个不同分数，说明隐藏完整 pipeline 存在随机源，但其实际文件与位移不可见。
> 详见 `docs/control_audit/2026-07-30/submission_score_reconciliation.md`。

日期：2026-07-30
作者：本 session（Claude）
输入：`ROUND2_CROSS_REVIEW.md`、`docs/09_review_request_2026-07-30.md`、`docs/10_codex_third_party_review_2026-07-30.md`
性质：本文只做本地只读取证与复算。零云端、零提交、零 quota probe、零 C-lockbox 身份访问。

---

## 0. 一句话

交叉复核的方法论判决基本正确，**但它和我原来的 review request 都把最高优先级压在了一个
在本地可见三井运行中移动量恒为 `0.000 ft` 的阶段上**。`Δ=0.9677 / t=31.4` 不是已识别
的 Gold 效应，
也不只是「复合 arm 混杂」：本地证据只能证明可见三井 artifact 上 Gold 的改动是
零行、零位移；Kaggle 实际评分的是另一次隐藏输入重跑，不能把这个本地 no-op 外推成
hidden deployment no-op。`0.9677` 仍不能归因给 Gold，因为两臂实际评分文件不可见。

因此交叉复核里战略价值排第一的 E1（2×4 paired full-chain，两个各 ≤9h 云端 fold）
无法解决“实际隐藏评分文件不可见”这个上游断点；按 handoff C-3 取消。

---

## 1. 新 P0 · Gold 在本地可见三井运行中不改变提交文件

### 1.1 直接证据（`[自测]`，全部来自 kernel 自己在运行中写出的 artifact）

`docs/control_runs/2026-07-28/a1_redraw_dafd4ce/kaggle_output_v1/gold_prefix_submission_audit.json`
——这是 gold=`balanced`（即部署档位）那一抽的运行内审计：

```text
selected_profile      balanced
profiles.balanced     applied_wells = 0    max_abs_move = 0.0      mean_abs_move = 0.0
profiles.conservative applied_wells = 3    max_abs_move = 0.0015738764
profiles.aggressive   applied_wells = 3    max_abs_move = 0.0040062308
三档输出文件 sha256   全部相同 = 2b86386f19279e79e7184096f353ccf2b97785de67b268caa56aa5f85405a815
```

`gold_prefix_moves_balanced.csv`（3 行，逐井）：

```text
well        alpha  applied_rows  mean_abs_move  max_abs_move  apply_status
000d7d20    0.0    3836          0.0            0.0           kept_base
00bbac68    0.0    6014          0.0            0.0           kept_base
00e12e8b    0.0    4301          0.0            0.0           kept_base
```

**本地可见三井的部署档位 `balanced`：3 口井全部 `kept_base`、`alpha=0.0`、位移 `0.0`。
最激进档位 `aggressive` 的最大位移是 `0.004 ft`。** 三档产出文件哈希相同。

### 1.2 交叉验证：gold-on 与 gold-off 两抽的最终文件逐字节相同

`a1_redraw_dafd4ce`（gold=`balanced`，记录回分 `6.501`）与
`a1_nogold_draw`（gold=OFF，记录回分 `7.446`）逐文件比对：

| 文件 | 结果 |
|---|---|
| `sp45_projection_submission.csv` | **DIFF：14,151 / 14,151 行全部不同** |
| `submission_sp45_learned_w0.50–0.60.csv` | DIFF |
| `learned_trajectory_submission.csv` | DIFF |
| `submission_before_model_package.csv` | SAME |
| `submission_before_branch_hedge.csv` | SAME |
| `submission_dynq0261_hidden_dynamic.csv` | SAME |
| **`submission.csv`（最终提交件）** | **SAME：0 / 14,151 行不同** |
| `latest_valid_submission.json` 内记录的 sha256 | 两边同为 `3aa70259ad4c…1d01` |

上游 PF/sp45 实现值 14,151 行全变，最终本地可见 artifact 0 行变。**两次本地可见运行
保存的是同一份字节。** 但 Kaggle 评分的是各自约 `31.20 MB` 的隐藏重跑输出，
不是这份 `464,612 bytes` 文件，因此不能再说“两次计分提交的是同一份字节”。

### 1.3 机制：guard 覆盖了 100% 的行

`guarded_overlap_override_report.csv`（3 行）与日志 `rogii-a1-nogold-draw.log:175-178`：

```text
override OK 000d7d20 ref=EGFDU known-prefix rmse=0.0101 rows overridden=3836/3836
override OK 00bbac68 ref=EGFDU known-prefix rmse=0.0090 rows overridden=6014/6014
override OK 00e12e8b ref=EGFDU known-prefix rmse=0.0079 rows overridden=4301/4301
GUARDED override done: overridden=3 skipped=0
```

`3836 + 6014 + 4301 = 14151` = 全部提交行。

且 `[自测]` 全仓 45 份本地可见运行日志扫描：**所有已保存的 visible artifact 都是
`guarded_overlap_override: True` + `overridden=3 skipped=0`**；
`guarded_overlap_override: False` 只出现在 runtime-cut / warmed-repeat 私跑研究件里，
没有用于这些 visible artifact。GOLDPROBE 两次是 `overridden=0`。实际 hidden
rerun 的逐井 guard 状态未被 Kaggle 暴露。

### 1.4 判定

| 命题 | 状态 |
|---|---|
| 本地可见三井上 Gold 对 `submission.csv` 的位移 ≤ `0.004 ft`，`balanced` 档为 `0.0 ft` | **MEASURED BYTE FACT** |
| hidden deployment 上 Gold 的实际位移/效应 | **NOT ESTIMABLE** |
| `Δ=0.9677 / t=31.4` 可否归因给 Gold | **不可归因；两臂隐藏评分文件与实际处理路径均不可见** |
| 那 8 抽 ARM-A / 3 抽 ARM-B 的分数与本地 artifact 的对应关系 | **已核对；scored SHA/逐行对应仍 NOT ESTIMABLE** |
| 模型栈（LGBM/CatBoost/Ridge/PF/sp45）的输出对最终提交件的影响 | 在这一对运行中为 **零**（14,151 行上游全变 → 最终 0 行变） |

本地可见 artifact 判定置信度：`>0.999`（运行内审计 JSON、逐字节哈希、逐行 diff）。
hidden effect 状态为 `NOT ESTIMABLE`。证伪条件：Kaggle 提供每次 submission 的实际
隐藏 `submission.csv` 与完整日志，并证明其逐行 Gold 位移可测且与本地三井文件一致。

---

## 2. 原矛盾的正确处置：隐藏评分文件不可见，不能由本地 artifact 解释

我在 `09_review_request` §3 里的矛盾是：「LB 上关掉 gold 差 0.97，台子上同一档位却中性」。

当前只能确定：

- **本地可见三井侧**：guard 覆盖 14,151/14,151 行，Gold 在这份 artifact 上无处可改
  （`applied_wells=0`），模型输出不进入这份本地文件。
- **LB 侧**：Kaggle 用隐藏输入重跑，计分输出约 `31.20 MB`，文件与逐井路径未暴露；
  guard 是否覆盖、Gold 实际位移、误差来自何处都为 `NOT ESTIMABLE`。
- **GOLDPROBE 台子侧（80 口训练井，guard `overridden=0`）**：guard 找不到重叠 → 模型输出
  真的进入最终件 → gold 的 overlay 真的施加了 → 于是测到了（有害的）效应。

GOLDPROBE 与本地可见三井明确不是同一条路径；它与 hidden LB 的逐井路径关系未知。
因此它不能裁决 hidden deployment 的 Gold 效应。

顺带的后果：

- 交叉复核的 **P0-1（C-lockbox 被 GOLDPROBE 污染）事实成立**，但代价评估要下调——
  被污染换来的那份台子只证明探索性训练井路径，不能裁决 LB。C 本来就 `SEALED/NA`，
  但污染的战略损失不能量化；只按 A0 改状态标注，不追溯身份、不再投入。
- 交叉复核的 **P1-2（oracle 1.16 是 VPI）** 结论仍对，但更根本：那个 oracle 是在
  guard 不生效的 80 井路径上算的，只能保留为 **exploratory / C-contaminated /
  artifact-holdout-unproven** 的 VPI。
- 交叉复核 **P2-1（branch/DYN loss interaction 仍开放）** 只在本地 visible path
  可观察；它是否进入 hidden scoring path 为 `NOT ESTIMABLE`，本轮不执行。

---

## 3. 对交叉复核的逐条处置

| 项 | 交叉复核结论 | 本文处置 |
|---|---|---|
| P0-1 C 污染 | 事实成立，最高优先级 | **事实接受，优先级下调**。按 A0 改标注即可；不追溯身份，不再投入 |
| P0-2 `0.97` 非 Gold 因果 | 部分一致，理由是 arm 混杂 | **接受**：隐藏评分文件不可见，不能归因 |
| P0-3 GOLDPROBE 不能裁决 | 五类边界错位 | **接受，并补第六条**：model-path-only / disjoint-from-visible-LB-path |
| P1-1 停当前 C1、不补 K | 停 | **接受**：仍不满足 K≥6，且与当前 C-1 无关 |
| P1-2 oracle 是 VPI | 探索性 | **保留探索性**：不能外推到 hidden deployment |
| P1-3 lottery 未校准 | 接受 | **接受，且新增一个前置疑点**，见 §4.2 |
| P2-1 branch/DYN 未识别 | 仍值得一次判别 | **仍未识别；本轮不执行，hidden path 不可见** |
| P2-3 C2 不可部署 | 接受 | 接受 |
| P3-1 语言降级 | 接受 | 接受，并追加两条见 §5 |
| **E1（2 折 ≤9h 云端因果台）** | 战略价值第一 | **取消**。当前没有授权，且不能解决隐藏文件不可见问题 |
| B2 signed gate / B4 LB pilot | 条件执行 | 取消（依赖 E1） |
| B3 C1 v2 | 条件执行 | 取消（按 handoff C-3；既有 full-path K<6） |

---

## 4. 剩余 6 天真正该做的事

以下是 Round 7 前提出的候选方向，**不是已识别的 hidden deployment 全部可控表面**：

1. **本地 visible path** 的 guard 参考井选择与向隐藏段外推（决定 14,151 行里的 100%）；
2. **本地 visible path** 的 guard 后算术层：branch-hedge（4,301 行 × ±2.000 ft）、
   DYN（±0.261 ft）；
3. 提交额度的分配。

### 4.1 R1（暂停）· guard 路径的离线台子

这是 GOLDPROBE 本来应该建成的台子，而且它有真值可用：

- 3 口测试井各有已知前缀 `1442 / 1545 / 2083` 行（`comparable_known_rows`），
  guard 在其上的 RMSE 是 `0.0101 / 0.0090 / 0.0079`——**参考井在已知段几乎是复制品**；
- 但 hidden LB 计分文件与本地三井不同，不能由 `6.5` 反推本地误差来源；
- 在 773 口训练井里构造同构对（找到互为近复制品的井对），用**真值**评测
  「已知段对齐 + 隐藏段外推」的不同做法。这有真标签、无 C 依赖、无模型、无云端。

Round 7 C-1 的停止规则已触发，本轮不执行。未来若另行授权，仍只能回答训练井
同构对上的局部问题，不能自动外推到 hidden LB。

### 4.2 R2（并行，纯本地，零提交）· 先核对分数↔文件的对应关系

在把任何额度押到 best-of-N 之前必须先回答：**同一 exact kernel version 为什么有多个
不同分数？**

两种可能，结论完全相反：

- **已排除“每抽配置不同”**：exact-BYOD 的 7 抽均指向 version `338352660`，却有
  7 个不同分数，隐藏完整 pipeline 确有随机源。
- 随机源是否“穿过 guard”、涉及哪些隐藏井、是否为一维平移，均
  `NOT ESTIMABLE`；不能把本地可见 `pf_seed_branch_hedge` 写成唯一候选。

只读核对已完成；Kaggle 未暴露 per-submission 隐藏文件或 SHA，因此按交接停止规则
写 `NOT ESTIMABLE`。详见 `docs/control_audit/2026-07-30/submission_score_reconciliation.md`。

### 4.3 立即操作项 · 取消已排队的 gold-aggressive 抽签

`docs/control_runs/2026-07-30/gold_profile_arms/rogii-gold-aggressive-20260730/build-manifest.json`
（`pushed: false`、`submitted: false`、唯一改动 = cell 8 选 `aggressive` 档）
准备把一次提交额度花在一个 `max_abs_move = 0.004 ft` 的改动上。

**建议：不 push、不提交。** 它的上限位移比 LB 有效位数还小两个数量级。

---

## 5. 需要追加降级的表述

在交叉复核 §P3-1 那张清单之外，再加两条：

- ❌ `RUN_VISIBLE_PREFIX_CALIBRATION 在隐藏集上值约 0.97 ft`
  → ✅ 本地可见三井上该阶段位移为 `0.000 ft`（`balanced`）／上限 `0.004 ft`
  （`aggressive`）；hidden 位移与效应 `NOT ESTIMABLE`。
- ❌ `这是本赛季唯一超过 0.065–0.08 工程门槛的确证效应`（`progress.md:792-796`）
  → ✅ **本赛季没有任何已确证的部署形态效应。** 该行必须撤回。

同时要更正 `AGENTS.md` 2026-07-27 修订里的推理：那条修订正确地废除了
「逐字节相同 ⇒ 确定性已获实证」，但它给出的理由是「guard 抄了训练真值所以可见井上不显形」。
正确口径是：**guard 覆盖的是本地可见三井 artifact 的 14,151/14,151 行**；
这不能外推到约 `31.20 MB` 的隐藏评分文件。结论只限于本地可见文件。

---

## 6. 【全部撤回，仅保留错误审计】旧 R1 单参数族推导

> Round 7 判定：本节 §6.2–§6.5 把两个 hidden public score 配给两个本地可见三井
> 位移，前提不成立。以下公式和数表只保留为历史错误审计，**不得用于候选构建、预测、
> push、run、submit 或战略判断**。实际 hidden shift family 为 `NOT ESTIMABLE`。

### 6.1 guard 的真实机制（不是「抄训练真值」）

`rogii-public-6-451-base.py:3806-3872`：guard 对每口测试井，去 `train/` 找**同一 well id**
的副本（`if _wid not in _train_wells: continue`），用该副本的地质接触柱重建 TVT
（`:523,3746-3758`：`raw = ref_tvt - (Z - hw[ref_col])`，`offset = mean(hw_tr['TVT'] - raw)`），
再按 MD 插值到测试行。

`[自测]` 竞赛数据本身泄漏：3 口测试井在 `train/` 里都有同 id 副本，
**MD 数组完全相同，已知段 `TVT_input` 与 train `TVT` 逐值相等（max diff = 0）**，
且 train `TVT` 在隐藏段 100% 有值：

| well | test 行 | 隐藏行 | train TVT 有值 | 隐藏段被覆盖 |
|---|---:|---:|---:|---:|
| 000d7d20 | 5,278 | 3,836 | 5,278/5,278 | 100% |
| 00bbac68 | 7,559 | 6,014 | 7,559/7,559 | 100% |
| 00e12e8b | 6,384 | 4,301 | 6,384/6,384 | 100% |

**但 train 副本的隐藏段 TVT 不是评分真值。** 反证：若它是真值，我们的提交件
（距它 `1.1019 ft`）应回分 `1.10`，而实测 `6.566`；且内嵌该 guard 的公开 kernel
标称分是 `6.451`。所以 guard 的 `0.008–0.010` 已知段 RMSE 与下表的 `0.0053`
都是**自洽循环量**（guard 的值就是从 train 副本算出来的），不构成对隐藏真值的证据。

`[自测]` 各阶段产物距 train 副本 TVT 的 RMSE（arnav control 那一抽）：

```text
0.0053  submission_before_branch_hedge.csv / gold_prefix_{conservative,balanced,aggressive} / self_verified_anchor
1.1019  submission.csv（最终提交件）
1.9660  sp45_projection_submission.csv
6.6691  learned_trajectory_submission.csv
16.2652 submission_model_package_only.csv
```

### 6.2 核心发现：两个已回分对象只差「一口井上的一个平移量」

`[自测]` arnav-control（LB `6.566`）与 A1-DYN0.261（LB `6.501`）逐行 diff：

```text
rows differing 4301 / 14151
unique diffs   [0.261]          ← 只有一个值
wells          ['00e12e8b']     ← 只有一口井
```

两者名义上是不同引擎（arnav base vs V41-devis），但 guard 抹平了模型侧全部差异，
**唯一残余差异是井 `00e12e8b` 上 4,301 行的一个整体垂向平移。**

对固定行集的整体平移，MSE 在平移量 `a` 上**严格是二次函数**：

\[
MSE(a)=MSE_0+2ac+a^2q_1,\qquad q_1=\frac{4301}{14151}=0.303936,\quad c=\frac{\langle u,r\rangle}{n}
\]

两个精确 LB 点 → 两个未知量精确解出：

```text
c    = -2.274653      （<0，且 |对齐度| 远超 8.4% 的盈亏平衡线）
MSE0 = 50.9952        RMSE(a=0) = 7.1411
a*   = -c/q1 = 7.484 ft   ->  RMSE(a*) = 5.8285
```

### 6.3 响应曲线（`[自测]` 纯算术外推，非实测）

| 平移 a (ft) | 预测 public RMSE | 相对当前最好 6.446 |
|---:|---:|---:|
| 0.000 | 7.1411 | +0.6951 |
| 2.000 | 6.5660 | +0.1200 |
| 2.261 | 6.5010 | +0.0550 |
| **3.000** | **6.3311** | **−0.1149** |
| 4.000 | 6.1369 | −0.3091 |
| **5.000** | **5.9872** | **−0.4588** |
| 7.000 | 5.8346 | −0.6114 |
| **7.484** | **5.8285** | **−0.6175** |
| 9.000 | 5.8881 | −0.5579 |
| 10.000 | 5.9913 | −0.4547 |

参照线：金 `5.686`／银 `6.408`／截止铜线 `6.366–6.383`／当前最好 `6.446`。

**唯一实质不确定性**是 public 子集在该井上的行占比 `q1_pub` 是否等于全局 `0.303936`。
敏感性扫描：

| `q1_pub` | a* (ft) | RMSE(a*) |
|---:|---:|---:|
| 0.50× = 0.1520 | 12.837 | 5.0263 |
| 0.75× = 0.2280 | 9.268 | 5.5740 |
| 1.00× = 0.3039 | 7.484 | 5.8285 |
| 1.25× = 0.3799 | 6.413 | 5.9760 |
| 1.50× = 0.4559 | 5.699 | 6.0723 |

**所有情景下最优点都远优于 6.446，且都低于截止铜线。** 方向稳健，只有最优点位置随
`q1_pub` 移动；`a≈5` 在全部情景里都接近最优，是稳健首选。

### 6.4 这同时解释了 ARM-B 的 7.446

在同一二次族里反解 `RMSE=7.446` 对应 `a ≈ -0.92 ft`。即 gold 区块关闭后净平移由
`+2.26` 变成约 `-0.92`。注意起作用的是 **`gold_contact_override`**
（`gold_prefix_submission_audit.json` 里 `contact_override_enabled: true`，
且 `gold_contact_override_report.csv` 只在 gold-on 那一抽存在），
**不是** `visible_prefix_calibration`（后者位移恒 0，见 §1）。

这段原结论已撤回。`0.97` 的机制、hidden shift 与可控表面均 `NOT ESTIMABLE`。

### 6.5 诚实的风险标注

- 这不是有效的 public-LB 拟合：自变量来自本地可见文件，因变量来自隐藏重跑文件。
- 两点定两参数没有残差自由度；更关键的是两点并不属于已证实的同一响应函数。
- 所谓第三点 `a=5` 也只能修改本地三井静态文件，不能验证 hidden 二次形。
- 因此 C-2 `a=5/7.5` 本轮 **STOP / NOT BUILT**。

---

## 7. 授权边界（本文不改动）

本文全部工作为本地只读取证与复算。未做云端 push/run/fork、未提交、未探测额度、
未读取 C-lockbox 身份或标签、未上传、未公开发布。§4.1 已暂停，§4.2 已只读完成。
任何云端作业与竞赛提交仍需用户逐次明确授权。
