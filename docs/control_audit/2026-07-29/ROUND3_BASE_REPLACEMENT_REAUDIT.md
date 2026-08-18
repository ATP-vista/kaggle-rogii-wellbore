# Round 3 换底座回溯重审（2026-07-29）

> 范围：执行 `docs/HANDOFF_codex_round3_2026-07-28.md` 附录 A。`>0.15`
> 只用于增量效应测量，不用于抽签底座替换；同源性也不是换底座的排除理由。
> 本次只读审计，没有竞赛提交，也没有触碰 C-lockbox。

## 结论先行

| 精确候选 | 页面分 | 可见井硬编码 | 运行时 | 依赖 | license | 四项结论 |
|---|---:|---|---|---|---|---|
| `evgendvorkin/roggi-physics-lb-7-872-v48@V59` (`338134500`) | `[公开]` 6.397 | **FAIL**：Q0522 固定 `00e12e8b`、4301 行、14151 行统计和固定 SHA | `[公开]` 830.5s successful，T4×2 | **PASS**：竞赛 + 7 datasets 当前均可列文件 | Apache-2.0 | **BLOCK** |
| `lucifer19/rogii-geoanchor@V9` (`338415852`) | `[公开]` 6.498 | **FAIL**：内嵌同一 Q0522 事务与固定签名 | `[公开]` 801.5s successful，T4×2 | **PASS**：6 datasets + 2 notebook sources 当前可访问 | Apache-2.0 | **BLOCK** |
| `prvsiyan/rogii-public-score-frontier-ii-visuals@V8` (`338353575`) | `[公开]` 7.505 | **PASS**：scoring transaction 从运行时 branch report 取井名/行数/方向；无固定目标井或固定 shape | **PENDING**：`[公开]` 500.8s successful、CPU，但只是 3 口公开样例，不能外推 hidden 出分率 | **PASS**：6 datasets + `AmgedAlfaqih/7-091-public` 当前可访问 | Apache-2.0 | **NOT READY**：其余三项通过，hidden-scale runtime 未闭环 |

因此，V59 的原结论“不能作为抽签底座”仍成立，但**理由已更正**：不是因为只好
`0.104 < 0.15`，也不是因为同源，而是精确 V59 自身违反第一条硬门槛。

对原 Round 3 T2 逐项回溯，真正以“`<0.15` / 同源”作为排除理由的只有精确 V59。
HMM 件原本因 12h/0 output、三个依赖缺失和 license 未确认被拦截；hybrid neural 件因
两个 kernel source 已删除、实际成功路径为 fallback 被拦截，均不是这两个错误理由，
所以附录 A 不会让它们恢复成候选。GeoAnchor V9 与 Frontier-II V8 是为避免漏掉相邻同源
底座而额外纳入的统一四项审计。

Frontier-II V8 的硬编码、依赖和 license 三项通过，但 500.8 秒只覆盖 3 口公开样例，
按项目“3 井不能外推 hidden runtime”的硬规则，运行时项只能记 **PENDING**，不能宣布
四项完整准入。即便暂按附录 A 的统一规划假设（页面分 `+0.062`，仅作规划、不是已确认的
环境惩罚），它的 `μ≈7.567`；沿用附录的 `N=43` 近似，`E[最好一抽]≈7.37`，显著劣于
control 的规划 `μ≈6.545 / E≈6.34`。因此没有理由为这个已被 control 规划支配的候选再做
hidden-scale runtime 私测；这里没有把页面分设成技术准入阈值，而是用它做通过硬审后的
底座优先级规划。

## 1. 精确 V59

`[公开]` 登录态页面明确显示 `version 59 of 67`、`Public/Best 6.397 V59`、
`830.5 second run - successful`、Apache-2.0。Input 页列出竞赛源与 7 个 datasets；
本 session 对每个 dataset 执行 `datasets files --page-size 1` 均成功。

精确 V59 的 scoring cell 原文包含：

```python
_EX_LABEL = 'Q0522'
_EX_EXPECTED_BASE_SHA = 'b192d3f3...'
_EX_EXPECTED_STATS = {'rows': 14151, ...}
_EX_EXPECTED_WELL = '00e12e8b'
_EX_EXPECTED_ROWS = 4301
```

随后要求 base SHA 或 14151 行统计逐位匹配，并要求唯一 applied branch 恰为
`00e12e8b / shift=2.0 / rows=4301`；隐藏形态改变任一项就抛异常。因此这不是普通的
可见输出文字，而是会影响 hidden scoring transaction 的硬编码守卫。

本地 output 旁证：
`data/intel/20260728T1607Z/triad-v59-output/q0522_experiment_summary.json`，其中
`target_well=00e12e8b / target_rows=4301 / source_file_sha_exact=true`。

## 2. GeoAnchor V9

`[公开]` 登录态页面显示精确 `V9 / scriptVersionId=338415852`、`Public/Best 6.498`、
`801.5 second run - successful`、Apache-2.0。它不是普通 GeoAnchor V2；V9 的标题与
正文明确为 `GS1.30 + Q0522 Full-Source Frontier`，源码含同一
`_EX_EXPECTED_WELL='00e12e8b'` 与 `_EX_EXPECTED_ROWS=4301` 事务，故第一项 FAIL。

V9 Input 页列出 6 datasets，以及
`evansussex/rogii-public-score-frontier-lab-visuals`、`AmgedAlfaqih/7-091-public`；
datasets 均可列文件，两个 notebook source 的 `status` 均为 `COMPLETE`。

本地 output 旁证：
`data/intel/20260728T1607Z/triad-geo-v9-output/q0522_experiment_summary.json`；其 SHA 与
V59 的 Q0522 summary 相同，均为
`308a1deb1c3e159e9e56e3747b7699134a033e4d908f4fcea6408644ea6bffe6`。

## 3. Frontier-II V8

`[公开]` 精确 `V8 / scriptVersionId=338353575` 页面显示 `Public/Best 7.505`、
`500.8 second run - successful`、CPU、Apache-2.0。其 DYNQNEG1220 scoring transaction：

- 从 `pf_seed_branch_hedge_report.csv` 读取所有 `reason == applied` 的井；
- 从本次 `sample_submission.csv` 拆出井 ID，并逐井核对 report 的 `moved_rows`；
- 方向来自本次 report 的 `shift` 符号；
- 只固定全局幅度 `-1.220 ft`，没有固定目标井、4301、14151 或固定输出 SHA；
- `visible_shape_constants_used=False`，不匹配即 fail closed。

页面输出和运行后可视化当然会显示三口作者样例井及 14151/4301，但这些是**本次公开
运行的输出/后置可视化**，不是 scoring transaction 的选择常数，不能误判成 Q0522。

依赖为竞赛 + 6 datasets + `AmgedAlfaqih/7-091-public`；本 session 均能列文件或取得
`COMPLETE` 状态。故硬编码、依赖、license 三项通过；运行时只有 3 井页面证据，记
**PENDING**。若未来要把它升级成实际抽签底座，必须补同族 hidden 成功锚点或获授权的
private hidden-path 配对计时，当前不具备四项完整准入资格。

## 4. 端点保真与访问状态

三个精确历史版本的 CLI `pull <owner>/<kernel>/<version> -m` 都返回
`403 GetKernel`。按项目三端点 SOP，同一精确 ref 的 `status` 均成功且为 `COMPLETE`，
`output` 也成功，因此判定为**历史源码 GetKernel 单端点故障**，不是访问全面受阻。

同时，`kernels output .../<version>` 对 Frontier-II 实际返回了最新 runtime-safe output，
不能替代精确 V8 源码；本报告的 exact-version 代码结论只来自登录态页面中
`scriptVersionId` 锁定的 notebook iframe，不把该 output 冒充 V8。

## 置信度与可证伪条件

- V59 / GeoAnchor 的 Q0522 BLOCK：**高**。可证伪条件是精确 hidden-ready 源码证明这些
  固定签名在隐藏运行前被删除或被一个可靠的 hidden-shape guard 跳过；当前精确页面没有。
- Frontier-II V8 三项 PASS、runtime PENDING：**高**（对“不能由 3 井外推”的程序性
  结论）。可证伪条件是取得同版本 hidden-scale 成功记录，或同族锚定的获授权配对计时。
- `+0.062` 规划惩罚与 best-of-N 数字：**低到中**，仅按附录 A 复述规划假设。
  同版本多次本账号 hidden rerun 会推翻或更新它。

## 本次没有做

- 没有上传或运行任何这三个公开底座；没有竞赛提交。
- 没有把 V59 的页面 6.397 当作本账号已复现分数。
- 没有用 V60、GeoAnchor 最新版或 Frontier-II V20 代替精确历史版本作结论。
- 没有触碰 C-lockbox。
