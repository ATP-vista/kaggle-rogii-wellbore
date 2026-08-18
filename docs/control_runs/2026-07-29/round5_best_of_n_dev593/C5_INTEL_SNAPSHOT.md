# Round 5 · C5 当次只读情报快照

核验窗口：`2026-07-29 06:39–07:06 UTC`。本轮零竞赛提交、零额度探测、零
C-lockbox 访问。

## 榜单与本账号

`[公开]` 官方 leaderboard 文件内时间 `2026-07-29 06:54:09 UTC`：

| 项 | 当前值 |
|---|---:|
| 队伍数 | 5,886 |
| 金线（第 21） | 5.686 |
| 银线（第 294） | 6.412 |
| 铜线（第 588） | 6.451 |
| JINZHOU LI | 6.446 / 第 542 / 17 submissions |
| 6.3–6.7 堆积 | 1,293 队 |

`[公开]` 提交列表显示今天 5 个新对象全部仍为 `PENDING`：
control draw 5/6 (`55070895/55070897`) 与 A1-noGold arm-B draw 1/2/3
(`55073374/55073377/55073379`)。今天已使用 5 个槽位，所以本条按 handoff 记
**剩余 0**，没有打开提交对话框或用任何方式探测额度。

原始证据：

- `data/intel/20260729T063905Z/rogii-wellbore-geology-prediction.zip`
  (`ddbf076a…eb84`)
- `data/intel/20260729T063905Z/our_subs.txt` (`07e429b2…bd0`)

## dateRun 全量扫描

`[公开]` 使用 `dateRun`、page-size 100：第 1–11 页有记录，第 12 页原样
`Not found`。原始 1,123 行快照为
`data/intel/20260729T063905Z/kernels_daterun_full.txt`
(`cbe6e0d4…6c98`)。

相对 Round 4 收口后需要新增审计的当前对象：

| ref | 精确页面证据 | 源码/依赖审计 | 结论 |
|---|---|---|---|
| `my0705/rogii-stacked-ensemble-highscoring-6-520` | 当前 V3；Best `6.520 V1`；`903.6 second run - successful`；GPU P100；Apache-2.0 | 当前源码 SHA `1e316efb…21b2`，48 code cells / 6,241 lines；与 arnav 匹配 5,602 行（候选覆盖 89.7613%）；7 datasets 均由 files 端点确认可访问 | **硬门槛 1 FAIL**：评分路径含 `Q0522`、固定 `rows=14151`、`well=00e12e8b`、`rows=4301` 与固定统计签名。它还是 arnav/PF+GBM 同源，不是 blend 多样性。 |
| `brianbovell/akiirolabs-tvt-prediction-model` | 当前 V10；Best `7.572 V9`；`666.5 second run - successful`；GPU T4 x2；Apache-2.0 | 当前源码 SHA `44ff2ef9…6343`，3 code cells / 3,055 lines；与 arnav 匹配 1,770 行（候选覆盖 57.9378%）；3 datasets 均可访问；未命中 Q0522/固定 14151/4301 | **硬门槛 2 FAIL**：只有三口页面时长，没有声明并实测可比的 hidden 自然完成锚点比值，也没有逐井 `F+c` 审计。虽然行覆盖低于 80%，实际仍是 PF + beam + LGBM/CatBoost 的重构，不是新引擎。 |

补充访问说明：`kaggle datasets status` 对 7 个依赖统一返回相同的 API `404`
端点错误；改用只读 `datasets files --page-size 1` 后 7/7 都返回真实文件，因此这是
status 端点问题，不是 dataset 不可访问。

`[公开]` 已知异构线索作者 `tiktoktrendz` 当前仍只有 4 个公开对象；最新 ROGII HMM+GBM
仍停在 `2026-07-26 02:51:11 UTC`，没有本轮新版本。

## 讨论区

`[公开]` 登录态 Recent Comments 当前最活跃仍是 submission format / notebook
exception 求助；置顶官方帖最近评论为 5–7 天前。没有看到 organizer 新规则、hidden
overlap 合法性结论、leak 或 artifact-legality 澄清。

## 置信度与证伪

- 榜单、提交状态、页面分/版本/runtime/license、源码 SHA、固定常数命中：
  **高置信度（约 0.99）**。
- Akiiro “不是新引擎”的语义分类：**中高置信度（约 0.90）**；若其未公开依赖实际调用
  PF/beam/GBM 之外的独立序列引擎，或取得严格 well-level OOF 低相关证据，则本判断被证伪。
- “讨论区无新官方结论”：只覆盖当前登录态 Recent Comments 第一页和置顶项，
  **中等置信度（约 0.85）**；新的 organizer 回复或未进入第一页的官方帖子会证伪。
