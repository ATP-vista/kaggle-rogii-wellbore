# Round 14 执行报告｜2026-08-05｜最后 5×exact-BYOD control

执行窗口：`2026-08-05T03:28:57Z–03:31:03Z`（提交动作）；结果：交接明确授权的五次
不可变 exact-BYOD control V1 hidden rerun 均获 Kaggle 成功回包，并在唯一一次
score-filtered 登记读取中确认为五条不同 competition submission ID、当时全部
`PENDING`。从登记读取后停止访问 submission 状态和分数。

## 1. Launch 时间与延迟

交接目标窗口为 `00:05–00:30Z`，本 session 首次 UTC 检查已经是 `03:28:57Z`，因此
不可能补回目标窗口；仍在 `15:00Z` 硬兜底线前。实际五抽在
`03:30:36.050–03:31:03.140Z` 全部 launch 完。

- `01:30Z`：相对目标窗口上沿延后第 1 小时，预期出分窗口同步后移至少 1 小时；
- `02:30Z`：累计延后第 2 小时；
- `03:30Z`：累计延后第 3 小时；
- 实际相对 `00:30Z` 晚 `3:00:36`，相对交接示例 `00:20Z` 晚约 `3:10`。

若沿用交接给出的约 6–7 小时隐藏重跑口径，五抽预计约在 `09:31–10:31Z` 出分，距
`23:59Z` 截止仍约 `13.5–14.5` 小时。这个时间只是基于历史运行时的工程估计，不是
官方承诺，也没有继续轮询来验证。

## 2. 不可变载体与 fail-closed 复核

五抽全部复用交接指定对象：
`jinzhouli/rogii-arnav-control-byod-pin-20260728a@V1 / scriptVersionId 338352660`。
本轮没有 push 新 kernel、没有修改代码、参数或 metadata。

`[自测]` 03:29Z 重新执行冻结 control 审计并查询 authoring 状态：

- authoring status `COMPLETE`；
- notebook `58` cells / `45` code cells，SHA-256
  `d3f8258e24effe67d29c5ea79b97ef6a981fda04c2e67cd33fd711d06688cb90`；
- `docker_image / enable_gpu / dataset_sources / kernel_sources` 四项全等；
- 可见输出 14,151 行、ID 顺序与 sample 一致、0 NaN/Inf，SHA-256
  `b192d3f348ae00680dc4df942b95cef5fd708c636a741f77dfb6b6e89b9ded4a`；
- Ridge 五折/Overall 与 LightGBM/CatBoost 共 11 条确定性指纹齐全；审计 `PASS`。

该 visible SHA 只证明三口公开样例上的不可变载体性质，不证明五次 hidden 输出相同。
五条不同 competition submission ID 才是五次独立 hidden rerun 的登记证据；本文不把
它们写成五个不同 authoring 版本。

## 3. 五次 Kaggle 受理

| 顺序 | draw | kernel / scriptVersionId | submission id | UTC | submit 正文 |
|---:|---:|---|---:|---|---|
| 1 | 1/5 | exact-BYOD V1 / `338352660` | `55257055` | `03:30:36.050` | `4 submissions remaining today` |
| 2 | 2/5 | exact-BYOD V1 / `338352660` | `55257058` | `03:30:40.833` | `3 submissions remaining today` |
| 3 | 3/5 | exact-BYOD V1 / `338352660` | `55257063` | `03:30:54.047` | `2 submissions remaining today` |
| 4 | 4/5 | exact-BYOD V1 / `338352660` | `55257065` | `03:30:58.600` | `1 submissions remaining today` |
| 5 | 5/5 | exact-BYOD V1 / `338352660` | `55257069` | `03:31:03.140` | `0 submissions remaining today` |

五次命令均显式带 `-f submission.csv`、exit 0，remaining-count 严格为
`4/3/2/1/0`。因为没有 authoring push，本轮未触发 GPU batch-session 上限风险。
`[公开]` 批后唯一一次 CLI 投影只含 `ref/fileName/date/description/status`；五条均存在且
当时均为 `PENDING`。证据见 `official_registration_evidence_20260805.txt`。

## 4. 槽位信号（score-deferred）

**本轮 control 抽最好分 Y = 未读取（五条 `public_score` 均为 `null`），vs 槽 B
`6.446` -> 回分前无法判定“需要 / 不需要”替换槽 B；回分后由 Claude 按同臂规则处理。**

即使未来某条同时优于槽 A `6.437`，既定规则仍不拆两臂对冲：槽 A 只由 shift 抽替换，
槽 B 只由 control 抽替换。本轮没有打开或修改最终两槽页面；现有槽 A
`55151528 / 6.437 / shift` 与槽 B `55056680 / 6.446 / control` 均保持原样。

## 5. 08-05 routine（提交后执行）

`[公开]` leaderboard archive：`data/intel/20260805T0335Z/`，内含
`2026-08-05T03:32:32Z` CSV，archive SHA-256
`43c4a36638cce7d87f8a5195e0b41c59992d73cb0b565023f0885d3d873147de`。

- 6,143 队；金/银/铜为 rank 22/307/614 的 `5.518 / 6.353 / 6.401`；
- 本账号 `6.437`、官方 Rank 936，距铜线 `+0.036`；
- 按 `dateRun` 每页 100 条扫描第 1–11 页共 1,100 refs，第 12 页原文 `Not found`；
- 当日页面最好公开候选仍为
  `evgendvorkin/rogii-physics-lb-7-872-v48` 的 **Best `6.361 V59`**，但精确 V59
  已因固定 `00e12e8b / 4301 / 14151` 与三口可见井 manifest 失败，继续 BLOCK；
- 08-04 晚间四个新页面 Best 分别为 `394.379 V4 / 14.814 V76 /
  1332.268 V9 / 6.511 V22`。前三者页面分直接失格；`6.511 V22` AeroRidge 的
  输入页明确含 `[Private Dataset]`，精确失败底座门槛 3，且页面目录仍含 Q0522
  同源链；没有新异构可用候选；
- Recent Comments 及新增 runtime/final-two/scoring-time 主题均已读；未见组织方新规则、
  官方 leak 或 legality 结论。runtime 波动与 200 井讨论均只是参赛者发言；
- 今日剩余提交为 `0`，证据来自五次实际 submit 回包，不是 quota probe。

Chrome 前置检查为 `node: ok (v24.13.1)`、`browser: ok (Chrome, port 9222)`、
`proxy: ready`。所有 Codex 新建后台 tab 已关闭；用户已有 Submissions tab 未操作。

## 6. 边界、置信度与证伪

本轮没有 quota probe、C-lockbox、公开发布、authoring push、新形状、shift 抽、score
读取/轮询或 final-slot 页面操作。提交确认置信度 `>0.999`；若官方记录缺失任一 ID、
映射到不同对象，或日后将某条改为 rejected/error，即证伪“成功进入判分队列”。
routine 数字只对应 `2026-08-05T03:32Z` 快照；后续榜单变化会使其过期。
