# Hidden rerun log readout

日期：2026-07-30  
执行者：Codex Round 8  
范围：D-1，只读已有 submission、官方 API/SDK schema 与本地已归档 authoring-run
日志。零 push、run、fork、竞赛提交、额度探测和 C-lockbox 访问。

## 结论

**隐藏重跑 stdout/log 亦不可取回；D-1 所需读数全部保持 `NOT ESTIMABLE`。**

本账号能访问的 Submission 页面和官方 API 只把每次计分对象连回同一个 notebook
authoring version；它们不暴露该次 hidden rerun 的 kernel session id、stdout、log URL
或 per-submission Logs 入口。notebook 自己的 Logs/Output 是可见三井 authoring run
的单份产物，不能代替 7 次独立 hidden rerun 日志。

因此当前严格状态是：

| D-1 目标读数 | hidden rerun 状态 |
|---|---|
| `guarded_overlap_override` | `NOT ESTIMABLE` |
| `GUARDED override done: overridden=N skipped=M` | `NOT ESTIMABLE` |
| 每口 `override OK ... rows overridden=a/b` | `NOT ESTIMABLE` |
| Gold `applied_wells / max_abs_move` | `NOT ESTIMABLE` |
| hidden guard 覆盖率 | `NOT ESTIMABLE` |
| Gold 是否在 hidden 上 non-no-op | `NOT ESTIMABLE` |
| GOLDPROBE 与 hidden 是否同 regime | `NOT ESTIMABLE` |

这意味着本轮不能据 D-1 平反 GOLDPROBE，也不能把 visible 三井的 guard/Gold 读数外推
到隐藏评分路径。

## 1. Submission 页面没有 hidden log 入口

`[公开]` 登录态 Submissions 页逐条显示 exact-BYOD 的计分记录及共同来源：

```text
55034461 / 55056680 / 55057061 / 55057064 / 55057068 / 55070895 / 55070897
→ jinzhouli/rogii-arnav-control-byod-pin-20260728a
→ scriptVersionId=338352660
```

本轮只读打开 submission `55070897` 的 `Submission Details`。弹窗完整可用字段为：

```text
状态、notebook/version 链接、时间、Score、Description、Select for final score
```

没有 Logs、Output、stdout、session id 或下载 hidden log 的链接。本轮没有勾选最终槽位，
没有保存或改变 description。

## 2. 官方 GetSubmission API 不返回日志或 session id

`[公开]` 本轮调用官方只读 endpoint
`POST /api/v1/competitions/submissions/get/55070897`，完整对象为：

```text
ref=55070897
totalBytes=31203038
date=2026-07-29T03:26:39.320Z
description=BEST-OF-N DRAW 6 ...
fileName=submission.csv
publicScore=6.560
status=COMPLETE
submittedBy=jinzhouli
submittedByRef=jinzhouli
teamName=JINZHOU LI
url=/submissions/55070897/55070897.raw
```

`[自测]` 本地已安装的官方 `kagglesdk` 中 `ApiSubmission` schema 只有：

```text
ref / total_bytes / date / description / error_description / file_name /
public_score / private_score / status / submitted_by / submitted_by_ref /
team_name / url
```

schema 没有 log、stdout、kernel_session_id、rerun_session_id 或 output URL。
SDK 的 kernel-session log endpoint 确实存在，但必须先提供
`kernel_session_id`；submission 对象和页面均未暴露 hidden rerun 的该标识。未猜测
session id，也未遍历内部端点。

`url=.raw` 不是 log URL；按照 C-1 已确定的范围，本轮没有尝试把它下载或冒充 hidden
stdout/CSV。

## 3. notebook Logs 只能证明可见三井 authoring run

`[自测·可见三井 artifact]` exact-BYOD authoring version 已归档的唯一日志为：

`docs/control_runs/2026-07-28/jinzhouli__rogii-arnav-control-byod-pin-20260728a/`
`kaggle_output_v1/rogii-arnav-control-byod-pin-20260728a.log`

其中读数是：

```text
guarded_overlap_override: True
override OK 000d7d20 ... rows overridden=3836/3836
override OK 00bbac68 ... rows overridden=6014/6014
override OK 00e12e8b ... rows overridden=4301/4301
GUARDED override done: overridden=3 skipped=0
Visible-prefix calibration: profile=balanced ...
```

同一 visible output 的 `gold_prefix_submission_audit.json` 为：

```text
selected_profile=balanced
wells=3
profiles.balanced.applied_wells=0
profiles.balanced.max_abs_move=0.0
profiles.conservative.applied_wells=3
profiles.aggressive.applied_wells=3
```

这些值只属于 `14,151` 行、三口可见井的 authoring run。7 个 public score 共用同一
`scriptVersionId=338352660`，却是 7 次独立 hidden rerun；单份 notebook Logs 页无法
区分它们，故不能把上面的 `3/0` 或 `applied_wells=0` 赋给任何一次 hidden score。

## 4. 决策

- D-1：**完成，但结果为“日志亦不可取回”。**
- hidden guard 覆盖率与 Gold 位移：继续 `NOT ESTIMABLE`。
- GOLDPROBE：继续
  `EXPLORATORY / C-CONTAMINATED / TRUTH-ACCESSIBLE /
  ARTIFACT-HOLDOUT-UNPROVEN / ARM-A SOURCE / PRE-BRANCH ONLY`。
- D-4 若后续通过，只能依赖预注册的 clean 留一井 CV 与自身 fail-closed 约束；
  不得把 D-1 当作代理资格证明。

置信度：`0.995`，针对“当前用户可访问的官方 Submission UI/API/SDK 没有暴露
per-submission hidden log”。这不是声称 Kaggle 内部不存在日志。

证伪条件：Kaggle 官方为上述 submission 暴露可验证的一对一 hidden
`kernel_session_id` 或 per-submission Logs/stdout URL，并且日志明确包含目标行；或平台
提供文档证明 notebook authoring Logs 会按每次 Code Competition hidden rerun 分别保存，
并能与 submission id 唯一映射。
