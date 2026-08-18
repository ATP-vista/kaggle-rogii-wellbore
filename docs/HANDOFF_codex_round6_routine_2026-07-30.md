# HANDOFF → Codex ｜ Round 6 · 今日份常规轮（2026-07-30 UTC）

> 本轮**只做常规日常任务**。不做实验、不做建模、不做部署决定。
> 战略问题与一个未解决的矛盾会在下一轮 review 单独处理，**本轮不要碰**（见 §5）。

---

## 0. 硬约束（违反即本轮作废）

1. **零竞赛提交。** 今日 5 次额度**一次都不许动**，用户明确说了先不提交。
2. **零额度探测。** 剩余次数只能由 `kaggle competitions submissions` 的时间戳数出来，
   不许用「交一发试试」的方式探。
3. **零 C-lockbox 访问。** 它仍是 SEALED。
4. **不删改 metadata 四字段**（`docker_image` / `enable_gpu` / `dataset_sources` /
   `kernel_sources`）来绕过任何 403。
5. **不安装依赖、不改本机 `.venv`。**
6. 🚨 **访问受阻立即停下报告，不许绕过。** 单个 Kaggle 端点异常先按 `AGENTS.md` §8.7
   在 `status` / `output` / `pull` **各只读复核一次**；三者全败才判受阻。
   登录态失效、Chrome remote debugging 没开、讨论区读不到 → 停下、报告、等用户。
   （`[已知]` `kaggle kernels status` 偶发返回 `Expecting value: line 1 column 1 (char 0)`，
   这是瞬时 JSON 故障，重试即恢复，按暂时性记录即可。）
7. 所有数字按 `AGENTS.md` §8.9 标注 `[自测]` / `[公开]` / `[转述]` / `[存疑]`。
   **没标注的数字视为不可信。**

---

## 1. 当前状态（基线，供你对比检测变化）

`[公开]` 榜单快照 `2026-07-29T13:52:09Z`：

| 项 | 值 |
|---|---|
| 队伍数 | 5,892 |
| 金（第 21） | `5.686` |
| 银（第 294） | `6.408` |
| **铜（第 589）** | **`6.448`** |
| 我们 `6.446` | 第 **568**（距铜线 21 名） |
| 最好公开分 | `4.679` |

`[自测]` 两条臂的最新状态：

| 臂 | n | μ | sd | 最好 | 状态 |
|---|---:|---:|---:|---:|---|
| ARM-A control | 8 | `6.5266` | `0.04888` | `6.446` | 唯一在用 |
| ARM-B A1-noGold | 3 | `7.4943` | `0.0443` | `7.446` | **已废弃，不再抽** |

ARM-A 八抽为 `6.566/6.524/6.446/6.565/6.577/6.503/6.472/6.560`。

`[自测]` 铜线漂移（本地 17 份快照回归）：`-0.0080` ~ `-0.0103` /day，
外推到 `2026-08-05 23:59 UTC` 为 `6.369`（全样本）/ `6.385`（近 8）/ `6.389`（近 5）。

`[自测]` 额度：`2026-07-30 00:53Z` 时今日已用 **0/5**；截止前共剩 **35 抽**。

---

## 2. 本轮任务（全部只读，按顺序做）

### R1 · 当日情报核实（`AGENTS.md` §8.2 强制）

跑 `docs/INTEL_LOG.md` §一 的三条命令（榜单下载 + 我们的提交列表 + 统计脚本），
然后**在 `docs/INTEL_LOG.md` §二 最上面追加一条**，必须含：

- UTC 时间、队伍数、金/银/铜线及对应名次；
- 我们当前 public best 与名次，以及**距铜线还剩几名**；
- 与上面 §1 基线相比的变化量（线动了多少、名次掉了多少）；
- 今日剩余提交次数（由时间戳数出，**不探测**）；
- 访问状态（哪个端点正常/异常）。

⚠️ 榜单 zip 需要先解压再喂给统计脚本，否则脚本会拿到上一份快照的 csv。

### R2 · 公开前沿全量扫描（按 `dateRun`，不按票数）

按 `INTEL_LOG.md` 的「固定公开前沿扫描 SOP」执行，**翻到返回空页为止**。

`[待解决的不一致]` 07-29 07:06Z 你上轮报「page-size 100 第 1–11 页有记录、
第 12 页 `Not found`」；我在 13:52Z 用 page-size 50 扫到**第 13 页仍非空**。
本轮请明确记录：**用的 page-size、最后一个非空页码、停止判据**，
并说明这个差异是列表增长还是分页口径不同造成的。

每个疑似前沿候选：标题分数不算证据，必须开登录态页面记真实 `Public Score / Best Score`
与精确版本号（`scriptVersionId`）。

### R3 · 讨论区扫描（🔴 我昨天没做，标了 `[未核实]`）

看有没有：organizer 新规则/澄清、时间线变更、leak 结论、
overlap / artifact 合法性结论、隐藏集井数的官方说法。
**「隐藏集到底多少口井」如果有官方数字，优先级最高**——`AGENTS.md` §9 的
`N∈[239,401]` 一直没被识别，有官方数就以官方为准。

### R4 · 异构引擎猎取（`AGENTS.md` §8.4 四门硬门槛）

只有 `transformer / seq2seq / DTW / CRF / HMM / optimal transport / diffusion / GNN`
一类**非 `PF+GBM` 同源**的引擎才值得报告，分数高低不是先决条件。
四门：（1）无 `Q0522` 一类只对可见样例成立的井 ID / 固定行数 / 固定 SHA 统计签名；
（2）运行时/出分率证据；（3）全部 dataset/kernel source 当前可访问；（4）license 明确。
四项全过才报 μ 与 best-of-N 期望；任一失败必须写明**精确失败项**。

`[已知失败，不用重查]` `my0705/...6-520`（门槛 1 FAIL：Q0522 + 固定井/行数）；
`Akiiro` V10（门槛 2 FAIL：无声明并实测的 hidden 锚点）；
`tiktoktrendz/rogii-dip-aware-hmm-gbm`（07-26 后无新版本，依赖不全）。
只在它们**出了新版本**时才重新审。

### R5 · 依赖可访问性

复核我们在用的对象 `jinzhouli/rogii-arnav-control-byod-pin-20260728a@v1` 的
8 个 `dataset_sources` 当前是否全部可访问（files 端点只读即可）：
`phongnguyn23021656/koolbox-offline`、`nina2025/rogii-03`、
`pilkwang/rogii-model-package`、`thbdh5765/rogii-v10-fresh-artifacts`、
`yuki16/rogii-model-package`、`fleongg/rogii-claude-models-pub`、
`needless090/rogii-tabicl-mirror`、`ravaghi/wellbore-geology-prediction-artifacts`。

任何一个失访都要立即报告——它会直接让我们的抽签臂失效。

---

## 3. 交付物

1. `docs/INTEL_LOG.md` 顶部一条新条目（R1–R5 全部结论 + 标注 + 停止点）。
2. `docs/progress.md` 追加一段（本轮做了什么、结论、零提交声明）。
3. 一份简短报告，明确写出：
   - 铜线和我们名次相对 §1 基线的变化；
   - 有没有任何新候选四门全过（没有就写「无」）；
   - 讨论区有没有影响策略的变更（尤其官方隐藏井数）；
   - 8 个依赖的可访问性；
   - **本轮没做的事**（照抄 §0 硬约束逐条声明）。

---

## 4. 环境注意

- `[自测]` `data/intel/` 里已有 17 份历史榜单快照，铜线回归脚本依赖它们，**不要清理**。
- `[自测]` 昨夜我建了两个 private 诊断对象 `jinzhouli/rogii-goldprobe-{a,b}-20260729`，
  终态是 `ERROR`：原因在**测量边界之后**的 model-package 阶段（外部
  `pilkwang/rogii-model-package/feature_builders/build_features.py` 自行解析竞赛根，
  对不上我们的影子 `sample_submission`）。三档 gold 产物与 truth 均已在此之前写完，
  测量有效。**不要去"修"这两个对象，也不要重跑它们。**

---

## 5. 🔴 本轮明确不要做

- 不要提交、不要探额度、不要开 C-lockbox。
- **不要动 gold / visible-prefix 那条线。** 它昨夜已探完并结案：
  `aggressive` 比 `balanced` 差 `+2.71/+2.87`（两个独立 80 井样本，CI 远离 0），
  gold 自带闸门统计对「修正是否有帮助」无预测力，唯一有相关的
  `delta_rmse_vs_base`（ρ=−0.426）转成阈值后只值 `0.046` 且非单调。
  结论见 `docs/control_runs/2026-07-29/goldprobe/GOLDPROBE_REPORT.md`。
- **不要试图解释那个未解决的矛盾**（台子上 `balanced ≈ base`，隐藏集上 `gold off = +0.97`）。
  它会连同战略问题一起进下一轮 review，本轮碰它只会污染证据。
- 不要重开已走死的路：换公开底座（V59 / GeoAnchor V9 / Frontier-II V8 / TCN / HMM）、
  seed 集成（`11.67h > 9h`，永久否决）、用 1–2 抽去"证明"小效应。
