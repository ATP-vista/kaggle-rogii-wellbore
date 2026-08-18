# ROGII Wellbore Geology Prediction — 全程记录与复盘

[Kaggle · ROGII - Wellbore Geology Prediction](https://www.kaggle.com/competitions/rogii-wellbore-geology-prediction)
（2026-05-05 → 2026-08-05，6,125 队）的一次完整参赛记录。

这个仓库的价值不在成绩——**最终 private 第 1076 / 6125，没有奖牌**——
而在于它完整保留了一次由 AI agent（Claude Code + Codex）主导的、
每一步都预注册判据并留证的决策过程，以及赛后用全量私榜数据做的复盘。

**→ 先读 [`docs/15_postmortem_final_2026-08-18.md`](docs/15_postmortem_final_2026-08-18.md)（最终复盘，含私榜数据）**

---

## 一句话结论

> 在有强公开 kernel 的比赛里，奖牌线会落在 fork 集群内部，
> **而集群内部的 public 分数是纯噪声**。

实测：

| 群体 | 队数 | Spearman(public, private) |
|---|---:|---:|
| 全场 | 6,125 | **+0.874** |
| public 前 100 | 100 | +0.460 |
| **fork 集群 `public∈[6.40,6.60]`** | **1,216** | **+0.022** |

我们 12 天、57 次提交、全部额度，都花在那 1,216 队挤成一团的区间里。
**在那里按 public 分挑提交，等价于抛硬币。**

我们 private 最好的四条提交，恰好是两个**被我们用 public 证据杀掉**的臂：
其中一条若被选为最终提交，会落在第 637 名——**距铜牌 25 个名次**（实际第 1076）。

对照第一名（private 5.639）的公开写法：他同样遇到「本地 CV 变好但 public 变差」，
**他选择相信本地 CV**，并因此夺冠。他的消融表里，public 最好的单模型 private 最差。

## 仓库内容

| 路径 | 内容 |
|---|---|
| `docs/15_postmortem_final_2026-08-18.md` | **最终复盘**（私榜、名次位移、冠军方案、结论） |
| `docs/14_season_closeout_2026-08-05.md` | 赛季收尾（截止前所写，不含私榜） |
| `docs/01–13_*.md` | 各阶段研究、评审与状态文档 |
| `docs/HANDOFF_codex_round*.md` | 逐轮交接文档（每轮的授权范围、冻结判据、tripwire） |
| `docs/control_runs/` | 每日提交台账、执行报告、云端审计结论（JSON/MD） |
| `docs/progress.md` · `docs/INTEL_LOG.md` | 逐日决策与情报记录（全程未回填改写） |
| `scripts/analyze_*.py` | 全部统计分析脚本（可复现文中每个数字） |
| `src/` · `notebooks/` · `tests/` | 建模与载体构建代码 |
| `AGENTS.md` | 项目铁律（情报时效性、运行时门槛、holdout 保护等，均为踩坑后所立） |

## 方法论上还算有用的东西

- **单位-RMS 扰动恒等式**：对作用于 100% 提交行、在 kernel 内归一化到单位 RMS 的任意形状 `u`，
  `MSE(c) = MSE₀ − 2cg + c²` 是恒等式，与隐藏集井数、井长分布、行占比全部无关。
  一组探测即可精确解出 `g`。见 `docs/13_state_of_play_2026-07-31.md` §2.2。
  （代价：它精确测量的是 public，而 public 在我们的区间里没有信号。）
- **判据预注册**：每一条 go/no-go 判据都在看到分数之前冻结并写入交接文档，
  全程没有一条被事后修改。`docs/HANDOFF_codex_round*.md` 可逐条核对。
- **`AGENTS.md` §11**：holdout 保护必须写成正向 allowlist 断言。
  「从不读禁止名单」的流程照样能把 holdout 打个遍——我们就是这么把自己的 lockbox 污染的。

## 不在这个仓库里的东西

- **竞赛数据**（`data/raw`、`data/processed`）——Kaggle 竞赛规则禁止转发。
- 模型权重、云端 kernel 输出、OOF 预测等一切由竞赛数据派生的产物。
- 保留的唯一数据文件是赛后公开的最终私榜
  `data/intel/20260818T0330Z_final/private_leaderboard_final.csv`。

## 致谢与来源

- 公开基线来自 [`arnavsalkade/rogii-public-6-451-base`](https://www.kaggle.com/code/arnavsalkade/rogii-public-6-451-base)（Apache-2.0）。
  本仓库中派生自该 kernel 的 notebook 沿用其许可与署名。
- 第一名方案：[Ruby · 1st Place Solution](https://www.kaggle.com/competitions/rogii-wellbore-geology-prediction/writeups/1st-place-solution)
  ｜ [代码](https://github.com/IAmAValidUsername/kaggle_ROGII_1st_place_solution_Ruby)
- 全程由 Claude Code 与 Codex 协作完成：Codex 负责构建与提交执行，
  Claude 负责复核、统计与决策，人类负责授权。
