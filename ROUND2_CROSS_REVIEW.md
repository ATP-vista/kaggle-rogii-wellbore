# ROUND2_CROSS_REVIEW

**审计角色：** 第二轮独立交叉复核 reviewer（Kaggle / ML systems / causal audit）  
**审计日期：** 2026-07-30  
**原始证据包：** `ROGII_THIRD_PARTY_REVIEW_ROUND1_EVIDENCE_2026-07-30.zip`  
**冻结意见 A：** `AAA_ROUND1_INDEPENDENT_REVIEW.md`  
**冻结意见 B：** `ROGII_CODEX_REVIEW_REVEAL_AFTER_ROUND1_2026-07-30.md`  
**本轮目标：** 解决分歧并收敛决策，不拼接两份 reviewer opinion。  
**执行边界：** 只读本地取证和复算；未做竞赛提交、额度探测、C-lockbox 身份/标签访问、cloud push/run/fork、公开发布或外部上传。

---

## 0. 证据冻结、完整性与复核方法

两份第一轮报告均保持原样，没有回写或改造。冻结哈希为：

```text
原始 ZIP SHA-256   c1996ef13de1f3b5dadf538bf508070ebc62407c4704cd43b096d818dfd89ea8
Round 1 SHA-256   080b56c84b6024f60ee847bed87f7080a5c87ab9600d50218780d33b5fa86347
Codex SHA-256     a283e50e8fd73928a09b574d507f1480fe25d029d9f2322b31d260cebaa1a14c
```

安全解压后，`MANIFEST_SHA256.txt` 的 **443/443** 个条目均通过 SHA-256 校验。证据包明确排除了原始数据、C-lockbox/development 身份清单、模型二进制和训练 roster（`BUNDLE_CONTENTS_AND_EXCLUSIONS.md:L14-L24`）；因此，凡依赖这些被排除材料的结论，本报告只判“已证明 / 已反驳 / 证据不足”，不会用猜测补齐（`:L26-L32`）。

本轮重新执行了以下独立工作：

- 对 A1 Gold-on / Gold-off notebook 做逐 code-cell AST 语义规范化比较；
- 对 kernel metadata、日志、stage CSV 和最终 CSV 做逐字段、逐行和字节级比较；
- 对 C-lockbox 抽样边界做精确超几何复算，但**未读取任何 C 井身份或标签**；
- 直接解码两份 `goldprobe_truth.parquet`，与 base / aggressive 行级预测重建 oracle 与随机方向检验；
- 复核 Goldprobe 构建器、分析器、base pipeline、C1 构建/分析代码的数据依赖图；
- 重算 model-package 硬界、branch/DYN 向量幅度、oracle、C1/C2、best-of-N、置信区间与产出率。

### 0.1 最终结论摘要

1. **C-lockbox 的 confirmatory 身份已经失效。** GOLDPROBE 从全部 773 井而非 dev593 抽取并评分 80 井；在当前 `593+180=773` 拆分下，单次样本完全避开 C 的概率仅 `1.6008×10^-10`。两次实际样本并集为 156 井，其完全不含 C 的概率为 `3.9046×10^-21`。这不需要、也不允许通过打开 C 身份来进一步确认。
2. **`+0.9677 / t=31.4` 不是 Gold flag 的因果效应。** 该统计量比较的是 ARM-A arnav-control Gold-on（n=8）与 ARM-B A1-noGold（n=3），混合了模型家族、pipeline 对象和独立运行 realization；同家族 A1 Gold-on 只有一抽 `6.501`。高 t 值识别的是两个复合 arm 分布不同，不识别 Gold。
3. **A1 noGold 不是严格“只改一个 flag”，但也没有发现第二条显式预测逻辑。** 去掉两个计时专用 cell、解包 19 个 `_rt_loop(...)` context、统一两个 Gold 开关后，42/42 个 code-cell AST 顺序完全一致。计时删除是有效的 protocol confound；“它造成 0.97”仍只是未证实机制猜想。
4. **GOLDPROBE 不能裁决这个矛盾。** 它已混入 C、预测前真值可由同一解释器读取、严格 artifact holdout 未证明、候选池由 773 缩至 693、源自 ARM-A 而非 exact A1，并在 branch/DYN 前中止。
5. **model-package 可严格排除；branch/DYN 的 loss interaction 仍开放。** common downstream shift 不改变两臂 prediction contrast，却可以改变 loss contrast。现有 branch+DYN 位移 RMS 为 `1.2465 ft`，容量足够，但没有隐藏真值上的因果证据。
6. **当前 C1 不应补到 K=6/12。** 它先在同一 593 井上完成 OOF，再事后切 A/B，且二层 Ridge 非 nested；运行还重训完整模型，而真实 lottery 重复的是固定 artifact inference realization，并且 C1 保存点停在 Gold/branch/DYN 之前。增加 K 只会更精确地回答错误问题。
7. **Gold oracle 与 lottery 都被过度解释。** `1.16` 是 72.9% 可识别行上逐井看过真值后的 value-of-perfect-information；`2.5–5%` 是小样本 Normal plug-in public 情景，不是真实奖牌概率。
8. **当前没有已证实、可部署、运行时合规的 standalone `~0.15` 路线。** 首要诊断是 strict dev593、exact-A1、同运行 paired、完整 downstream、clean-anchor 的 Gold 因果台；它未通过前，exact-BYOD lottery 只能作为高产出率运营 fallback。

---

## 1. Claim matrix

关系列仅使用四类主标签：**一致、部分一致、冲突、一方遗漏**；“双方遗漏”作为新增项单列。

| ID | 议题 / 主张 | 第一轮结论与证据 | Codex 结论与证据 | 关系 | 本轮独立复核结果 | 剩余不确定性 | 最小判别实验 | 对最终策略影响 |
|---|---|---|---|---|---|---|---|---|
| C01 | GOLDPROBE 是否保持 C-lockbox pristine | 未识别该问题；把重点放在 truth 与 artifact 边界 | 指出从全 773 抽 80，几乎必含 C；C 已聚合污染 | **一方遗漏** | **确认，P0。** `C_LOCKBOX_PREREGISTRATION.md:L35-L40,L75-L80` 定义 dev593+C180；builder `:L85-L98` 从全 train 抽样，`:L115-L140` 读取并写 truth。单次 P(无 C)=`1.6008e-10`；实际 156 井并集 P(无 C)=`3.9046e-21` | 仅在“builder 看到的 773 不是当前 593+180 总体”时可翻转；包内 validator/prereg/log 均反对 | **不做身份追溯。** 只需提供证明 773 universe 已在 GOLDPROBE 前正式重定义的版本化记录 | C 不再可作最终确认；所有 Goldprobe 降级为探索性证据 |
| C02 | `0.9677/t=31.4` 是否识别 Gold 因果效应 | 否；强调 noGold 还删除 timers，跨独立运行非确定 | Gold 矛盾未结案；认为 model family 基本可排，timer 不太可能解释 | **部分一致** | **否，且主要问题比 timer 更基础。** t 检验比较 ARM-A arnav Gold-on n=8 与 ARM-B A1-noGold n=3；同家族 A1-on 只有 n=1。模型家族、pipeline 对象、run realization 与 Gold 绑定 | Gold 对 exact A1 的真实平均效应未知 | exact-A1、同 upstream realization、唯一切 Gold、完整 downstream、两个独立 dev593 folds | 撤回“Gold 值 0.97”“唯一变量”“确证效应” |
| C03 | A1 on/off 是否只有显式 Gold 开关差异 | 指出 20 处 `_rt_loop` 与两个 cell 被删、metadata 自相矛盾；非严格单变量 | AST diff 后认为除 timers、prefix 开关外 42/42 一致 | **部分一致** | **两者各对一半。** On=44 code cells，Off=42；去 timer-only cells、解包 19 wrappers、统一开关后 42/42 AST 完全一致。七个生产 metadata 字段一致；off 内嵌 metadata 却称 prediction-preserving，与代码注释 `NOT output-neutral` 冲突 | timer 对 threaded/Numba RNG realization 的实际效应未知 | `{Gold on/off}×{timers on/off}` 同运行或 randomized factorial；更优是冻结 upstream paired | timer 是识别瑕疵，不足以单独解释 0.97；不要继续搜不存在的第二显式 route |
| C04 | 是否存在第二处 `_GOLD_ENABLE=0` 显式预测路径 | 未发现直接第二分支，给低概率 | 以 AST/search 高置信排除 | **一致** | **确认未发现。** 直接 flag 使用只在定义和顶层 on/off；规范化 AST 无其他预测差异 | 外部 artifact/运行环境的隐式依赖无法仅靠 AST 排除 | 冻结输入与随机状态，Gold 前输出逐字节一致、Gold 后按 stage paired | H4 从“第二显式代码路径”降级；关注 arm、artifact、downstream loss interaction |
| C05 | model-package 能否制造约 0.97 contrast | 数学硬界 `0.01275/arm`、两臂最多 `0.0255` | 同意严格排除 | **一致** | **确认。** `move(d)=g d/(1+(d/s)^2)`，`g=.00425,s=6`，最大 `gs/2=.01275`；实际 p95 diff 26.7007>25，stage 被禁用 | 仅若存在未纳入证据的第二覆写路径 | 无需新实验；校验 final pipeline 使用同公式/profile 即可 | 从 H1 中永久移除 model-package 直接解释 |
| C06 | branch/DYN prediction contrast 不变是否等于 loss contrast 不变 | 明确指出 common shift 可改变 RMSE contrast | 明确指出 `2<δ,h>/n` interaction | **一致** | **确认。** `p_on-p_off` 在共同后处理后不变，但 MSE contrast 改变量为 `2⟨p_on-p_off,h⟩/n`。现有 branch 4301 行 +2，DYN 同行 +0.261，合计向量 RMS `1.2465` | Gold displacement 与 branch map 在隐藏误差上的内积未知 | exact-A1 四臂共享同一 branch map，逐 stage paired scoring | branch/DYN 是仍值得一次判别的 H1 子项；不能用“prediction diff 不变”结案 |
| C07 | GOLDPROBE 是否覆盖 deployed exact-A1 full path | 指出台子在 model-package 报错、未到 branch/DYN | 强调源件是 ARM-A control，不是 exact A1；A1 另有 DYN | **一致** | **确认。** `GOLDPROBE_REPORT:L24-L47` 明示源自 exact control 且 pre-branch 中止；因此它只测 ARM-A prebranch Gold profiles | exact-A1 downstream interaction 大小未知 | exact-A1 四臂 post-branch/post-DYN replay | 现有 Goldprobe 不能关闭 H1、不能开启 candidate |
| C08 | Goldprobe 是否实现“预测阶段零 truth access” | 指出 prologue 先将 truth 放入 globals 和 working parquet；未发现显式消费 | 主要聚焦 C 与 artifact；没有否认此边界 | **一方遗漏 / 部分一致** | **边界未强制。** builder `:L111-L140` 在主 pipeline 前读取 TVT 并写 parquet；静态调用图未发现 prediction 显式读取它 | 动态反射、意外文件扫描等未完全可证；现有日志无实际消费证据 | truth 仅在预测进程退出后由独立 scorer 挂载 | 报告只能写“未发现消费”，不能写“物理零访问” |
| C09 | pretrained artifact holdout 是否干净，H2 是否已证明 | 严格 holdout 未证明；实际 eval 被模型见过概率/事实判证据不足 | 将 H2 评为最可能、约 0.75 | **部分冲突** | **边界失败，但实际 membership 仍未证明。** base 优先读 artifact `data/train.csv` 并加载 3 LGBM+2 CatBoost（BASESRC `:L2099-L2106,L2235-L2313`）；包内排除模型二进制/roster。不能从“可能全 773”升级为已证实污染 | 每个 fold trainer 的训练井 roster；另一路 pretrained booster roster | immutable roster hash；或 clean OOF-by-ID / shadow-only 重训 2×2 | H2 保持高价值待判假设，但不能据其点置信度直接改策略 |
| C10 | shadow candidate/reference pool 693 vs hidden 773 的影响 | 未单独量化 | 指出 Gold candidate pool 缩水，可把 balanced-base 推向更差 | **一方遗漏** | **结构事实确认，方向净效应未识别。** eval 80 从 shadow train 移除，所以 Gold 搜索池减少；同时 opaque base artifact 可能仍含 eval | 两种偏差相互抵消还是叠加未知 | 同一 clean anchor 固定候选池做 773-equivalent vs 693 pool paired | 是 Goldprobe 外推限制，不是现成可部署收益 |
| C11 | oracle `1.16` 的覆盖、含义与可部署性 | 72.9% 行上的 truth-conditioned per-well oracle；无稳定跨 run policy | 同意，并增加随机方向检验 | **一致** | **确认。** 119 run-well/568,904 行；base 8.5222→positive oracle 7.3630，64/119 最优 α<0，只有 55/119 改善 | 是否存在新的 inference-safe signal 未被完全穷尽，但现有文件不支持 | 只允许一个预注册、nested、双外折 signed policy；任一折为负即停 | `1.16` 从战略收益表移除，不能为继续调阈值背书 |
| C12 | “全台 oracle 约 0.863”是否是真正上限 | 称为全体理论上限 | 称为 pooled 表观上限 | **一致但措辞均过强** | **双方都需更正。** `7.34973/gain .86265` 是“已识别行用 CSV clipped oracle、未识别行保持 base”的 bookkeeping scenario，不是所有可能 policy 的数学上限 | 未识别行若存在其他方向，理论最优可不同；部署值仍远低于此 | 无；改正口径即可 | 防止把条件场景再次包装成可提取上限 |
| C13 | 随机正/反方向 oracle 是否支持 Gold 正方向 | 未做 | Codex：随机方向均值 7.2495，P(random≤actual)=0.5562，反向 7.169 | **一方遗漏** | **原始 Parquet 逐行独立复现。** actual=7.3629855，reverse=7.1693536；20k 默认 RNG 得 7.2494797、95% `[6.4494,7.9957]`、p=.5562 | 这是条件随机化诊断，不是预注册的总体 p-value；输入 per-well artifact 的生成脚本缺失 | 无需追加；若未来使用，先补完整 provenance | 强化“oracle optimism”判断；不产生 candidate |
| C14 | `goldprobe_per_well_alpha.csv` 与 analyzer 是否可追溯 | 发现 analyzer 将 clip 写入 `max_move`，与“优先最大 alpha”不符；CSV 无生成脚本 | 提到 CSV 生成代码缺失，未突出该 bug | **部分一致** | **确认。** `analyze_goldprobe.py:L91-L130` 将 prior 列作 alpha 比较后写入 clip；版本化脚本不生成 per-well CSV | bug 对各汇总数字的实际影响有限，因为 raw aggressive 可重建；历史选择过程仍不可审计 | 补生成脚本、输入 SHA、确定性测试；不得事后替换旧 artifact | 现有 oracle只作探索性；任何复用前先修 provenance |
| C15 | 当前 C1 是否识别 public→private run transfer | 指出 post-hoc A/B、cross-training、非 nested stack；estimand 错位 | 建议现在补 K=6，再到 10–12 | **冲突** | **支持第一轮。** analyzer 在读完 full OOF 后才切 half（`:L52-L110`）；一级 GroupKFold 用全 593，二层 Ridge 对一级 OOF 再用同 CV、非 nested。K 不能修复标签依赖 | 重设计后 transfer 本身仍未知 | outer split 在任何 fit 前；目标 half 标签零访问；stack nested / 第三训练集 | **停止当前 C1，不补 K。** 只考虑 C1 v2 |
| C16 | C1 的“full path”和随机源是否匹配真实 lottery | 两份报告未明确识别 | 两份报告未明确识别 | **双方遗漏** | **新增。** C1 强制重建 features 并重训 LGBM/CatBoost/Ridge；exact-BYOD lottery 重复固定 artifacts 的 inference stochasticity。Notebook 在 cell 25 写 OOF 后主动 stop，Gold/modelpkg/branch/DYN 都未运行 | 哪一随机源主导 public/private 排名未知 | C1 v2 固定 deployed artifacts，只随机化与 exact arm 相同的 PF/sp45 realization；完整 final stage | 即使修好 split，旧 C1 的结果也不能直接决策 lottery |
| C17 | C2 K=2 平均是否代表可部署收益 | 相对最好单次仅 0.0215，且第二模型 pass 不合运行时 | 同意平均有正方向，但建议继续 C1 | **部分一致** | **确认不可部署。** 11.050121 vs mean 11.183219 是 -0.133097；vs best 11.071636 仅 -0.021515。需要多套完整训练/预测，违反 7.16h/9h budget | K>2 对 OOF 的统计收益未知，但部署约束已足够否决 | 无需 cloud；除非出现近零成本、同一模型内平均 | 不再把 C2 计入可上线增量 |
| C18 | `2.5–5%` 是否是真实奖牌概率 | 否；exact BYOD n=7 为 4.55%，参数与 transfer 不确定 | 否；称 plug-in scenario，并给小增量×lottery | **一致** | **确认。** pooled n=8 P35(<6.371)=2.51%；exact BYOD n=7=4.55%；简单 μ/σ 网格范围 `0.002%–67.6%` | stationary、Normal 尾部、public/private transfer、截止铜线都未校准 | 至少 20–30 exact-arm 样本 + 合格 transfer audit；赛季内很难完成 | lottery 可作高 yield fallback，不得包装为 medal probability |
| C19 | 一条稳定 `0.06–0.09` 增量能否与 lottery 相乘 | 认为无已证实 `~0.15`，lottery 条件 fallback | 建议把搜索目标改为 clean `0.06–0.09` arm | **部分一致** | **数学成立、战略有条件。** pooled plug-in 下 `<6.371` 达 50/80/90% 所需均值移位约 `.055/.073/.081`；但只有 transfer 成立、yield 保持、arm 不漂移时可乘 | 正是当前 C1 未识别的部分 | clean paired candidate + C1 v2 / hidden-safe transfer evidence | 可作为实验门槛，不可当成功概率承诺 |
| C20 | 产出率、额度过期与授权边界 | 强调 exact control 9/9、高 yield；逐次授权 | 强调临近重置时 expiring fallback、逐次授权 | **一致** | **确认。** control 包内完成证据 9/9；A1 family 1/4。每日额度是硬瓶颈，最后有用提交需留约 9h 完成缓冲 | 平台运行时与并发仍可漂移 | 每次只核已有日志/状态；禁止 quota probe | 任何 LB 动作均须逐次用户授权；先保 yield，再谈尾部 |
| C21 | 文档是否把 opinion/范围外推写成事实 | 指出“唯一变量”“零访问”“独立”“prediction-preserving”等过断言 | 指出 C-access 和 lottery/榜单口径问题 | **一致** | **确认。** 特别是 `progress.md:L792-L796` 将 composite arm 写成 Gold 确证；Goldprobe report `:L40` 把有 4 井重叠写为独立；off notebook metadata 与代码注释冲突 | 无 | protocol language review + immutable claim registry | 先修叙事，避免继续错误分配额度 |

---

## 2. 最终共识 findings（P0–P3）

## P0

### P0-1 · 当前 C-lockbox 已被 GOLDPROBE 聚合评分污染，不能再作 confirmatory lockbox

**事实链：**

- C 预注册于 2026-07-25，固定为 180 井；development 为 593 井，总体 773（`docs/C_LOCKBOX_PREREGISTRATION.md:L35-L47`）。
- 预注册要求任何开发评估必须**先按 593 allowlist 筛井，再加载 truth 或 prediction**，禁止对 C 候选井出分（`:L73-L80`）。
- Goldprobe builder 没有读取 dev593 allowlist，而是枚举全部 competition `train/`，日志确认看到 773 井，再随机抽 80（`scripts/build_goldprobe_kernel.py:L85-L100`；两次 log 第 9 行）。
- 之后它直接读取这些井的 `TVT`，写入 `goldprobe_truth.parquet`，并用于本地评分（builder `:L111-L140`）。

**精确复算：**

\[
P(\text{单次 80 井完全无 C})=
\frac{\binom{593}{80}}{\binom{773}{80}}
=1.6008442\times 10^{-10}.
\]

单次期望 C 井数为 `80×180/773=18.6287`。两次 manifest 的 eval 集交集为 4，实际并集 156；在不查看身份的前提下：

\[
P(\text{156 井并集完全无 C})=
\frac{\binom{593}{156}}{\binom{773}{156}}
=3.9045603\times10^{-21}.
\]

**判定：** `c_lockbox_access='none'` 最多只能表示“没有打开身份 manifest”；不能表示“没有接触 C 数据 universe”。C 的身份未泄露给本轮 reviewer，但其 aggregate truth 几乎必然进入过两次 Goldprobe score 与后续选择。C 立即降级为 **CONTAMINATED / NOT CONFIRMATORY**。不得通过打开 C 名单来追溯是哪几口；那不会恢复封存状态，只会扩大污染。

**置信度：** `>0.999999999`，条件是包内当前 773=dev593+C180 定义有效。  
**证伪条件：** 提供 GOLDPROBE 前已经正式、版本化重定义 universe 的证据，证明其 773 与当前 C 拆分无关。

### P0-2 · `0.9677/t=31.4` 识别的是两个复合 arm，不是 Gold flag

Review request 的原始比较为（`docs/09_review_request_2026-07-30.md:L40-L48,L70-L77`）：

```text
ARM-A: arnav control + Gold balanced, n=8, mean=6.526625, sd=0.048879
ARM-B: A1/V41-devis + DYN0.261 + Gold off, n=3, mean=7.494333, sd=0.044298
Delta=0.967708, Welch SE=0.030867, t=31.351
```

这个高 t 值只说明这两个**复合部署对象**的分布不同。它同时绑定：

- arnav-control vs A1/V41-devis 模型家族与构建来源；
- 固定 pipeline 细节和运行时对象；
- Gold on/off；
- 独立运行的 PF/sp45 realization；
- noGold 构件中计时 wrappers 的删除。

唯一同家族的 A1 Gold-on 证据是单抽 `6.501`，与三次 A1 Gold-off 均值相差 `0.9933`，但 n=1 无法估计 Gold-on 的同家族分布；并且 A1 family 的历史出分率仅 1/4（`docs/progress.md:L460-L467`）。ARM-A 均值接近这一单点，不能把家族可交换性“基本排除”。

**判定：** 项目可保留的陈述是：

> ARM-A Gold-on composite object 的八次 public LB 均值比 ARM-B A1-noGold composite object 的三次均值好约 0.968。

不能保留：

> `RUN_VISIBLE_PREFIX_CALIBRATION` 在 hidden 上值 0.97；归因唯一变量已核。

这项修正比 timer/RNG 争论更优先，因为即使 timers 完全 output-neutral，跨模型家族与跨独立运行的 contrast 也不构成 Gold 消融。

**置信度：** 0.995。  
**证伪条件：** exact-A1 Gold-on/off 同运行 paired full-chain，在两个独立 strict-dev593 folds 稳定复现大效应；或足够多同家族、随机交叉的重复证明其分布差异由 Gold 主效应产生。

### P0-3 · 现有 GOLDPROBE 无法解决 Gold 矛盾

它同时存在五类边界错位：

1. **data universe：** 几乎必然混入 C；不是 dev593-only。
2. **truth boundary：** 预测前在同一解释器中创建 `_gp_truth`，并把 truth 写入 working directory（builder `:L111-L140`）。静态搜索未发现模型显式读取，但“不可访问”没有被机制保证。
3. **model/metadata boundary：** shadow train 只控制 filesystem；主代码优先读取外部 artifact `data/train.csv`，并加载预训练 LGBM/CatBoost（BASESRC `:L2099-L2106,L2232-L2313`）。训练 roster 被证据包排除，所以 strict holdout 未证明。
4. **arm/family boundary：** Goldprobe 由 actual lottery 的 ARM-A control 源件构建（`GOLDPROBE_REPORT:L24-L32`），不是 exact A1。
5. **pipeline stage：** model-package builder 崩溃，四 profile 均停在 branch/DYN 前（`:L41-L47`）；exact A1 还有 DYN 0.261。

另有 candidate pool 非对称：80 eval wells 被移出 shadow train，Gold reference pool 由 773 变为 693；而 opaque base artifacts 可能仍来自更大训练 universe。这个 bench 可以说明 aggressive 在其自身受污染、prebranch anchor 上很差，但不能估计 exact-A1 hidden Gold effect。

**策略结果：** 保留全部 Goldprobe bytes，不删除、不重写；统一标记：

```text
EXPLORATORY / C-CONTAMINATED / TRUTH-ACCESSIBLE / ARTIFACT-HOLDOUT-UNPROVEN /
ARM-A SOURCE / PRE-BRANCH ONLY
```

---

## P1

### P1-1 · 当前 C1 estimand 错位；不得按原设计继续 K=6/12

当前流程是：

```text
同一 dev593 的 X,y
  → 每次 run 用 5-fold GroupKFold 生成全 593 OOF
  → 二层 Ridge 再在一级 OOF 上做相同 GroupKFold（非 nested）
  → 保存 control_oof_arnav.parquet 并停止
  → 分析脚本此后才随机切 A/B，计算 run-level half RMSE correlation
```

证据：

- 分析脚本先读各 run 全量 OOF（`scripts/analyze_round5_c1_c2_cloud_oof.py:L52-L92`），之后才在 `:L95-L110` 切 A/B。
- 一级 LGBM/CatBoost 对全 dev593 做 `GroupKFold(n_splits=5)`（C1 notebook cell 12:L5-L7；cell 20:L13-L38；cell 21:L11-L34）。
- Ridge 直接 `fit(oof_preds,y)`，同样使用 `CFG.cv`（cell 23:L1-L13），没有外层 nested folds。

因此，对 B 井的一级 OOF 模型平均使用约 80% 的 A 井标签，约 `236.8/296` 井；A 对 B 同理约 `237.6/297`。更严重的是，Ridge validation fold 的标签通常参与产生 Ridge training rows 的一级 OOF 特征，形成二层信息回流。

此外，本轮发现两个双方都未突出的问题：

- C1 强制重训 features/LGBM/CatBoost/Ridge；真实 exact-BYOD lottery 重复固定 artifact 的 inference stochasticity，随机干预不匹配。
- C1 notebook 在 cell 25 写完 OOF 后主动 `raise RuntimeError`；Gold/model-package/branch/DYN 未执行。分析报告自己称 “stopped before submission cells”（analysis `:L175-L179`），所以“full path”并非 deployed final path。

**判定：** Codex“现在补 K=6，再扩 K=10–12”的建议被否决。K 只降低错误 estimand 的采样误差，不能消除训练依赖或干预错位。

**有效 C1 v2 条件：** outer A/B 在任何 fit 前固定；目标 half 标签零访问；stack nested 或在第三训练集冻结；artifact family 在所有 runs 间固定且其 roster 对 A/B 可审计为 clean；只随机化与 exact lottery 相同的 PF/sp45 realization；最终 stage 完整执行。若当前 deployed artifacts 无法证明对 A/B clean，则该 C1 v2 也不得启动。

### P1-2 · Gold oracle 是 VPI，不是可部署增量；其 provenance 不完整

原始 `goldprobe_per_well_alpha.csv` 重算：

```text
records / unique wells       119 / 117
identified rows              568,904 / 780,354 = 72.9033%
identified base RMSE         8.5222048
positive-direction oracle    7.3629855
reported gain                1.1592193
negative a_opt               64/119
positive improvements        55/119
oracle equals base           65/119
```

“全台 gain 0.86265”计算为：已识别行获得 CSV 中逐井看 truth 后的 clipped oracle，未识别行保持 base：

```text
all-row base                  8.2123865
scenario oracle              7.3497325
scenario gain                0.8626539
```

它是条件 bookkeeping scenario，**不是**所有可能策略的理论上限，更不是部署收益。

原始 Parquet 行级重算还确认：

```text
Gold positive oracle         7.3629855
reverse-direction oracle     7.1693536
random sign mean             7.2494797
random sign 95% range        [6.4494343, 7.9956739]
P(random <= Gold actual)     0.5562
```

也就是说，在固定现有一维 displacement 后，Gold 的“正方向”并不优于随机选择正/反方向；反方向 oracle 甚至更好。这是 oracle optimism 的强诊断，不是一个可部署反向 candidate，因为方向选择仍看了 truth。

可追溯性缺陷：`scripts/analyze_goldprobe.py:L91-L130` 声称优先最大 alpha，却将 clip 写入用于比较的 `max_move` 列；版本化脚本也不生成 `goldprobe_per_well_alpha.csv`。本轮可以从 raw aggressive predictions 重建其数值，但无法审计最初派生文件的完整生成历史。

### P1-3 · best-of-N 是 planning scenario；真实 medal probability 未校准

八抽 pooled arm 混有一次 default-docker `6.566` 与七次 exact BYOD-pin。未来要执行的是后者（`docs/progress.md:L262-L268,L488-L498`），所以 exact arm 应单列：

| 口径 | n | mean | sd | `P35(min<6.371)` | 当前 best=6.446 后 35 抽的期望 final best |
|---|---:|---:|---:|---:|---:|
| pooled 8 | 8 | 6.526625 | 0.048879 | 2.5117% | 6.422024 |
| exact BYOD 7 | 7 | 6.521000 | 0.049920 | 4.5470% | 6.415103 |

即便只看 classical 参数不确定性，exact arm：

```text
mean 95% t interval     [6.47483, 6.56717]
sigma 95% chi interval  [0.03217, 0.10993]
```

在 `μ∈{6.501,6.521,6.541}`、`σ∈{.035,.05,.07}` 的简单网格里，35 抽低于 6.371 的 plug-in 值从 `0.0021%` 到 `67.55%`。尚未建模的项更大：public/private ranking transfer、截止线漂移、失败率、artifact drift 和 selection bias。

因此：

- **接受：** exact-BYOD 是包内最高产出率的现成 arm，production evidence 9/9；适合作 expiring fallback。
- **拒绝：** “我们有 2.5–5% 奖牌概率”或“public best 必然迁移 private”。

---

## P2

### P2-1 · model-package 已排除；branch/DYN interaction 仍未识别

model-package 当前实现：

\[
\Delta(d)=\frac{g d}{1+(d/s)^2},\quad
\max|\Delta|=\frac{gs}{2}=0.01275\text{ ft}.
\]

两臂极端反向也只能改变 RMSE contrast 至多约 `0.0255 ft`。实际 A1 retained artifact 中它因 `p95_abs_diff=26.7007>25` 被禁用，stage vector diff 为 0。

branch/DYN retained visible-stage 重算：

| stage | changed rows | max move | prediction-vector RMS |
|---|---:|---:|---:|
| model-package | 0/14,151 | 0 | 0 |
| branch | 4,301/14,151 | 2.000 | 1.102608 |
| DYN | 4,301/14,151 | 0.261 | 0.143890 |
| branch+DYN | 4,301/14,151 | 2.261 | 1.246498 |

若 Gold 两臂预测为 `p_on,p_off`，共同 downstream shift 为 `h`，则：

\[
(p_{on}+h)-(p_{off}+h)=p_{on}-p_{off},
\]

但：

\[
\Delta MSE_{after}-\Delta MSE_{before}
=\frac{2}{n}\langle p_{on}-p_{off},h\rangle.
\]

所以 prediction contrast 不变不能推出 loss contrast 不变。现有 visible 3 井又由 guard 覆盖真值（`AGENTS.md:L79-L85`），无法用于 hidden 因果判断。branch/DYN 只有**容量证明**，没有解释 `0.97` 的证据。

### P2-2 · Goldprobe 分析器、A/B 独立性与派生文件 provenance 有缺口

- Analyzer 最大-alpha 逻辑错误，见 C14。
- 两次 80 井样本交集为 4，不能称“互相独立”；实际 unique wells 为 156。
- `goldprobe_per_well_alpha.csv` 无版本化生成脚本。
- 随机方向诊断可由 raw bytes 重建，但它仍依赖这个 post-hoc selected one-dimensional artifact，不是预注册总体检验。

这些缺陷不翻转“aggressive 在本 bench 很差”的大效应事实，但使其余精细 oracle/threshold 结论只能作探索性证据。

### P2-3 · C2 的 OOF 平均方向为正，但与 deployed runtime 不一致

两份有效 full OOF：

```text
R1                           11.0716364
R6                           11.2948007
single mean                  11.1832186
two-run rowwise average      11.0501213
vs single mean               -0.1330972
vs best single               -0.0215151
```

“相对单次均值改善 .133”不是可上线 comparator；需要事先知道/生成多次完整模型。相对最好单次仅 .0215，低于工程辨识门槛。C3 的 2×/3× 工作量比例约 1.42–1.46 / 2.13–2.18（`ROUND5_REPORT:L206-L219`），而部署底座已约 7.16h/9h（`AGENTS.md:L195-L205`）。

---

## P3

### P3-1 · 协议语言需要统一降级

以下表述应停止：

- `Gold 在 hidden 上值 0.97`；
- `归因唯一变量已核`；
- `GOLDPROBE 零 C-lockbox 访问`；
- `两个 eval 集互相独立`；
- `review-only prediction-preserving runtime cut`；
- `C1 full-path private transfer`；
- `2.5–5% 奖牌概率`；
- `0.863 是全台理论上限`。

建议统一使用四级 claim status：

```text
MEASURED BYTE FACT / RECOMPUTED QUANTITY / INFERENCE / UNRESOLVED HYPOTHESIS
```

并为每条结论固定：data universe、arm、model family、metadata、pipeline stop point、truth boundary、生成脚本 SHA 和适用范围。

---

## 3. 仍有争议的 findings

| ID | 争议 | 当前最稳健判断 | 置信度 | 会证明判断错的最小证据 |
|---|---|---|---:|---|
| D01 | H2：pretrained artifacts 是否实际见过每个 Goldprobe eval well，并造成 base 偏乐观 | **严格 holdout 未证明；实际 membership 与效应大小未知。** Codex 的 0.75 是 reviewer prior，不是包内可复算概率 | 边界失败 0.99；实际污染 0.50 | 每个 trainer immutable fold roster，或 clean OOF-by-ID 2×2 两折结果 |
| D02 | timers/thread scheduling 是否是 0.97 主因 | AST 显示 timer 是 Gold 之外唯一代码差异；Numba+threads+global RNG 是可信机制候选，但没有 effect measurement | “存在 confound”0.99；“主因”0.25–0.40 | randomized `{Gold}×{timer}` 或冻结 upstream paired 显示 timer 主效应/交互 |
| D03 | branch/DYN 是否解释大部分 0.97 | 有足够位移容量；当前没有 truth-side inner product 证据 | 0.35 | exact-A1 两折 stage interaction；若 `I_BH/I_DYN` 均接近零并排除大负值则关闭 |
| D04 | train-well Goldprobe 与 hidden wells 的 domain shift | 结构上可能，且绝对 RMSE 不同；无法从现有 artifact 分离 H2、pool shrink 与 H3 | 0.50 | 在 dev593 内预注册多折、按 hidden 可观测特征分层，且 clean anchor 复现方向 |
| D05 | public best-of-N 是否迁移到 private | 当前 C1 无效；真实 transfer 完全未识别 | 0.30 | lottery-matched C1 v2，K≥10，rank correlation与top-run regret稳定 |
| D06 | 是否值得在剩余时间做 C1 v2 | 信息值存在，但低于 Gold 因果台；只有在它会改变最终两槽选择时值得 | 0.65 | E1 已结案、云资源仍可用、C1 v2 能严格匹配 deployed random source |

---

## 4. Reviewer 发现归属

## 4.1 被第一轮发现、Codex 漏掉或未充分处理

1. **C1 post-hoc split 与非 nested Ridge 的 estimand 错位。** 这是双方最大的实质分歧；本轮支持第一轮。
2. **Goldprobe analyzer 的 max-alpha/clip 列 bug。** Codex只指出 per-well CSV 生成代码缺失。
3. **预测前 truth 已进入同一解释器与 working directory。** 未发现实际消费，但“零访问”不成立。
4. **A1 off 的 protocol language 矛盾。** 代码明确写 `NOT output-neutral`，notebook metadata 却写 prediction-preserving。
5. **跨 run global-alpha / threshold policy 的双向反转。** 本轮复算：A→B 唯一正结果仅 `.05675`，B→A 反向恶化 `.11083`。

## 4.2 被 Codex 发现、第一轮漏掉或未充分处理

1. **GOLDPROBE 的 C-lockbox P0 污染。** 本轮确认并将其提升为最高优先级。
2. **规范化 AST 证明没有第二处显式 prediction route。** 本轮重跑得到 42/42 exact match。
3. **随机正/反方向 oracle 诊断。** 本轮从 raw Parquet 完整复现 Codex 数值。
4. **Goldprobe candidate pool 693 与真实 773 的结构不一致。**
5. **Goldprobe 源自 ARM-A control 而非 exact A1，且 exact A1 有额外 DYN。**
6. **小而稳定的 `.06–.09` 均值移位可在 plug-in planning 中与 best-of-N 相乘。** 数学正确，但必须附 transfer 条件。

## 4.3 双方都漏掉或没有提升到应有优先级的新内容

1. **`t=31.4` 的主要识别失败是 arm/model-family 混合，而不只是 timers。** 同家族 Gold-on 只有 n=1；这应成为独立 P0，而非把单点接近 ARM-A 均值当作“基本排除家族混杂”。
2. **C1 的 intervention family 与真实 lottery 不匹配。** C1 每次重训 LGBM/CatBoost/Ridge；lottery 重复的是 fixed artifacts 下的 inference realization。
3. **C1 的“full path”在 Gold/model-package/branch/DYN 前主动停止。** 即便修好 A/B，它仍不直接估计 final deployed ranking transfer。
4. **`.86265` 不是全台数学上限。** 它是“unidentified rows 保持 base”的条件场景。
5. **实际两次 Goldprobe eval 并集为 156 井。** 对这个实际 union，完全无 C 的概率为 `3.9046e-21`；比“假设两次独立 draw”更贴近已发生的取样事实。
6. **生产 metadata 的七个相关字段确实相同，但 notebook 内嵌 `our_change` metadata 不是生产 kernel metadata。** 不能用前者的矛盾否定 Docker/dataset 等字段保真，也不能用后者保真证明 prediction equivalence。

---

## 5. 所有关键数字的复算表

### 5.1 证据与数据边界

| 数量 | 复算值 | 输入 / 公式 | 含义 |
|---|---:|---|---|
| ZIP SHA | `c1996ef…89ea8` | 原始 zip bytes | 与第一轮一致 |
| manifest | 443/443 PASS | `MANIFEST_SHA256.txt` | 包内文件完整 |
| C/dev/total | 180 / 593 / 773 | C preregistration | Goldprobe 应先筛 dev593 |
| Goldprobe single P(no C) | `1.600844e-10` | `C(593,80)/C(773,80)` | 单次几乎必含 C |
| single expected C wells | `18.628719` | `80×180/773` | 仅期望，不泄露身份 |
| eval A∩B / A∪B | 4 / 156 | 两 manifest keys | 报告“独立”不准确 |
| actual union P(no C) | `3.904560e-21` | `C(593,156)/C(773,156)` | C confirmatory status 失效 |
| expected unique C in union | `36.326003` | `156×180/773` | 仅聚合期望 |

### 5.2 A1、arm 与 downstream

| 数量 | 复算值 | 解释 |
|---|---:|---|
| A1 on/off code cells | 44 / 42 | On 多两个 timer-only cells |
| `_rt_loop` wrappers | 19（20 mentions 含定义） | Off 全删 |
| normalized AST | 42/42 equal | 去 timers、统一 Gold switches 后无第二预测差异 |
| production metadata | docker/GPU/internet/datasets/kernels/competition/models 全相同 | id/title/code_file/keywords 是对象身份差异 |
| ARM-A | n=8, μ=6.526625, sd=.048879 | 混一条 default docker + 七条 BYOD |
| ARM-B | n=3, μ=7.494333, sd=.044298 | A1 noGold |
| composite contrast | Δ=.967708, SE=.030867, t=31.351 | 非 Gold causal contrast |
| same-family observed point | A1-on 6.501 vs off mean 7.494333 | on 只有 n=1 |
| model-package max/arm | .012750 | `gs/2`, g=.00425,s=6 |
| two-arm package bound | .025500 | triangle inequality |
| branch vector RMS | 1.102608 | 4301 rows × +2 |
| DYN vector RMS | .143890 | 同 4301 rows × +.261 |
| branch+DYN vector RMS | 1.246498 | 同行合计 +2.261 |

### 5.3 Goldprobe 与 oracle

| 数量 | 复算值 | 解释 |
|---|---:|---|
| Run A base/balanced/aggressive | 8.0276 / 8.4956 / 11.2039 | prebranch ARM-A bench |
| Run B base/balanced/aggressive | 8.3996 / 8.4204 / 11.2854 | prebranch ARM-A bench |
| identifiable records/wells | 119 / 117 | A/B 有两口重复井 |
| identifiable rows / all rows | 568,904 / 780,354 | 72.9033% |
| identifiable base | 8.5222048 | row pooled |
| α=.36 / .56 | 9.6664606 / 10.8806174 | 正向 shipped profiles 有害 |
| positive oracle | 7.3629855 | truth-conditioned per well |
| positive oracle gain | 1.1592193 | 仅 identifiable rows |
| conditional all-row scenario | 7.3497325 | unidentified rows 保持 base |
| scenario gain | .8626539 | 非数学全局上限 |
| a_opt min/median/max | -3.2780 / -.045918 / 2.35417 | 多数方向不对 |
| a_opt negative | 64/119 | 53.78% |
| true positive improvements | 55/119 | 其余不改善 |
| reverse oracle | 7.1693536 | 仍需 truth，不可部署 |
| random sign mean | 7.2494797 | 20k, seed 20260730 |
| random sign 95% | [6.4494343, 7.9956739] | 条件随机化 |
| P(random≤actual) | .5562 | Gold 正方向无特殊性 |
| A→B global α | train +.02359；test **-.15441** | 不迁移 |
| A→B threshold | test +.05675 | 低于门槛、仅单向 |
| B→A threshold | test **-.11083** | 方向反转 |

### 5.4 C1/C2

| 数量 | 复算值 | 解释 |
|---|---:|---|
| OOF folds | 5 | full dev593 GroupKFold |
| opposite-half labels in each target OOF model | 约 80% | post-hoc split 导致 |
| A labels used for B prediction model | 约 236.8/296 wells | 期望值 |
| B labels used for A prediction model | 约 237.6/297 wells | 期望值 |
| valid C1 runs | R1, R6 | K=2 |
| R1/R6 RMSE | 11.071636 / 11.294801 | saved parquet |
| two-run average | 11.050121 | rowwise mean |
| vs single mean | -.133097 | 不是部署 comparator |
| vs best single | -.021515 | 低于工程门槛 |
| Fisher n=6,r=.6 | [-.412,.949] | 即使设计有效也很宽 |
| Fisher n=6,r=.8 | [-.033,.977] | 仍跨 0 |
| Fisher n=12,r=.6 | [.040,.873] | 仅示例，不修复 estimand |

### 5.5 Lottery、产出率与运行时

| 数量 | pooled 8 | exact BYOD 7 | 解释 |
|---|---:|---:|---|
| mean | 6.526625 | 6.521000 | future arm 应看 exact BYOD |
| sd | .048879 | .049920 | n 很小 |
| P35(<6.443) | 78.96% | 88.14% | public plug-in |
| P35(<6.420) | 40.19% | 53.31% | public plug-in |
| P35(<6.400) | 15.47% | 23.64% | public plug-in |
| P35(<6.389) | 8.18% | 13.37% | public plug-in |
| P35(<6.371) | 2.51% | 4.55% | 不是 medal probability |
| P35(<6.360) | 1.13% | 2.18% | 尾部外推 |
| E[final best given current best + 35 draws] | 6.422024 | 6.415103 | 条件口径 |

在 pooled plug-in 参数下，保持 35 抽并将均值稳定改善 `d`，达到 `<6.371` 的规划命中率：

```text
50%: d = 0.05484
80%: d = 0.07273
90%: d = 0.08110
```

这些只是**条件 planning thresholds**；若 C1 v2 不支持 public→private transfer，乘法不成立。

生产约束：

```text
exact control evidence       9/9 completed
A1/V41 family evidence       1/4 completed
deployed base estimate       ~7.16h / 9h
2x/3x PF work ratios         ~1.42–1.46 / 2.13–2.18
daily competition quota      5/day; unused daily slots expire operationally
last useful launch buffer    about 9h before 2026-08-05 23:59 UTC
```

---

## 6. 未来行动序列

以下均是**决策设计**，本轮没有执行 cloud 或 submission。

## 6.1 接下来 12 小时

| 顺序 | 行动 | 进入条件 | 停止规则 | 置信度 | 证伪条件 | 授权 |
|---|---|---|---|---:|---|---|
| A0 | 冻结并修正文档状态：C=`CONTAMINATED/NOT CONFIRMATORY`；Goldprobe 加五项 scope 标签；撤回 Gold=.97 与当前 C1 结论 | 立即 | 文档状态、claim registry、旧报告 SHA 均写清后完成；不改旧报告 | 0.99 | 证明 Goldprobe 773 universe 与当前 C 无关 | 本地文档不需新增授权 |
| A1 | 停止当前 C1 K 扩展；把 R1/R6 只保留为 bytes/C2 局部证据 | 立即 | 不再 push R2–R5 replacement，不再计算旧 estimand 的相关 | 0.98 | 证明 outer split 在 fit 前、stack nested、random source 匹配——现有代码反对 | 本地停线不需授权；任何 cloud 需授权 |
| A2 | 本地完成 E1 构件规范、assertions 与 immutable experiment manifest | A0 完成 | 未满足 dev593、truth separation、artifact lineage、same-upstream、stage dump、<9h 设计任一项则不启动 | 0.95 | 静态审计证明某条件已由现有构件满足可简化 | 本地构建/审计不需；push/run/fork 需单次明确授权 |
| A3 | **若用户另行授权**，启动 E1 的第一个 strict-dev593 fold | A2 全通过、预计 <9h | 见下方 E1 invalidation 与 efficacy rules | 0.85（信息价值） | 运行前发现无法隔离 truth 或 clean anchor | 每个 cloud job/push/fork 均需明确授权；本轮未授权 |

### E1 · exact-A1 strict paired full-chain 2×4 因果台

**核心设计：**

1. 以真实 `6.501` exact A1 source 为基座，不从 ARM-A control 派生。
2. 只允许预注册 dev593 allowlist；在任何 truth/prediction load 前 assert eval⊆dev593。不得读取 C identity。
3. 两个互不重叠 outer folds；一个 notebook 只处理一个 fold，避免同进程重复重训超时。
4. predictor 进程只见 test-form inputs；truth 在 predictor 退出后由独立 scorer 挂载。
5. 同一 upstream realization 生成一次 base、PF stats 和 branch map；复制成 off/conservative/balanced/aggressive 四臂。
6. 四臂执行完全相同的 model-package（可显式按已证明硬界 skip）、branch map 和 DYN；计时 instrumentation 保持一致。
7. 每 stage 保存 `pre-gold / post-gold / post-branch / post-DYN` 四臂 bytes，并按井 paired bootstrap。
8. 同时设置两个 anchor：
   - deployed/opaque anchor：只用于复现当前对象；
   - clean OOF-by-ID anchor：eval well 不得被任何 trainer 看过；无法提供 fleongg/ravaghi roster 时，clean arm 禁用 opaque component，不得称 OOF。

**主要量：**

```text
Delta_pre   = RMSE(balanced_pre)   - RMSE(off_pre)
Delta_BH    = RMSE(balanced_postBH)- RMSE(off_postBH)
Delta_DYN   = RMSE(balanced_postD) - RMSE(off_postD)
I_BH        = Delta_BH - Delta_pre
I_DYN       = Delta_DYN - Delta_BH
H2_shift    = Delta_clean - Delta_opaque
```

**无效并立即停止：**

- eval 不是 dev593 子集；
- predictor 可读取 truth/global/parquet；
- clean anchor 的 trainer roster 无法证明；
- Gold 前四臂不逐字节相同；
- branch map 或 timers 在四臂间不同；
- 单次保守预计或实际超过 9h；
- 发生 post-hoc fold/profile/threshold 选择。

**效果停止规则：**

- **保留 Gold 研发：** 两个 folds 均 `Delta_DYN≤-0.08`，pooled well-bootstrap 95% CI 全部小于 0，且 runtime/yield 无退化。
- **关闭 Gold：** pooled `|Delta_DYN|<0.065`，或两个 folds 符号相反。
- **branch H1 获支持：** 任一 fold `I_BH≤-0.50`，只允许一次独立重复，不得直接提交。
- **branch H1 关闭：** 两 folds `|I_BH|<0.20`，且 CI 排除 `I_BH≤-0.60`。
- **H2 获支持：** 两 folds 均 `H2_shift≤-0.50`，即 clean anchor 相对 opaque anchor 把 balanced-off contrast 向有利方向移动至少 `0.50`。
- **H2 关闭：** 两 folds 均 `|H2_shift|<0.20`，且 CI 排除 `H2_shift≤-0.60`。
- 其余一律保持 unresolved，不凭点估计提交。

## 6.2 接下来 24–48 小时

| 顺序 | 行动 | 进入条件 | 停止规则 | 置信度 | 证伪条件 | 授权 |
|---|---|---|---|---:|---|---|
| B1 | 完成 E1 第二 fold；冻结结果 | 第一 fold 有效，不论正负 | 第二 fold 后必须结案，不加第三折追方向 | 0.90 | 第二 fold protocol 失效则整台无效 | cloud job 单次授权 |
| B2 | 仅当 E1 双折过门，训练**一个** inference-safe signed shrinkage gate | E1 Gold 或 H2 有明确可部署信号 | 两 outer folds 任一负；pooled gain<.08；CI 不支持正；出现 post-hoc 多阈值挑优即停 | 0.70 | 预注册 gate 双折均正且跨 split 稳定 | 本地训练可在授权范围内；cloud 另需授权 |
| B3 | 条件性 C1 v2：只在它会改变 final two-slot 决策时做 | E1 已结案、资源仍有、能匹配 exact lottery random source | K=6 明显负则降级 lottery；中间扩至 K=10–12；K≥10 后 ρ≤.3/top-run不稳则停；CI仍宽也停 | 0.65 | ρ≥.6、Spearman/slope/LOO/tail ordering 同向稳定 | 每个 cloud run 需授权 |
| B4 | **若 B2 过门且用户逐次授权**，LB pilot：candidate 3 draws + concurrent exact control | clean bench gain≥.08、runtime/yield pass、arm frozen | candidate 首 3 抽均值劣于 control立即停；点增益<.03且clean证据不足不扩；任何 timeout/metadata drift重置 arm | 0.60 | 预注册 pilot 显著、方向一致、yield不降 | 每次竞赛提交逐次授权；不得批量默认授权 |

C1 v2 不能复用当前“先 OOF 后切 half”的代码。最小合法结构为：

```text
fixed third-party training T / strict outer heldout A,B
+ artifact family fixed across runs and roster-clean for A,B
+ only lottery-matched PF/sp45 stochastic realization varies by run
+ full Gold/modelpkg/branch/DYN final stage
+ run-level A/B RMSE, Spearman, slope, top-1 regret, LOO, tail ordering
```

## 6.3 截止前（2026-08-02 至 2026-08-05 23:59 UTC）

1. **最迟 2026-08-02 锁定 arm。** 之后不再开新模型家族、seed ensemble、第二遍完整模型或多阈值 Gold 搜索。
2. 若 E1/B2 未产生 clean candidate，**关闭 Gold 技术增量线**，exact-BYOD control 作为唯一 expiring fallback；代码、Docker、datasets、kernel sources、依赖和 metadata 任一变化都视为新 arm，旧统计立即失效。
3. 每日临近 quota reset 时，只有在没有合格 candidate 且用户对该次提交明确授权后，才使用即将过期的 slot 做 exact control draw。不得额度探测。
4. 产出率优先：control 证据 9/9；A1 1/4。任何新 candidate 若首批出现 timeout，必须把 expected usable N 乘入决策，不得只看回分均值。
5. 最终两槽：
   - 若 C1 v2 transfer 强且稳定：优先 public top-2；
   - 若 transfer 弱/未识别：一个 public best，加一个事先定义的独立 hedge，避免两个槽都被同一 public tail realization 选择。
6. 按项目已有 9h 上限，最后一次有实际价值的 launch 应在 **2026-08-05 约 15:00 UTC 前**，为完成、回分、失败处理和 final selection 留缓冲。

---

## 7. 每项建议的授权边界

| 行为 | 本轮状态 | 未来要求 |
|---|---|---|
| 本地读取、静态审计、复算、写 Markdown、构建未执行的 assertion code | 已允许并完成 | 不需逐次授权，但不得触碰 C identity/labels |
| 修改旧 Round 1 报告 | **禁止** | 保持冻结；只能新建 Round 2 / errata |
| cloud kernel push / run / fork | 本轮未做、未授权 | 每个 job 或明确批次须用户单独授权 |
| Kaggle competition submission | 本轮未做、未授权 | **每一次**必须用户逐次明确授权 |
| quota probe | **禁止** | 不是“待授权动作”；本请求明确禁止 |
| C-lockbox 身份、标签、manifest 逐井访问或评分 | **禁止** | C 已污染，也不应再申请打开来追溯 |
| dataset/model artifact 上传、外部文件上传、公开发布 | 本轮未做 | 每次需明确授权及目标说明 |
| 最终 two-slot selection | 本轮不执行 | 截止前需用户明确决定/授权 |

---

## 8. 收敛后的最终策略

### 决策树

```text
A0 protocol freeze
  └─ E1 exact-A1 strict paired full-chain
       ├─ 有效且双折 gain>=0.08、CI<0
       │    └─ 仅一个 signed gate → clean pass → 用户授权 LB pilot
       ├─ 有效但 <0.065 / 方向相反
       │    └─ 关闭 Gold；不做 oracle/threshold 追加
       └─ bench 无法满足 truth/artifact/dev593 边界
            └─ 不把 Goldprobe 当证据；Gold 保持 unresolved 但不再耗资源

C1 current design: STOP
C1 v2: only conditional, after E1, if it changes final-slot decision

没有 clean candidate
  └─ exact-BYOD lottery = high-yield operational fallback
       └─ 不称 2.5–5% medal probability；每抽逐次授权
```

### 最终判断

- **技术上已证明：** C 已失去 confirmatory status；model-package 不能解释 0.97；当前 C1 不识别目标；oracle/lottery 被过度解释。
- **技术上仍可测：** exact-A1 Gold×downstream×clean-anchor paired effect；lottery-matched C1 v2。
- **战略上最高价值：** E1；它一次解决 arm、stage、truth、artifact 和 interaction 边界。
- **战略上不值得：** 原 C1 续 K、C2 full-model ensemble、继续用 oracle 1.16 调阈值、为 model-package 重跑、再跑一个完整模型 pass。
- **当前可执行 fallback：** 完全相同的 exact-BYOD control，因 9/9 yield；但 success probability 未校准。
- **当前不存在：** 包内已证实、运行时合规、可部署且可合理承诺 `~0.15` 的独立突破。

---

## 9. 审计留痕与复算产物

本轮主要原始证据：

- `docs/C_LOCKBOX_PREREGISTRATION.md`
- `scripts/build_goldprobe_kernel.py`
- `scripts/analyze_goldprobe.py`
- `docs/control_runs/2026-07-29/goldprobe/`
- `docs/control_audit/2026-07-25/arnavsalkade__rogii-public-6-451-base/rogii-public-6-451-base.py`
- `docs/control_runs/2026-07-28/a1_redraw_dafd4ce/`
- `docs/control_runs/2026-07-29/a1_nogold_draw/`
- `scripts/analyze_round5_c1_c2_cloud_oof.py`
- `docs/control_runs/2026-07-29/round5_best_of_n_dev593/`
- `docs/progress.md`
- `AGENTS.md`

本地复算脚本与输出：

```text
/mnt/data/round2_analysis/round2_recompute.py
/mnt/data/round2_analysis/round2_recompute.json
/mnt/data/round2_analysis/parquet_read_simple.py
/mnt/data/round2_analysis/recompute_signflip_raw.py
/mnt/data/round2_analysis/goldprobe_signflip_raw.json
/mnt/data/round2_analysis/goldprobe_signflip_raw_records.csv
```

其中 `round2_recompute.*` 负责证据哈希、AST、stage、C1/C2、lottery 与三点二次响应的 transfer 诊断；**最终报告中的 clipped positive/reverse/random-sign oracle 数字以直接读取 raw Parquet 的 `recompute_signflip_raw.py` / `goldprobe_signflip_raw.json` 为准**，不使用三点二次 surrogate 代替 clipping。

这些脚本没有联网、没有调用 Kaggle、没有读取 C 身份清单。原始两份 reviewer 报告继续作为冻结 opinion 存档；本文件是第二轮独立判决，不替换它们。
