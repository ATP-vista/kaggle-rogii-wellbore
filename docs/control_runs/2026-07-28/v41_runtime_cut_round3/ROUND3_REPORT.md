# V41 runtime cut · Round 3 report（2026-07-29，完成）

> 范围：执行 `docs/HANDOFF_codex_round3_2026-07-28.md` 及附录 A。用户只授权上传并运行
> `control-r2`、`A1-noGold-r2` 两个 exact private measurement kernels；本轮没有竞赛提交，
> 没有触碰 C-lockbox。

## 结论先行

1. **A1-noGold 通过出分率口径验收。** 两次独立 paired warmed-repeat 的
   `m_noGold/m_control` 分别为 **0.727549 / 0.711589**，均满足 `<=1.0`。
2. **Gold 删除仍是预测改动，不是中性件。** 它通过的是“用未知符号的预测改动换确定的
   运行时/产出率”的门槛，不是预测等价门槛。
3. **附录 A 重审后，精确 V59 仍然 BLOCK，但理由已纠正。** 它不是因为
   `0.104<0.15` 或高度同源被拒，而是其自身 Q0522 scoring transaction 固定了
   `00e12e8b / 4301 / 14151 / SHA`，违反可见井硬编码硬门槛。
4. 这两个新私测都按预期在写完报告后进入 `ERROR` 终态；报告完整、云端源码和核心
   metadata 与上传件一致。`ERROR` 是显式测量停止/旧 SHA 守卫，不是未产出。

## T1 · 六个 warmed-repeat 全部样本

口径：每次私跑在同三口公开样例井上强制走 hidden-well path，逐循环重复 6 遍；
`m` 为 pass 2..6 各循环中位平台之和再除以 3。表中循环秒数均为“三口合计的平台中位数”，
不取跨运行平均来掩盖离散。

| 配置 | repeat | selector | Gold | likPF | 平台合计/3井 | `m` 秒/井 |
|---|---|---:|---:|---:|---:|---:|
| control | r1 | 168.408792 | 129.415508 | 40.004274 | 337.828573 | **112.609524** |
| control | r2 | 166.212584 | 144.501981 | 39.797424 | 350.511989 | **116.837330** |
| A1 | r1 | 117.164211 | 95.848229 | 30.016709 | 243.029149 | **81.009716** |
| A1 | r2 | 190.359912 | 152.213481 | 60.806203 | 403.379596 | **134.459865** |
| A1-noGold | r1 | 190.744211 | — | 55.042571 | 245.786781 | **81.928927** |
| A1-noGold | r2 | 194.858730 | — | 54.561915 | 249.420645 | **83.140215** |

配对验收：

| repeat | `m_A1/m_control` | `m_noGold/m_control` | no-Gold 门槛 |
|---|---:|---:|---|
| r1 | 0.719386 | **0.727549** | PASS |
| r2 | 1.150830 | **0.711589** | PASS |

因此 `acceptance_complete=true`、`acceptance_pass=true`。no-Gold 相对 control 的单井平台
降幅为 **27.25% / 28.84%**；无需进入“若失败则继续砍下一项”的分支。A1 自身两次样本
跨档明显（81.01 vs 134.46 秒/井），再次说明不应靠一个绝对运行时样本作结论；no-Gold
两次则为 81.93 / 83.14 秒/井。

原始报告均位于：
`docs/control_runs/2026-07-28/v41_runtime_cut_round3/warmed-repeat/<variant>-<repeat>/kaggle_output_v1/round3_warmed_repeat_report.json`。
汇总脚本为 `scripts/summarize_round3_warmed_repeat.py`。

## 私测授权、源码和 metadata 保真

本 session 只新增上传这两个 private payload：

| 配置 | private slug | 上传 notebook SHA-256 |
|---|---|---|
| control-r2 | `jinzhouli/rogii-r3-wr-control-r2-20260728` | `b2b6e937eb0df6cdccb673793dafc670de57ed5348d2f117c474f2ed887ef079` |
| A1-noGold-r2 | `jinzhouli/rogii-r3-wr-a1-nogold-r2-20260728` | `00b4cd638a6c7f7a99cabfcc79a04bbccc3cac1bf211810aa4a6c576745086bd` |

六个运行均已 pull 最终云端源码/metadata。逐配置核对
`is_private / docker_image / enable_gpu / dataset_sources / kernel_sources / competition_sources`
全部与上传件一致，云端代码 cell SHA 也与本地构建一致：

| 家族 | r1/r2 云端与本地代码 SHA | 核心 metadata |
|---|---|---|
| control | `ac07e125349b316dbfdc9761e2e557c54ba1f1c18983d502c9e8be896bf713aa` | 两次一致；BYOD/T4、8 datasets、0 kernel source |
| A1 | `fb03891332b2df0a9a11e5ec52f9d879bf4256deb762006e8463c4f67b21e0ac` | 两次一致；default image/CPU、7 datasets、Amged source |
| A1-noGold | `64c12149338b5251794bc2d3b5e16e664810a0e2c9d5a2a535027501a5f7251a` | 两次一致；default image/CPU、7 datasets、Amged source |

每份测量报告都明确记录 `competition_submit_authorized=false` 和
`prediction_output_relevant=false`。control 测量件额外关闭三条只有同井可见样例才成立的
train-copy/contact/override 路径【我们的测量改动】，使三口样例实际进入 hidden-well 路径；
这些产物不用于竞赛。

## Gold 的双面定性

- **产出率收益已实证：** 两次 no-Gold/control 比值均约 0.72，达到交接规定的硬门槛。
- **预测风险仍存在：** 773 井轻量代理的 balanced 命中为
  `446/773=57.70%`（Wilson 95% `54.18%–61.13%`），且不是完整 PF/surface replay；
  删除 Gold 可能改善也可能伤害 hidden 预测，符号和幅度没有被本轮 runtime 私测识别。
- **最终登记：** “可接受的产出率交换”，不是“中性件”，也不是“预测更优”。

**置信度：** runtime 门槛通过为高；Gold 预测效应的方向为低。**可证伪：** 新的同配置
paired repeats 中任一次稳定出现 `m_noGold/m_control>1.0` 会推翻运行时验收；完整同版本
hidden-scale paired prediction audit 才能更新 Gold 的质量方向。

## 附录 A · 换底座回溯重审

原 T2 里真正以“`<0.15` 且同源”排除的候选是精确 V59；HMM 与 hybrid neural 件原本
分别因 12h/0 output、依赖缺失/license 未确认，或删除的 kernel source + fallback 路径
被拦截，不属于这两个错误理由，重审后也没有恢复。为避免漏掉相邻的同源底座，本轮还把
GeoAnchor V9 和 Frontier-II V8 纳入同一四项表。

| 精确候选 | 可见井硬编码 | 页面运行时/hidden 出分率 | 依赖 | license | 结论 |
|---|---|---|---|---|---|
| V59 `338134500`，页面 6.397 | **FAIL**：Q0522 固定井、行数、统计和 SHA | 830.5s successful，T4×2；但已被第一项拦截 | 7 datasets 可访问 | Apache-2.0 | **BLOCK** |
| GeoAnchor V9 `338415852`，页面 6.498 | **FAIL**：内嵌同一 Q0522 事务 | 801.5s successful，T4×2；但已被第一项拦截 | 6 datasets + 2 kernel sources 可访问 | Apache-2.0 | **BLOCK** |
| Frontier-II V8 `338353575`，页面 7.505 | PASS：运行时 branch report 动态取井/行/方向 | **PENDING**：500.8s 只覆盖 3 口公开样例，不能外推 hidden | 6 datasets + Amged source 可访问 | Apache-2.0 | **NOT READY** |

V59 的拒绝理由现已严格改为第一条硬门槛，**没有再把分差或同源性当拒绝理由**。
Frontier-II V8 的其余三项通过，但不能把 3 井时长冒充 hidden-scale runtime；即便暂按
附录的低置信度规划假设 `页面分+0.062`、`N=43`，其 `μ≈7.567 / E[min]≈7.37` 也被
control 的 `6.545 / 6.34` 规划支配，因此不值得为它追加 private runtime 测量。

完整源码与访问证据见
`docs/control_audit/2026-07-29/ROUND3_BASE_REPLACEMENT_REAUDIT.md`。

**置信度：** V59/V9 Q0522 BLOCK 高；Frontier 三项通过、runtime 未闭环的程序性判断高；
`+0.062` 规划惩罚低到中。**可证伪：** 精确 hidden-ready 源码若证明固定签名已被可靠删除
或 hidden-shape guard 跳过，可推翻 V59/V9 的 BLOCK；同版本 hidden 成功记录可闭环
Frontier runtime。

## T2 · 当日公开情报

北京时间 07-29 当日快照（UTC 07-28 16:08）：5846 队；金/银/铜线
`5.697/6.418/6.455`；本账号 `6.501`、第 972。dateRun 扫到第 11 页，第 12 页
`Not found`；讨论区未见新的组织方规则/leak/artifact legality 结论。额度弹窗原文为
`You have 0 submissions remaining today. This resets in 8 hours.`，读取后 Cancel。
完整当日证据见 `docs/INTEL_LOG.md`。

## 本轮明确没做

- 没有调用 `kaggle competitions submit`，没有竞赛提交或额度探测提交。
- 没有打开、扫描或使用 C-lockbox。
- 没有上传或运行 V59、GeoAnchor V9、Frontier-II V8；对它们只做只读审计。
- 没有把公开页面分冒充本账号复现分，也没有把跨独立运行的预测 diff 用作单变量归因。
- 没有因历史版本 `pull` 单端点 403 去删改 metadata；`status/output` 成功后按 SOP 记录为
  单端点故障。
