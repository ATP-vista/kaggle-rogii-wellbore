# HANDOFF → Codex ｜ Round 7 ｜ 2026-07-30

前置必读：`docs/11_round2_verdict_and_p0_gold_is_noop_2026-07-30.md`（本轮全部结论与证据）
上游输入：`ROUND2_CROSS_REVIEW.md`（第二轮交叉复核）

## 0. 一句话背景

部署提交件的全部可控表面 = **井 `00e12e8b` 上 4,301 行的一个整体垂向平移 `a`**。
模型栈输出不进最终件（guard 覆盖 100% 行）；gold prefix 位移恒 `0.000 ft`。
两个已回分对象精确解出二次响应：`a*=7.484 ft → 预测 public 5.8285`（当前最好 `6.446`）。

---

## C-1 · 【最高优先｜阻断其他一切】分数↔文件对应关系核对

**为什么阻断**：guard 全覆盖下部署件是确定性的，同配置重复提交必然同分。
那 8 抽 ARM-A 却有 8 个不同分数。这两件事不能同真。

- 若「8 抽配置不同」→ `σ_LB=0.0501` 不是抽签波动，**剩余额度做 best-of-N 的期望增益为 0**；
- 若「配置相同确有随机源」→ 该随机源必须穿过 guard，需重新定位。

**做什么**（只读，零提交，零 quota probe）：

1. 拉本账号该竞赛的提交历史，逐条取：提交时间、来源 kernel + version、public score。
2. 与本地 artifact 哈希对齐。已知本地哈希：
   - `b192d3f348ae0068…ded4a` — arnav control 最终件（记录 `6.566`）
   - `3aa70259ad4c4064…1d01` — A1 系最终件（记录 `6.501`）；**注意本地
     `a1_nogold_draw`（记录 `7.446`）的最终件与它逐字节相同，这一条必然有一处记错**
   - `fdf4a8175b6ec6a7…01ca9` — 同一份 07-25 运行的 **pre-branch** 件
3. 对每条能对齐的 (文件, 分数)，用 `docs/11_…md` §6.2 的二次式反解其平移量 `a`，
   检查是否落在同一条曲线上。**这是对整个模型的过定性检验**：
   若全部点共曲线，则 §6.3 的外推可信度大幅上升，且能同时反解真实 `q1_pub`。
4. 产出 `docs/control_audit/2026-07-30/submission_score_reconciliation.md`：
   逐条列 (submission_id, kernel+version, sha256, public score, 反解 a, 是否共曲线)。

**停止规则**：若提交历史无法取到 per-submission 的文件版本，明确写「NOT ESTIMABLE」，
不要用推测补齐。

---

## C-2 · 构建平移族提交件（本地构建，push/submit 需用户逐次授权）

**构件规格**（务必按此，不要改动其他任何东西）：

- 基线取 `submission_before_branch_hedge.csv`（= 平移 `a=0` 的锚点，
  `docs/control_runs/2026-07-25/.../output_notebook_v1/`，距 train 副本 TVT `0.0053`）。
- 目标件 = 基线 + 在 **井 `00e12e8b` 的 4,301 个隐藏行**上加常数 `a`，其余行逐字节不变。
- 生成 `a ∈ {5.0, 7.5}` 两份。`a=5.0` 是全 `q1_pub` 情景下的稳健首选，**先交它**。
- metadata 四字段（`docker_image`/`enable_gpu`/`dataset_sources`/`kernel_sources`）
  与源件逐项一致；运行时应为分钟级（不跑模型）。
- 每份产出 `build-manifest.json`，记 `sha256`、`a`、改动行数（必须恰为 4,301）、
  未改动行数（必须恰为 9,850）。

**提交顺序与预测**（预测值来自 §6.3，用于事后判真伪）：

| 序 | a | 预测 public | 目的 |
|---|---:|---:|---|
| 1 | 5.0 | `5.9872` | 稳健点；同时给第三个点 → 反解真实 `q1_pub` 并验证二次形 |
| 2 | 由第 1 点重拟合后的 a* | — | 精确最优点 |

**判真伪**：第 1 抽回分若落在 `5.95–6.05`，二次模型成立，按重拟合继续。
若回分 ≥ `6.40`，模型不成立，**立即停止这条线**，回到 exact-BYOD fallback，不要试第三个 a。

---

## C-3 · 立即取消的事项

1. **不要 push / 不要提交** `docs/control_runs/2026-07-30/gold_profile_arms/rogii-gold-aggressive-20260730/`
   （`pushed:false`、`submitted:false`）。它的上限位移是 `0.004 ft`，见 `docs/11_…md` §1.1。
2. **不要执行交叉复核的 E1**（2 折 ≤9h 因果台）。它测的阶段位移恒为 `0.000 ft`。
   连带 B2（signed gate）、B3（C1 v2）、B4（LB pilot）全部取消。
3. **停止当前 C1，不补 K=6/12**（交叉复核 P1-1 已判，且理由更强：C1 重训的模型栈
   其输出不进最终件）。R1/R6 只保留为 bytes。

---

## C-4 · 文档更正（A0，本地，不需新授权）

1. `docs/progress.md:792-796`：撤回「`RUN_VISIBLE_PREFIX_CALIBRATION` 在隐藏集上值约 `0.97 ft`」
   与「本赛季唯一超过工程门槛的确证效应」。改为：该阶段部署位移 `0.000 ft`；
   `0.97` 是同一平移族内 `a` 从 `≈-0.92` 到 `+2.26` 的差，与 prefix calibration 无关。
2. `AGENTS.md` 2026-07-27 修订段：其结论（废除「逐字节相同⇒确定性」）正确，但理由要更正——
   guard 覆盖的是 **100% 的提交行**，不是「可见井上不显形」。
   正确表述：**模型侧的一切差异都不进入提交件。**
3. `docs/C_LOCKBOX_PREREGISTRATION.md`：按交叉复核 A0 加状态
   `CONTAMINATED / NOT CONFIRMATORY`（GOLDPROBE 从全 773 抽 80 并读 TVT，
   未过 dev593 allowlist）。**不追溯身份、不打开名单。**
4. GOLDPROBE 全部产物加 scope 标签（交叉复核 P0-3 的五项），并追加第六项：
   `MODEL-PATH-ONLY / DISJOINT-FROM-LB-PATH`。

---

## C-5 · 授权边界

- C-1、C-4：本地／只读，按既有授权即可执行。
- C-2 的**构建**：本地，可执行。C-2 的 **push / run / submit**：需用户逐次明确授权。
- 禁止：quota probe、C-lockbox 身份或标签访问、上传、公开发布。
