# 最终复盘 ｜ ROGII Wellbore Geology Prediction ｜ 2026-08-18

比赛已于 `2026-08-05 23:59Z` 结束并公布 private 榜。本文用**赛后可得的全部数据**
回答项目全程最大的那个未知量，并给出最终结论。

数据来源：私榜全量 6,125 队（`kaggle competitions leaderboard --show --csv` 分页取得，
存 `data/intel/20260818T0330Z_final/private_leaderboard_final.csv`）、
最终 public 榜 6,126 行、我们全部 46 条已判分提交的 public/private 双分。

---

## 1. 最终结果

```text
最终两槽    槽 A  55151528  public 6.437  ->  private 9.422    (a=-0.55 位移臂)
            槽 B  55056680  public 6.446  ->  private 9.456    (exact-BYOD control)
最终名次    public 989 / 6126   ->   private 1076 / 6125       下滑 87 名
```

私榜奖牌线：

| | rank | private |
|---|---:|---:|
| 🥇 金 | 22 | 6.543 |
| 🥈 银 | 306 | 8.580 |
| 🥉 **铜** | **612** | **9.164** |
| 我们 | 1076 | 9.422 |

**距铜牌 464 名 / `0.258` 分。没有奖牌。**

赛事规模（官方 recap）：16,426 注册、6,956 参与者、6,125 队、161,975 次提交、119 国。

---

## 2. 那个未知量的答案：public 在我们所处的区间里**完全没有信号**

项目全程把「public/private 按行还是按井切分」标注为 `NOT ESTIMABLE`，
并说它同时决定 (a) 所有 LB 拟合的迁移性和 (b) best-of-N 本身的迁移性。
现在可以直接测量了：

| 群体 | 队数 | Spearman(public, private) | 名次位移中位数 |
|---|---:|---:|---:|
| 全场 | 6,125 | **+0.874** | 324 |
| public 前 100 | 100 | +0.460 | 116 |
| **fork 集群 `public∈[6.40,6.60]`** | **1,216** | **+0.022** | **486** |

**全场看 public 是有信息的；但在我们所处的 fork 集群内部，相关性是 `+0.022` —— 零。**

我们 12 天、57 次提交、全部额度，都花在这 1,216 队挤成一团的区间里。
**在这个区间里按 public 分挑选提交，等价于抛硬币。**

同一结论在我们自己 39 条抽签区提交上独立复现：

```text
public∈[6.40,6.60] 的 39 条自有提交
  Pearson  r = +0.168  (p = 0.307)      <- 与 0 不可区分
  Spearman ρ = +0.184  (p = 0.263)
  回归斜率 dprivate/dpublic = +0.251
  -> 12 天把 public 从 6.566 推到 6.437（改善 0.129），private 最多只换来 +0.032
```

---

## 3. 最刺眼的一件事：我们杀掉的两个臂，是我们 private 最好的四条提交

按 private 排序，我们 46 条提交的前四名：

| private | public | 提交 | 当时的处置 |
|---:|---:|---|---|
| **9.188** | 7.504 | ARM-B draw 2 | **07-29 因 public 差 1.0 判定崩盘，整臂关闭** |
| **9.210** | 7.446 | ARM-B draw 1 | 同上 |
| **9.231** | 7.533 | ARM-B draw 3 | 同上 |
| **9.269** | 6.553 | P-3 `w_sp45=0.00` | **07-31 因「无正增益」战略淘汰** |
| 9.385 | 6.503 | Round 9 位移 draw 2 | 保留 |
| … | | | |
| 9.422 | **6.437** | **实际选定的槽 A** | public 最好的一条 |

反事实：

| 若选定 | private | private rank | 与铜线 |
|---|---:|---:|---|
| ARM-B 最好一条 | 9.188 | **637** | **差 25 名** |
| P-3 `w_sp45=0` | 9.269 | 723 | 差 111 名 |
| 实际槽 A | 9.422 | 1075 | 差 463 名 |
| 实际槽 B | 9.456 | 1429 | 差 817 名 |

**如果我们选的是那个在 07-29 被判「崩盘」的臂，最终会落在第 637 名，
距铜牌 25 个名次。**

必须同时说清楚：**这不是「当时该选它」的意思。** 在只有 public LB 一个仪器的前提下，
ARM-B 的 `7.5` 与 control 的 `6.5` 相差 20 个 σ，任何理性决策都会关掉它。
真正的错误在上一层——**我们只有这一个仪器。**

---

## 4. 冠军做了什么（以及他怎么正好避开了这个坑）

第一名 **Ruby**（private `5.639`，public 榜第 31 → private 第 1）的公开写法：

**任务重构**：不做回归，**做二维对齐 + 交叉熵分类**。
水平井 345 个位置（32 倍下采样，1,024 可见 + 10,000 目标区），
typewell 400 个位置（末个可见 TVT 上下 ±100 ft，0.5 ft 分辨率）；
训练目标是围绕真值对齐位置的指数平滑概率分布，沿 typewell 维归一化。
附加 Huber loss（对概率图期望路径）与 GR 惩罚项。

**模型**：标准 2D U-Net + ConvNeXt 主干（`timm/convnext_small.in12k_ft_in1k_384`），
LayerNorm 换 BatchNorm，平均池化+插值优于可学习上下采样。

**特征**：typewell GR（用可见区标定）、水平井分箱统计（GR 均值/缺失率/标准差/斜率/
二次拟合系数与残差）、typewell×水平井交互、粒子滤波二维概率热图作为通道、
XY 邻居特征（局部平面假设 `ΔTVT = aΔX + bΔY − ΔZ`）。

**增广是重点**：Z-shift（保持 `TVT+Z` 不变重采样路径，用真实 TVT 差分做 block bootstrap）、
GR 变换（`GR' = a·GR + b`，逼模型看形状不看绝对值）、反向路径、MD 拉伸、
2D 通道遮蔽、尾部裁剪、PF 通道扰动（防走捷径）。

**他自己也踩到了同一个陷阱，但选择相反**：

> "Adding XY-neighbor information consistently improved local CV but hurt the public
> leaderboard… None of these statistics explained the leaderboard degradation…
> **I attribute the discrepancy to inconsistent labels and chose to trust the local CV**"

他的消融表把这件事量化到了极致：

| 模型 | 本地 CV | Public LB | Private LB |
|---|---:|---:|---:|
| 加权集成 | 4.627 | 5.980 | **5.639** |
| 0719_V1 default | 5.09 | **5.648**（public 最好） | 6.130 |
| 0801_V1 default | 5.16 | 5.723 | 5.884 |
| 0724_V1 + XY | 4.86 | 6.095 | 5.831 |
| 0801_V2 + XY | **4.80**（CV 最好） | 6.166 | 5.937 |
| 0803_V2 + XY + PF | 5.00 | 6.185 | **5.778**（单模型 private 最好） |

**public 最好的单模型（5.648）private 最差（6.130）；public 最差的几个反而 private 最好。**
CV 与 private 同向，public 与 private 反向。他因为相信 CV 而拿到第一。

另外值得记的一句：**"Most of the code was written with Codex using GPT-5.5/5.6."**
冠军用的是和我们同一类 AI 工具链。**工具不是差距，方法论才是。**

其余头部方案的取向高度一致（都不是我们 fork 的那套 PF+GBM 回归）：

| 名次 | 方案 |
|---:|---|
| 2 | AnchorCNN — 条件概率路径建模 |
| 6 | PF, PF, PF, PF, Physics and Row-Level Bagging |
| 26 | Stacked UNet + 合成井预训练 |
| 35 | HRNet-W18 encoder + U-Net decoder |

**头部把它当成序列/图像对齐问题；fork 集群把它当成表格回归问题。**
这条分界线基本就是私榜前 300 名和后 5,800 名的分界线。

---

## 5. 结论

1. **12 天窗口里 fork 公开底座是对的**（我们自研一天做到 8.001，公开底座一步 6.566），
   但 fork 的天花板就是 fork 集群，而集群内部的 public 分数**没有任何私榜信息**。
2. **本赛季我们做的每一项测量都是在噪声上做的。** `b = -0.4766 ± 0.0987`（4.83σ）
   在 public 上是真的；它在 private 上的体现是槽 A 比槽 B 好 `0.034` ——
   而同期 private 的 run-to-run 波动是 `0.061`。所有 best-of-N、所有形状探测、
   所有方差争论，都发生在一个与目标不相关的坐标里。
3. **唯一真正致命的决定，是 07-25 换底座时没有同步重建离线验证台。**
   H2 杀死的是「用公开 artifact 在训练井上做 holdout」，
   **没有杀死「自己按井级 GroupKFold 重训一套 artifact」**。
   代价约 3–5 天，换回的是每天 20–40 次本地实验而不是每两天一次 LB 实验。
   冠军的写法证明：有台子的人，正是靠**在台子和 public 冲突时相信台子**赢的。
4. 可复用的规律：**有强公开 kernel 的比赛，奖牌线落在 fork 集群内部，
   而集群内部的 public 分数是纯噪声。** fork 只能把你送进集群；
   送出去要靠一个你自己信得过的离线台子。

---

## 6. 数据与复现

- 私榜全量：`data/intel/20260818T0330Z_final/private_leaderboard_final.csv`
- 我们 46 条提交的 public/private 双分：`kaggle competitions submissions --csv`
- 冠军方案：<https://www.kaggle.com/competitions/rogii-wellbore-geology-prediction/writeups/1st-place-solution>
  ｜ 代码 <https://github.com/IAmAValidUsername/kaggle_ROGII_1st_place_solution_Ruby>
- 逐日决策全记录：`docs/progress.md`、`docs/INTEL_LOG.md`
- 赛季中期收尾（截止前所写，未含私榜）：`docs/14_season_closeout_2026-08-05.md`

> `docs/14_season_closeout_2026-08-05.md` §4 在**看到私榜之前**就写下了
> 「唯一该改的是没把离线台子拿回来」。本文的数据证实了那个判断，
> 但也说明当时低估了严重性——不是「迭代慢」，是**整个坐标系是错的**。
