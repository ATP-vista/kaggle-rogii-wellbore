# P-1/P-3 authoring-run incident log

日期：2026-07-30 UTC  
范围：P-1 三次独立 run 与 P-3 单抽的 launch 前可见三井 authoring run。

## 已确认事实

- P-1 draw 1 V1、draw 2 V1：`COMPLETE`。两份云端输出均有完整竞赛输入，且 P-1
  runtime manifest 通过。
- P-1 draw 3 旧引用 V1/V2/V3/V4/V5：`ERROR`，均未形成可提交 artifact。
- P-3 V1/V2：`ERROR`，均未形成可提交 artifact。
- 所有失败在约 38–44 秒发生，早于 P-1 末尾 cell 和 P-3 blend 计算。

失败日志的共同栈：

```text
hw_paths=sorted((CFG.dataset_path / "train").glob('*__horizontal_well.csv'))
train_wids=[...]
FI=FormationPlaneKNN(train_wids, ...)
...
KeyError: 'wid'
```

`FormationPlaneKNN` 只有在 `train_wids=0`、rows 为空时才会在
`self.df['wid']` 抛该异常。日志同时证明 koolbox 等 dataset mount 可读；故当前根因是
该 authoring session 的 competition `train/` 挂载为空，不是 P-1/P-3 改动、依赖缺失、
GPU timeout 或 metadata 变更。

## 端点复核

失败对象的 `status` 与 `output` 均成功，完整日志已下载；`pull` 各返回一次 403。
按 `AGENTS.md` §8.7 这是单端点故障，不判定为三端点全面受阻，也没有绕过或猜测内部
endpoint。

## 处置

- 不修改 notebook code、四项 metadata 或预注册参数。
- 失败 authoring version 不占 competition submission quota，也不计作独立抽样。
- 改为新引用补跑，只有 `COMPLETE` 且可见输出 hard assertions 全过的版本才允许提交；
  notebook code 与 metadata 四字段均未改变。

## 恢复与提交收口

- P-1 新引用
  `jinzhouli/rogii-p1-global-shift-a1-draw-3-retry-20260730` V1：
  `COMPLETE`；`train wells: 773 | test wells: 3`。云端 `submission.csv`
  14,151 行，ID 与 sample 顺序一致、值全 finite、14,151/14,151 行相对末级输入精确
  `+1.0 ft`；runtime increment `0.052878221s`；SHA-256
  `60013a74f2365839baaf09210a4476a820e9b6d11db3c32453a12ee8a839a6d0`。
- P-3 新引用 `jinzhouli/rogii-p3-sp45-w000-retry-20260730` V1：
  `COMPLETE`；`train wells: 773 | test wells: 3`；日志确认
  `sp45_blend_weight: 0.0`。`submission_sp45_learned_w0.00.csv` 与
  `learned_trajectory_submission.csv` 14,151 行逐字节相等，SHA-256 均为
  `86a844e369005c38bffcaf6e7fc9b648e032cf1b2477abb17262627ca58a5f6a`；
  最终可提交文件行数、ID 顺序与 finite 断言通过。
- 两个新引用的 `status` / `output` 成功，`pull` 各只尝试一次并返回 403；仍为单端点
  故障，无绕过。
- `[自测]` competition submission 最终确认 5/5。P-1 第三抽返回
  `1 submissions remaining today`；P-3 返回 `0 submissions remaining today`。
  按用户要求未拉 submission 列表、submission id 或 public score，也未监控判分。

置信度：`>0.999`（针对失败发生在 competition train mount 为空后的确定栈）。

证伪条件：同一失败版本的官方完整日志或 source/output 证明 `train_wids>0`，并显示异常
实际上来自 P-1/P-3 改动；或 Kaggle 官方说明 `CFG.dataset_path/train` 在该版本被挂载
到另一路径且当前代码误选路径。
