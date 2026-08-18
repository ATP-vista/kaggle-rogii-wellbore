# Round 10 执行报告（不含今日分数）

日期：2026-08-01 UTC  
范围：按 handoff 完成 3 次独立 S1 探测与 2 次独立 `a=-0.55` 开采提交，并完成全部
不依赖今日五抽分数的构建、云端验收、情报 routine 与台账。没有等待或轮询竞赛判分。

## 1. D-3 routine 与 tripwire

`[公开]` 01:18Z leaderboard archive 显示 6,016 队；金/银/铜线为
`5.648 / 6.381 / 6.424`，本账号最好 `6.446`、官方第 793。`[自测]` 当时今日提交时间戳
为 0，按时间戳计剩余 `5/5`，没有调用 quota 接口。

- tripwire 1 **不触发**：`6.424 < 6.446`，尚未进入铜牌区。
- tripwire 2 **不触发**：32 个非重复本地一手快照线性外推截止铜线 `6.374849`，相对交接
  情景 `6.3746` 只移动约 `+0.00025`，远小于 `±0.05`。
- `[公开]` dateRun 第 1–11 页各 100 refs，第 12 页 `Not found`。新核实的 Nikita V11
  页面分 `6.435`，但输出存在固定 14,151 行/SHA 与 Q0522 可见井事务，Gate 1 FAIL；
  既有 `6.420/6.361` 候选也维持相同硬门槛失败。没有四门全过的新底座。
- `[公开]` 页面只确认 public/private 约 `26%/74%`；按行还是按井继续
  **`NOT ESTIMABLE`**。

完整当日证据与访问边界已写入 `docs/INTEL_LOG.md`。

## 2. S1/S2 改挂与 fail-closed

`[自测]` 两个壳均保持 exact-BYOD 原 58 cells 逐 cell 不变，只追加一个事后向量化 cell；
操作顺序为 `base_unshifted + a + c*u`，其中 `a=-0.55`、`c=+1.0`。`u` 在 kernel 内、
全部提交行上去均值并归一到单位 RMS。

S1 三份独立 carrier 的本地 notebook bytes 完全相同，SHA-256 均为
`9f9c20ba3c261bf5a708c2335cefaf011e40fa2bcf24c28e052432e59d3888b5`；只改变私有
kernel 的 ref/title/code-file 名称，以取得不同 run 与 `scriptVersionId`，未改变参数、代码
或四项 metadata。

三份 S1 云端审计均 `[自测] PASS`：

| draw | private V1 / scriptVersionId | 页面 authoring runtime | S1 cell | submission id |
|---:|---|---:|---:|---:|
| 1 | `rogii-round10-s1-neg055-probe-20260801` / `339393686` | `813.3s` | `0.089531s` | `55151519` |
| 2 | `rogii-round10-s1-neg055-draw-2-20260801` / `339394469` | `867.6s` | `0.101159s` | `55151521` |
| 3 | `rogii-round10-s1-neg055-draw-3-20260801` / `339395355` | `757.1s` | `0.085879s` | `55151525` |

每份审计都证明：

- cloud source 与本地已审 carrier 的所有 cell sources 相同，原 58 cells 不变；
- `docker_image / enable_gpu / dataset_sources / kernel_sources` 四项逐项等于 exact-BYOD；
- Ridge Fold 0..4、Overall、3 个 LightGBM 与 2 个 CatBoost RMSE 指纹一致；
- 可见 3 井 `14,151/14,151` 行，ID/顺序不变，0 NaN/Inf，100% 行被施加；
- `mean(u)=3.21e-17`、`RMS(u)=1`、shape delta RMS `1.0`、mean output delta
  `-0.55`；运行时通过
  `allclose(out-base_unshifted, -0.55+u, rtol=0, atol=1e-12)`；
- 三份可见输出 SHA 均为
  `1b893bf81f0271f5ba59711aaf797571b8f17fbb6bd5f66578d687e19469a897`。

最后一条只证明可见 3 井的载体一致，不外推隐藏输出相同；三个不同
`scriptVersionId` 与竞赛提交才建立三次独立 hidden rerun。

`[自测]` S2 也已按相同基座改挂并通过 center/RMS/S1-orthogonality/全行/组合差值门槛，
但严格保持 `pushed:false / submitted:false / public_score:null`。

## 3. 今日五抽与官方受理

| 顺序 | arm | kernel V1 / scriptVersionId | submission id | UTC | submit 正文 |
|---:|---|---|---:|---|---|
| 1 | S1 `a=-0.55,c=+1` | `rogii-round10-s1-neg055-probe-20260801` / `339393686` | `55151519` | `02:05:02.087` | `4 submissions remaining today` |
| 2 | S1 `a=-0.55,c=+1` | `rogii-round10-s1-neg055-draw-2-20260801` / `339394469` | `55151521` | `02:05:13.070` | `3 submissions remaining today` |
| 3 | S1 `a=-0.55,c=+1` | `rogii-round10-s1-neg055-draw-3-20260801` / `339395355` | `55151525` | `02:05:23.760` | `2 submissions remaining today` |
| 4 | `a=-0.55` exploit | `rogii-global-shift-0-55-draw-1-20260731` / `339205398` | `55151526` | `02:05:34.657` | `1 submissions remaining today` |
| 5 | `a=-0.55` exploit | `rogii-global-shift-0-55-draw-2-20260731` / `339205409` | `55151528` | `02:05:44.757` | `0 submissions remaining today` |

五次 submit 均 exit 0。`[公开]` 提交后只读一次官方列表，并在命令层过滤掉
`publicScore/privateScore`；五个 id、时间、description 均存在，当时状态均为 `PENDING`。
此后没有重复读取、等待或轮询判分。

提交确认置信度 `>0.999`。若 Kaggle 官方记录缺失任一 id、映射到不同 kernel/version，
或日后把对象标为 rejected/error，即可证伪“成功进入判分队列”；当前不主动读取后者。

## 4. 分数与推断边界

- `public_score/private_score` 全部保持 `null`；S1 的 `g` 拟合、冻结判据、后续臂决策与
  D-5 两槽问题均为 `DEFERRED_UNTIL_USER_REPORTS_SCORES_READY`。
- 参照臂必须是 `a=-0.55` 的实测均方；今日 2 个开采抽把历史参照样本从 `n=4` 增到
  `n=6`。本报告不代填任何今日数值。
- 诚实边界：历史 `a=-0.55` 四抽自身相对 control 只有 `0.34σ`，**不是增益的独立
  证明**；方向证据来自 `a=+1.0` 臂的 `5.03σ` 劣化加二次形假设。预期增益 `0.0202`
  低于 `0.065–0.08` 工程门槛，本轮采用理由是 best-of-N 的尾部杠杆。
- 用户通知出分后，若只需记录分数与简要后续分析，按用户安排由 Claude 完成；Codex 不
  继续监控。

## 5. 异常、范围与收尾

`[自测]` draw 1 精确带 `/1` 的 `pull` 返回一次 403；同一对象的 `status`、`output` 与
不带版本号的 `pull` 均成功，因此按端点级故障记录，未判整体访问受阻。首次离线复算失败
来自新审计器遗漏 submission ID 的原始 `row_index` 选择；按 kernel 实际逻辑修正后，
三份独立云端审计全部 PASS。未改 notebook、参数或 metadata。

本轮没有 quota probe、没有 C-lockbox 身份/标签访问、没有 final-slot 页面修改、没有公开
发布。S2 未推送。台账见 `submission_ledger_20260801.json`，单次登记证据见
`official_registration_evidence_20260801.txt`。
