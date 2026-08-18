# V41 隐藏集运行时消融报告（2026-07-28）

> 全部 Kaggle 运行为 private kernel；本轮 **零竞赛提交**，未触碰 C-lockbox。

## 1. `N=292` 复核：代数成立，但识别结论推翻

用交接给出的同族成功锚点反解：

```text
N = (6.6 * 3600 - 686.785758) / 79.108967
  = 291.663702826508
```

代数无误，回代 A1 得 `T_292=6.60739h`。但新增的四次同代码证据显示：3 井端到端只在
`816.67–924.11s` 波动，拆出的 `c` 却在 `79.11–133.61s/井` 间摆动，说明 JIT、冷读、
缓存预热会在 `F` 与逐井桶之间漂移。因此 **不同意把 292 当已识别隐藏井数**；它只能是
点估计。目前工程区间为 `N∈[239,401]`，绝对外推同时报告 `T_239/T_292/T_401`，主验收
改用同一消融台上三大循环合计耗时的相对降幅。`AGENTS.md` §9 与 INTEL SOP 已据此更正。

## 2. R1：baseline-nonguard

- 构建位置：`docs/control_runs/2026-07-28/v41_runtime_cut_ablation/baseline-nonguard/`
- 私有运行：`jinzhouli/rogii-v41-runtime-cut-baseline-nonguard-20260728a@v1`
- guard 关闭方式：
  1. `RUN_GUARDED_OVERLAP_OVERRIDE=False`，关闭 guarded override 与 gold contact reapply；
  2. selector 的 `wid in train_wells` 同井训练拷贝分支不可达；
  3. `_gold_contact_candidate()` 直接返回空字典，不生成 `contact_md_lookup*` 候选。
- 云端证据：上传/回拉代码 SHA 均为
  `fcb5ddbdaff1bd3e4d90f76a426d91a55c869c6ce2eef65b939d08c8638c39b4`；
  docker digest、GPU、7 datasets、kernel source 四项均一致。
- 日志出现 `guarded_overlap_override: False`、`guarded overlap override disabled`、
  `contact_override: False`；未出现 `Physical model OK`、`GUARDED override done` 或
  `contact_md_lookup` 被选中。
- `submission.csv`：14151 行、无 NaN、id 唯一，SHA
  `b3663e35a9e22b0a965a7d525299af4a61415a7c1912e0b0bf71c08f1b14d9dd`。
- 计时：`T_total,3=825.8607s`，`F=413.6801s`，`c=137.3935s/井`；
  `T_239/T_292/T_401 = 9.2363/11.2591/15.4190h`。三大循环合计 `403.3056s/3井`。
- Kaggle 终态 `ERROR` 是写盘后的旧 SHA 断言，符合交接预期，不是预测链提前失败。

## 3. R2：单变量消融

跨独立运行的 PF/sp45 会漂移：即使在 Gold 变体里，发生在 Gold 之前的
`sp45_projection_submission.csv` 相对 R1 已有 `0.972535 ft` RMSE。因此下面“相对 R1
最终输出”的 diff 包含 run-to-run 噪声，不能全部归因给目标循环。Gold 另有同次运行内的
配对证据：R1 的 `submission_self_verified_anchor.csv` 与最终选中的
`submission_gold_prefix_balanced.csv` SHA 同为
`6ff1a7cb111bbe3a50f795e56afda7f2b3ab9e66152f7468ecea73f544332a49`，逐位相同。

| 单变量 | 相对 R1 输出 RMSE | max abs | 改动行 | `T_total,3` | 三循环合计降幅 | `T_239/T_292/T_401` |
|---|---:|---:|---:|---:|---:|---:|
| 砍 selector | 3.210112 | 6.683893 | 100% | 743.9078s | 48.0731% | 4.9707/6.0406/8.2410h |
| 砍 Gold | 0.868278 | 2.761443 | 100% | 736.0529s | 45.7785% | 5.1701/6.2853/8.5788h |
| 砍 learned likPF | 2.370717 | 5.922908 | 100% | 779.5603s | 12.4063% | 8.1409/9.9206/13.5806h |

判定：

- Gold：跨运行 diff 被上游漂移污染；同运行配对逐位相同只因为本次被选中的 balanced
  profile **命中 0/3 口井**。这不是结构中性；aggressive 同运行命中 3/3 口并产生
  `3.356686 ft` RMSE、最大 `8.3321 ft` 的移动。
- selector：代码路径从 PF selector 改为 ridge，明确是预测改动，不能作为纯优化。
- learned likPF：测试特征改成 carry fallback，明确是预测改动，不能作为纯优化。

## 4. R3：最小 review 版与门槛

- 基底：`v41_devisualized_dynq0261_review`，51 个总 cell / 42 个 code cell。
- 产物：`docs/control_runs/2026-07-28/v41_runtime_cut_minimal_review/`。该件现重新定性为
  **预测改动候选**，不是等价件或中性优化，禁止据此前 3 井零命中结论提交。
- 与 review 基底的源码 diff 只有 code cell 2 一行：
  `RUN_VISIBLE_PREFIX_CALIBRATION = ...` → `False`；selector 与 likPF 均保留。
- 构建 notebook SHA：`cd56e5e928edaf2deb89691566720a44a7d3fce957fe788c851760c13221ca6d`；
  code SHA：`f868f4a314d767fade826e462fa7ae7b24e018c29584b625732e7f1650342cd3`。
- 两次独立计时使用与 R1 相同的 no-guard 计时孪生，仅关闭 Gold；这是为了让 3 口井走
  hidden path，并保留完整逐井计时。review 产物本身不带计时插桩。

| no-gold 私跑 | `T_total,3` | `c` | 三循环合计降幅 | `T_239/T_292/T_401` | 50% 主门槛 |
|---|---:|---:|---:|---:|---|
| run 1 (`...20260728a`) | 736.0529s | 75.7475 s/井 | 45.7785% | 5.1701/6.2853/8.5788h | FAIL |
| run 2 (`...20260728b`) | 675.1789s | 84.6216 s/井 | 39.3145% | 5.7350/6.9808/9.5429h | FAIL |

两次均未达到新版 50% 主门槛；旧口径的 `c<=55/T_292<5.5h` 也均失败。以最坏一轮计，
`c` 距 55 还差 `29.6216 s/井`；最好一轮也差 `20.7475 s/井`。同一 no-gold 代码两次最终输出仍有
`0.318898 ft` RMSE（14151 行全变），再次证明跨运行输出 diff 混有 PF/sp45 运行噪声。

在本轮限定的三个循环中，删除 Gold 会改变预测且单独不够；再砍 likPF，按两次 no-gold 运行中
likPF 的 `15.7077–19.4610 s/井` 直接成本估计，仍只能到约 `60.04–65.16 s/井`，不能过
`55`。因此若一定要过线，最便宜的已测路径是“砍 Gold 后再砍 selector”；但 Gold 与 selector
是预测改动，修正版单消融相对 R1 的观测代价为 RMSE `3.210112 ft`、max abs
`6.683893 ft`、100% 行变化。该组合未运行、未提交，须由用户决定是否值得用提交验证。

## 5. R4

- 登录态 Submit Prediction 弹窗原文：
  `You have 5 submissions remaining today. This resets in 20 hours.`；读完已点 Cancel。
- 榜单 `[公开]`：5805 队；金 5.836、银 6.424、铜 6.460；本账号 6.501，第 921 名。
- 公开 kernel 按 `dateRun` 全量扫到第 11 页（100 条/页），第 12 页起 `Not found`；
  Recent Comments 未见改变本轮任务的官方公告。新近页面候选均无已核实的当前前沿分；
  scheduled 版本或输入链接的历史分均未冒充当前版本分数。

## 6. 置信度与可证伪条件

- `N=292` 已识别：低置信度并已推翻；292 只保留为区间 `[239,401]` 内的点估计。官方井数
  或同运行 warmed-repeat 斜率可以收紧/推翻当前区间与绝对外推。
- R1 hidden path 有效：高置信度。若完整日志出现同井训练拷贝、guard override 或
  `contact_md_lookup` 被选中，即推翻。
- Gold 在本次 3 井的 balanced 选择命中 0 井：高置信度（配对逐位相同且 audit 明示
  `applied_wells=0`）；由此推广到隐藏井中性：**低置信度，已经撤回**。任一无 guard
  隐藏形态井满足 balanced 门控并产生非零移动，就直接证明删除 Gold 会改变预测。
- selector/likPF 是预测改动：高置信度；若在消除 run-to-run 噪声的同运行配对中最终输出
  仍逐位相同，才推翻。
- 隐藏形态预测非确定：高置信度（同代码同镜像两跑最终差 `0.318898 ft` RMSE、全部行变化）。
  若固定代码、镜像和输入的多次 nonguard 运行回到逐位相同，才推翻；其 LB 分数影响量仍待
  train 真值重复实验量化。
