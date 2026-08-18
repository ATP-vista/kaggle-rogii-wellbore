# Codex 第三方审阅意见 ｜ 2026-07-30

> 审阅对象：`docs/09_review_request_2026-07-30.md` 及其列出的证据链。  
> 审阅范围：因果识别、统计口径、剩余时间内的实验优先级与停止规则。  
> 执行边界：本轮只做只读核验、联网情报复核和文档写入；**零竞赛提交、零额度探测、
> 零 cloud run/fork/push、零 C-lockbox manifest/身份读取**。

---

## 一、结论先行

### 1. 当前没有一条可信的 standalone `0.15` 突破路线

`[审阅判断]` 在已经审计过的公开底座、异构引擎和现有 gold 证据中，没有哪条路线同时满足：

- 可在剩余时间内完成；
- 单次隐藏运行不超过 `9h`；
- 不再串行跑第二遍模型；
- 有无泄漏、可迁移、至少约 `0.15 ft` 的正增益证据。

但“必须先找到 `0.15`”这个问题设定过强。`[自测]` 若 ARM-A 的抽签机制能迁移，
在 plug-in Normal 规划模型下，一个保持产出率、稳定改善均值约 `0.06–0.09 ft`
的候选，再叠加剩余抽数，就足以把 public 命中概率从尾部小概率改成可决策的概率。
所以正确搜索目标不是孤立的 `0.15`，而是：

> **一条无泄漏、可迁移、运行时近零增量、均值改善约 `0.06–0.09 ft` 的 arm。**

这个口径与 `AGENTS.md` 已采用的 `0.065–0.08` 工程门槛一致。

### 2. GOLDPROBE 出现了一个 P0 级协议问题：随机样本几乎必然混入 C-lockbox

`[自测]` 构件不是从 dev593 抽井，而是先枚举 competition `train/` 的全部 `773` 口井，
再随机抽 `80` 口读取 truth：

- `scripts/build_goldprobe_kernel.py:85-98`：从 `_gp_all` 随机抽 `_gp_eval`；
- 两次日志都打印 `GOLDPROBE train files seen: 773`；
- `src/validate_lockbox_split.py:110-141` 记录当前划分为 C=`180`、development=`593`。

若这 `773` 正是 `593+180` 的当前总体，则：

- `[自测]` 单次 `80` 井样本不含任何 C 井的概率为
  `C(593,80)/C(773,80)=1.600844×10^-10`；
- `[自测]` 单次至少含一口 C 井的概率为 `0.99999999984`；
- `[自测]` 单次期望含 C 井数为 `18.63`；
- `[自测]` 两次都完全避开 C 的概率仅 `2.5627×10^-20`。

因此 `goldprobe_manifest.json` 的 `c_lockbox_access='none'` 和
`GOLDPROBE_REPORT.md` 的“零 C-lockbox 访问”与实际数据边界不一致。
这里不需要、也不应该再打开 C manifest 或对照井身份来“确认是哪几口”：
概率和构件边界已经足够判定协议污染。

**后果：**

1. 当前 C 不能再被称为“完全未触碰的 confirmatory lockbox”；至少其聚合 truth
   极大概率已参与两次 GOLDPROBE 评分和后续选择。
2. 现有 GOLDPROBE 结果只能降级为**受污染的探索性证据**，不得拿来开启 C 或支撑最终确认。
3. 后续所有零提交实验必须在显式 dev593 allowlist 内运行；禁止再对全 `773` 随机抽样。
4. 不建议现在打开 C 身份逐井追溯污染范围；那只会扩大污染，不会恢复封存状态。

`[审阅判断]` 置信度：若当前 split 定义未改变，则 `>0.999999999`。  
能证明本判断错的证据：`_gp_all` 所见的 `773` 并非当前 dev593+C180 总体，
或项目在 GOLDPROBE 前已正式废止/重定义 C；现有源码、日志和 validator 均反对这两种情况。

### 3. Gold 矛盾没有结案，但 H1 必须拆成两半

`[自测]` **model-package 可以数学排除**。当前 profile 是
`gmax=0.00425, scale=6`，逐行修正为：

```text
move(d) = gmax * d / (1 + (d / scale)^2)
```

其最大绝对位移严格为 `gmax×scale/2=0.01275 ft`。由 RMSE 的三角不等式，
即使 on/off 两臂各自取最坏方向，model-package 对两臂 RMSE contrast 的改变量也不超过
约 `0.0255 ft`，不可能制造 `0.97 ft`。真实 A1-on/off 三井报告里它还都因
`p95_abs_model_package_diff=26.7007 > 25` 被自动禁用并复制原 base。

`[自测]` **branch-hedge / A1 DYN 仍然可能解释一部分甚至大部分矛盾**。
`_BH_SKIP_EXISTING=False` 只说明 branch 路由不读取 gold 文件，不代表它对
`RMSE(gold)-RMSE(base)` 没有影响。若 gold 位移为 `δ`、两臂共有的 branch 位移为 `h`，
则共同平移前后两臂 MSE contrast 的差为：

```text
2 <δ, h> / n
```

已有三井产物对 `4,301/14,151` 行共同加 `+2 ft`，
`[自测]` 其全局位移 RMS 为 `1.1026 ft`；A1 的 DYN 再沿同批行加 `0.261 ft` 后，
共同位移 RMS 为 `1.2465 ft`。这只是容量证明，不能外推隐藏方向，但足以说明
“cap 只有 `2 ft`，所以 H1 不可能”是错误的。

现有 GOLDPROBE 正好在 model-package 报错后停止，branch 没运行；而它又从 ARM-A control
而非 exact A1 source 构建，缺少 A1 的 DYN。因此它只能回答
**pre-branch 的 gold 三档配对**，不能裁决 deployed A1 on/off 的 full-path contrast。

`[审阅判断]` 对“branch/DYN 交互是主解释”的当前置信度约 `0.45`。  
证伪条件：在 exact-A1、同一 upstream、同一 branch map 的两个独立 dev593 样本中，
post-branch/post-DYN 的 `balanced-base` 仍接近零或为害，且区间排除约 `-0.6 ft`
或更大的有利移动。

### 4. H2 比 H1 更可疑：当前“留出”并没有留出预训练 artifacts

`[自测]` 影子 `train/` 虽排除了 eval 井，但主流水线仍加载在全 `773` 训练井上形成的
外部 LightGBM/CatBoost artifacts：

- `rogii-public-6-451-base.py:2099-2106`：ravaghi 训练特征来自外部 `data/train.csv`；
- `:2235-2271`：eval 井仍由保存的 fold trainers 做 `predict`；
- `:406-410`：`predict` 平均全部 fold models；若 eval 井在原训练总体内，
  通常多数 fold model 见过该井；
- `:3516-3530`：另一路继续加载 fleongg 的预训练 boosters；
- 两次 GOLDPROBE 日志均实际加载 `lightgbm-1..3 / catboost-1..2`。

`[自测]` 原始产物重算还显示，pretrained learned trajectory 在两次 eval 上的 RMSE
为 `6.6935/6.3534`，明显优于 SP45 的 `9.5452/10.4040`。即使在 balanced 触发的难井，
learned 仍把 SP45 从 `13.1166/13.7433` 改善到 `9.3669/9.6493`。
所以“触发井 base 仍有 `11.5/12.0`，不像记忆过”不能反驳泄漏。

还有一个同方向偏差：从 `773` 中拿走 `80` 口后，gold 的 candidate/reference pool
只剩 `693`；真实 hidden 推理则可看完整训练 pool。当前台子同时：

- 让 base artifacts “看过” eval；
- 让 gold candidate pool “少看” eval。

二者都会把 `balanced-base` 推向更差。

`[审阅判断]` H2 是当前最可能的解释，置信度约 `0.75`。  
证伪条件：取得 artifact fold membership 并证明每个 eval 预测严格只来自没见过该井的
fold model；或在真正 OOF-by-ID / artifact-free 的两次独立 dev593 样本中，
`balanced-base` 相对当前结果的移动都小于 `0.2 ft`，且区间排除向有利方向
移动 `0.6 ft` 或更多。

---

## 二、对 review 六个问题的直接回答

### Q1. H1 是不是答案？

**不是一个整体答案。**

- model-package：`[自测]` 严格排除，最大只能改变两臂 contrast 约 `0.0255 ft`；
- branch-hedge / A1 DYN：`[自测]` 有足够容量，现有台子没有测到，必须补；
- 但在解释优先级上，artifact 泄漏 H2 比 branch interaction 更可疑。

最高价值实验不是“让原 notebook 继续跑完”，因为现有 epilogue 只保存一份 post-branch
`submission.csv`，会把 branch 主效应混入。必须对 base/conservative/balanced/aggressive
四臂分别重放**同一份** branch map；若审计 A1，再分别重放同一 DYN。

### Q2. 有没有 H5 或漏掉的第二处代码路径？

`[自测]` 对 A1-on 与 A1-off 做逐 cell AST 语义 diff 后：

- A1-on 有 `44` 个 code cells，A1-off 有 `42` 个；
- on 多的是 runtime instrumentation/report cells 和 `19` 个 `_rt_loop(...)` wrapper；
- 去掉计时包装并统一 `RUN_VISIBLE_PREFIX_CALIBRATION` 后，`42/42` 个 code-cell AST 一致；
- gold 之后唯一显式读取 gold 文件名的位置在 `_BH_SKIP_EXISTING=False` 的死分支；
- 三井上的 model-package-only、branch report 和最终 submission 在 on/off 间逐字节一致。

所以**未找到第二处显式 `_GOLD_ENABLE=False` 预测路径**，H4 源码层置信度约 `0.98`
地被排除。

真正存活的 H5 是：

1. **共同后处理的 loss interaction**：预测差不变，不代表 RMSE 差不变；
2. **artifact 泄漏**：eval 井仍在预训练模型训练总体内；
3. **candidate-pool 缩水**：台子 `693` 参考井，hidden 用完整训练 pool；
4. **bench family 不匹配**：GOLDPROBE 来自 ARM-A control，不是 exact A1；A1 还有 DYN；
5. **构件不完全单变量**：noGold 还移除了计时 instrumentation；不太可能解释三次
   约 `+0.97`，但“唯一变量”措辞应降级；
6. **arm 定义混合**：ARM-A 的 `n=8` 把一抽 default-docker 与七抽 exact BYOD-pin 混在一起；
7. **public split selection bias / hidden domain shift**：LB `-0.97` 可能是 public 子集特异效应，
   不能直接等同 private 效应；
8. **C-lockbox 协议污染**：使当前台子不能充当最终确认。

### Q3. 剩余约一周、不能再跑一遍模型时，哪里还能找到突破？

`[审阅判断]` 没有可信的 standalone `0.15` 路线。唯一仍值得投入的窗口是：

1. **修复后的 Gold full-path 因果台**：已有大效应矛盾，且候选是同流水线内向量化后处理；
2. **一个严格 nested、按井 OOF 的 signed shrinkage gate**：只在 clean bench 上尝试，
   允许 `α<0`，输入只能是推理时可得的 disagreement 信号；这是一次预注册的
   falsification，不是由 oracle 担保的候选；
3. **C1 full-path 迁移诊断**：它不产生增量，但决定 lottery 是否能与小增量相乘。

不要重开 seed ensemble、第二模型、已失败公开件或硬编码低分件。

### Q4. Oracle `1.16` 有没有别的取法？

**不能把它解释成可提取价值。**

`[自测]` 原报告的 `1.16` 是在 `119` 个 well-run 上看完 truth 后，为每口井选择最优
连续 `α` 得到的条件子集上限；它只覆盖两次样本 `72.9%` 的行。其余行保持 base 时，
全台 pooled 表观上限约 `0.8627 ft`，仍完全不可部署。

更重要的是：

- `[自测]` `53.8%` 的 `(run, well)` 记录解析最优 `α<0`；
- `[自测]` 对候选方向做 `20,000` 次随机 sign-flip，随机方向 oracle 均值为 `7.249`，
  实际 gold 正方向 oracle 为 `7.363`，`p≈0.556`；
- `[自测]` 反方向 oracle 甚至为 `7.169`。

这说明该 oracle 主要是“读 truth 后沿任意一维方向投影”的 oracle optimism，
并不证明 gold 正方向包含 `1.16 ft` 的部署信号。`7.249` 也不是可部署分数：
它只是固定现有位移长度、残差与 clip 后，随机化每个 `(run, well)` 方向正负号的
条件随机化诊断。

`[自测可复算口径]` 使用现有 `goldprobe_per_well_alpha.csv` 的 `119` 条
`(run, well)` 记录（`117` 个唯一井、合计 `568,904` 行）。对每条记录令
`e=base-truth`、`d=(profile-base)/alpha_profile`，
解析系数 `alpha*=-<e,d>/<d,d>`；实际方向取 `max(0,alpha*)d`，
反方向取 `min(0,alpha*)d`，二者都按 aggressive `max_move_clip` 裁剪。
使用 `np.random.default_rng(20260730)` 对 `119` 条记录独立随机选正/反方向
`20,000` 次，得到均值 `7.2494797`、95% 条件区间
`[6.4494343,7.9956739]`、`P(random≤actual)=0.5562`；
把两口重复井在两次 run 中绑定为同一翻转后结论不变（`p=0.57245`）。

唯一允许保留的取法是：在**全程 nested、按井 OOF、dev593-only**的条件下，
预注册一个极简 signed shrinkage function，并要求两个独立外折都为正。
若 pooled 增益不到约 `0.08 ft`，或任一外折为负，立即关闭，不准再用 `1.16`
作为继续理由。

另有可追溯性问题：版本化的 `scripts/analyze_goldprobe.py` 没有生成
`goldprobe_per_well_alpha.csv` 的代码；后续复用前必须把精确生成代码和 SHA 补齐。

### Q5. C1 该不该现在补完？

**应该，且只允许 dev593。**

`[自测]` 现有 K=`2` 只等价于一次 pairwise ordering，不能结论。
先补到 K=`6` 作为方向门；若结果不是极端负面，再扩到 K=`10–12`。

K=`6` 的限制必须提前写清：

- `[自测]` 若观测 Pearson `r=0.6`，Fisher 95% CI 约 `[-0.41,0.95]`；
- `[自测]` 即使 `r=0.8`，区间仍约 `[-0.03,0.98]`；
- `[自测]` K=`12`、`r=0.6` 时区间才约 `[0.04,0.87]`。

Primary 不应只有 Pearson，还要同时报告：

- regression slope `β=r·sd(B)/sd(A)`；
- Spearman；
- top-1/top-2 跨半排序；
- leave-one-run-out 稳定性；
- run×well 两向方差分解。

多个 well split 只能作敏感性分析，不能冒充增加 K。

建议预注册决策门：

- K=`6` 明显负相关：lottery 降级；
- K=`6` 极强正相关：保留 lottery，但继续确认；
- 中间结果：扩到 K=`10–12`；
- K=`10–12` 后 `ρ≤约0.3` 或 top-run 不稳定：停止把 public lottery 当 private 主线；
- `ρ≥约0.6` 且方向、LOO、tail ordering 稳定：lottery 只保留为 hedge，仍不称已证明。

### Q6. 要不要把剩余抽数全部押在 lottery？

**不建议现在做一次性 all-in 决定，也不建议停掉 lottery。**

每日额度会过期，合理策略是：

- 零提交计算资源优先解决 exact-A1 post-stage bench 和 C1；
- 当日临近额度重置、仍无合格候选时，ARM-A 可作为**用户逐次授权后的 expiring fallback**；
- 只有一个具备 clean paired `0.06–0.09 ft` 证据的候选，才切正式测量额度；
- 最晚约 `2026-08-02` 锁定 arm，之后不再开新模型路线。

这不是“研发或抽签”二选一，而是让零提交诊断和即将过期的提交额度各做它最擅长的事。

---

## 三、best-of-N 与榜单口径修正

### 1. `2.5%` 是条件规划值，不是奖牌概率

`[自测]` 按文档八抽
`6.566/6.524/6.446/6.565/6.577/6.503/6.472/6.560`，
`μ=6.526625, s=0.0488787`；文档的未来 `35` 抽命中算术复算正确：

| public 目标 | `[自测]` 至少一抽命中 |
|---|---:|
| `<6.443` | `78.96%` |
| `<6.420` | `40.19%` |
| `<6.400` | `15.47%` |
| `<6.389` | `8.18%` |
| `<6.371` | `2.51%` |
| `<6.360` | `1.13%` |

但这是“未来每抽 iid Normal，且 μ/s 已知、stationary、public 与 private 可迁移”的
plug-in scenario。`[自测]` n=`8` 时：

- μ 的 Normal 95% CI 已是 `[6.4858,6.5675]`；
- s 的 95% CI 是 `[0.0323,0.0995]`；
- `6.371` 是均值下方 `3.18 s`，属于样本范围外尾部外推。

此外 exact BYOD-pin arm 实际只有七抽：

```text
6.524/6.446/6.565/6.577/6.503/6.472/6.560
```

`[自测]` 其 `μ=6.5210, s=0.04992`，对应
`P35(<6.371)=4.55%`、`P35(<6.383)=9.51%`。
这不代表七抽口径是真值，只说明尾部概率已对 arm 定义敏感一倍。

`[自测]` 条件于当前已知 best=`6.446`，未来 `35` 抽后的期望 final best 约 `6.4220`；
“E[best of `43`]=`6.4196`”把已观察的八抽重新当随机变量。战略差异很小，但报告应使用条件口径。

### 2. 小增量与 lottery 可以相乘

`[自测]` 固定文档的 μ/s，若新 arm 将均值稳定改善 `d` 且保留 `35` 抽：

| 截止目标 | 50% 命中所需 d | 80% | 90% |
|---|---:|---:|---:|
| `6.383` | `0.043` | `0.061` | `0.069` |
| `6.371` | `0.055` | `0.073` | `0.081` |
| `6.360` | `0.066` | `0.084` | `0.092` |

这就是本审阅把“缺 `0.15`”改写为“寻找真实 `0.06–0.09` arm”的依据。
若 C1 不支持迁移，这个乘法失效，届时才重新接近 standalone `0.15` 问题。

### 3. 铜线外推不是置信带

`[自测]` 四个窗口的点预测复算一致，但窗口高度嵌套，不能当四次独立确认。
短历史还没有覆盖截止日前集中提交、队伍数变化和 fork 簇。
建议只作为三个规划情景：

- `[自测规划]` 乐观 `6.40`；
- `[自测规划]` 中位 `6.38`；
- `[自测规划]` 压力 `6.36`。

不要把 `6.366–6.383` 称为统计置信区间。

### 4. Review request 的榜单行混用了口径

`[公开]` 本轮 `2026-07-30 02:38:10 UTC` 新快照：

- `5,938` 队；
- 金线第 `21` 名 `5.661`；
- 银线第 `296` 名 `6.400`；
- 铜线第 `593` 名 `6.443`；
- 我们 `6.446` 的官方行第 `634`，strict-`<` 口径第 `632`，共有 `10` 队同分。

`docs/09_review_request_2026-07-30.md:25` 的 `623/区外30` 是当时的 strict-`<` 口径，
不是官方 rank；同文 `:27` 的金 `5.686`、银 `6.408` 来自更早快照，
不是其 `01:00 UTC` 表对应的 `5.661/6.402`。

---

## 四、建议的最小实验包

### E0 — 立即冻结协议边界

1. 不再打开或对照当前 C 身份；承认它已被聚合污染，停止把它叫 pristine。
2. 所有后续诊断显式嵌入 dev593 allowlist，并在开头 assert `set(eval) <= dev593`。
3. 所有报告写出 eval universe SHA、井数和与 dev593 的集合关系；只写 SHA/计数，
   不输出 C 身份。
4. 当前 GOLDPROBE 产物保留为负结果，不删除、不改写，但标记
   “exploratory / C-contaminated / pre-branch only”。

### E1 — exact-A1 四臂 full-path paired replay

`[审阅建议]` 这是最高优先级零提交实验。

1. 以真正得过 `6.501` 的 exact A1 source 为基座，不从 ARM-A control 派生。
2. 只从 dev593 取两个预注册、互不重叠的 held-out well folds。
3. 同一 run 一次生成 base/conservative/balanced/aggressive。
4. model-package 显式跳过，并在报告中引用其 `≤0.0255 ft` contrast 严格上界。
5. 保存共同 `PF_SEED_BRANCH_STATS` 和逐井 branch map。
6. 对四臂分别重放同一 branch map，再分别重放同一 DYN `0.261`。
7. 每个 stage 保存：
   `pre-modelpkg / post-branch / post-DYN` 四臂文件并按井配对评分。
8. 严格保持计时 instrumentation，不再通过删 cell 构建 noGold。

Primary quantities：

```text
Δpre    = RMSE(balanced_pre) - RMSE(base_pre)
ΔpostBH = RMSE(balanced_postBH) - RMSE(base_postBH)
ΔpostD  = RMSE(balanced_postDYN) - RMSE(base_postDYN)
I_BH    = ΔpostBH - Δpre
I_DYN   = ΔpostD  - ΔpostBH
```

`[审阅建议]` 预注册停止规则：

- 两个独立样本都满足 `|I_BH|<0.20`，且井级 95% CI 排除 `I_BH≤-0.60`：
  branch-H1 结案；
- 任一样本 `I_BH≤-0.50`：只允许独立重复，不得直接转提交；
- exact-A1 post-DYN 仍无法把 balanced 推向有利方向：停止追 H1。

### E2 — H2 的 clean-anchor 2×2

同一 eval fold、同一候选池下同时报告：

| anchor | pre-branch | post-branch |
|---|---:|---:|
| contaminated pretrained | paired Δ | paired Δ |
| clean OOF-by-ID | paired Δ | paired Δ |

clean 口径：

- ravaghi 分支对 eval 井只用没见过该井的 fold/已有 OOF prediction；
- fleongg 若拿不到精确 fold membership/OOF mapping，则在 clean anchor 中禁用，
  不得把 opaque pretrained prediction 叫 OOF；
- 这是一项**机制诊断**，不是直接替换 deployed base。

`[审阅建议]` 预注册：

- 两个独立样本都把 `balanced-base` 向有利方向移动至少 `0.5 ft`：H2 获得支持；
- 两样本移动均 `<0.2 ft`，且区间排除向有利方向移动 `0.6 ft`：H2 结案；
- 其余结果保持“未识别”，不凭点估计提交。

### E3 — C1 full-path 至 K=6，再按门扩至 K=10–12

E1/E2 与 C1 可并行，但若 GPU 槽冲突，E1 占第一优先级。
C1 全程 dev593-only、零 competition submission，并保存每个 run 的逐行预测与
`train_wids` 边界证据。

### E4 — 只允许一个 post-hoc 候选

只有 E1/E2 解决识别后，才允许训练一个：

- 极简；
- nested well-OOF；
- signed `α`；
- 只用 inference-safe disagreement；
- 计算量为向量化事后算术；

的 shrinkage gate。

`[审阅建议]` 两个独立外折均为正、pooled 增益至少约 `0.08 ft` 且井级 CI 下界接近正，
才保留；否则终止。不得试一串阈值后挑最优，也不得再引用 oracle `1.16`。

---

## 五、剩余时间的资源配置

### 接下来约 12 小时

1. E0：先修正协议边界和文档状态。
2. E1：exact-A1 post-stage replay。
3. 并行补 C1 到 K=`6`。
4. 没有任何候选因此自动获得提交资格。

### 接下来 24–48 小时

只允许一个通过 clean bench 的候选进入 LB 测量。
`[自测规划]` 在现有 `sigma_LB≈0.05` 下：

- 预期增益约 `0.10`：每臂约 `4` 抽可形成初步功效；
- 预期增益约 `0.08`：每臂约 `6–7` 抽；
- 预期增益约 `0.065`：每臂约 `9–10` 抽，只有因果证据很强才值得。

`[审阅建议]` pilot futility：

- 首批 `3` 个候选 draw 的点均值明显劣于 concurrent control：立即停止；
- 点增益 `<0.03` 且 clean bench 没有稳健 `≥0.08`：不扩样；
- 只有达到预注册效应、运行时、metadata 和出分率门槛才切后续额度。

所有提交仍须用户逐次明确授权。

### 最迟约 2026-08-02

停止开新路线，锁定 final arm：

- C1 强正：final 槽优先 public top-2；
- C1 弱或不明：一个 public best，加一个预先定义、不过度按 public 极值选择的独立 run/arm，
  降低双重 public-selection 风险。

---

## 六、置信度与“什么证据会证明我错了”

| 审阅判断 | 置信度 | 主要反证 |
|---|---:|---|
| GOLDPROBE 几乎必然混入当前 C | `[审阅判断] >0.999999999` | `773` 不是 dev593+C180，或 C 早已正式重定义 |
| model-package 解释不了 `0.97` | `[审阅判断] >0.99` | 存在绕过已审计 gate、直接覆写 submission 的第二路径 |
| 没有第二处显式 gold-off 预测路径 | `[审阅判断] 0.98` | 外部 builder 按 gold 文件存在性隐式分支，或纯重放显示 route 改变 |
| branch/DYN interaction 可能是主解释 | `[审阅判断] 0.45` | exact-A1 两折 post-stage interaction 接近零且排除大负值 |
| H2 artifact 污染比 branch-H1 更可能 | `[审阅判断] 0.75` | clean OOF 2×2 与 contaminated 结果基本相同 |
| oracle `1.16` 不是可提取价值 | `[审阅判断] >0.99` | 完全 nested、inference-safe selector 在独立外折稳定取得大增益 |
| 当前无可信 standalone `0.15` 路线 | `[审阅判断] 0.80` | 新四门全过底座，或 clean bench 稳定发现可部署大增益 |
| C1 值得补 | `[审阅判断] 0.90` | full-path 随机源与实际 submission arm 不同，或无法取得有效 exact runs |
| `2.5%` 可当真实奖牌概率 | `[审阅判断] 0.25` | 至少约 20–30 个 exact-arm 样本证实 stationary Normal 尾部且 private 可迁移 |

---

## 七、审阅后的最终建议

当前最理性的路线不是“接受 `2.5%` 后全部抽签”，也不是“再找一个神奇的 `0.15` 模型”：

> **先承认 GOLDPROBE 的 C 污染并冻结边界；用 exact-A1 四臂 replay 识别
> branch/DYN interaction，用 clean-anchor 2×2 识别 artifact 泄漏；并行完成
> dev593-only C1。只有一个经 clean paired 证据支持的 `0.06–0.09` 候选可以进入
> 用户授权的 LB 测量，其余临近过期额度才用 ARM-A lottery 兜底。**

若 E1/E2 都不支持、C1 也弱，则应诚实接受“当前没有可信突破”，以 lottery 加
final-slot hedge 收尾；这比继续围绕已污染的 oracle 或错误的 standalone `0.15`
目标做高方差试验更可靠。

---

## 八、主要证据定位

- Goldprobe 构件边界：`scripts/build_goldprobe_kernel.py:85-98,143-154`
- C split 计数 validator：`src/validate_lockbox_split.py:110-141`
- 两次 `773` 日志：
  `docs/control_runs/2026-07-29/goldprobe/rogii-goldprobe-{a,b}-20260729/kaggle_output_v1/*.log`
- Goldprobe stage 边界：`docs/control_runs/2026-07-29/goldprobe/GOLDPROBE_REPORT.md:45-56`
- model-package 公式与禁用逻辑：
  `docs/control_audit/2026-07-25/arnavsalkade__rogii-public-6-451-base/rogii-public-6-451-base.py:5187-5264`
- branch-hedge：
  `docs/control_audit/2026-07-25/arnavsalkade__rogii-public-6-451-base/rogii-public-6-451-base.py:5270-5354`
- C1/C2 原始审计：
  `docs/control_runs/2026-07-29/round5_best_of_n_dev593/ROUND5_REPORT.md`
- 本轮实时情报：`docs/INTEL_LOG.md` 的 `2026-07-30 02:38 UTC` 条目
