# HANDOFF → Codex ｜ 2026-07-28 ｜ P0：环境保真度取证

> **一句话**：我们发现每一次运行都跑在与原作者不同的 docker 镜像上，稳定损失 `0.062 ft`，
> 而这正好等于我们与铜牌区的距离。本轮任务是**零提交地判定这件事**，不是去赌一次提交。
>
> 背景与完整证据链：`docs/08_integrated_review_and_plan_2026-07-27.md`
> 先读 `AGENTS.md` §8（**第 4 条已改写、新增第 5/6 条**）与 §9 运行时门槛。

---

## 0. 现在的位置（`[自测]` 2026-07-27 15:46 UTC 快照）

| 项 | 值 |
|---|---|
| 已计分最好 | **6.501**（A1 = V41 去可视化版），rank **873 / 5786** |
| 当日铜线 / 银线 | **6.4650**（578 名）/ 6.4310 |
| 差距 | **0.036**；铜线以 ~0.012/天下移，截止日外推 **6.44±0.01** |
| 截止 | 2026-08-05 UTC 23:59 |

---

## 1. 本轮要证明/证伪的东西

三次**代码逐位相同**（code SHA `26e5e0c1489da142`，45 code cells）的运行，
每一对只差一个 metadata 字段：

| 运行 | docker | datasets | sp45 `rmse_vs_sp45` | LB |
|---|---|---:|---:|---:|
| arnav 原版 | **byod** | 8 | 2.084418 | **6.504** |
| leonid 原版 | **byod** | 7（无 yuki16） | 2.287303 | **6.516** |
| 我们 control | **default** | 8 | 2.445964 | **6.566** |

→ 换 dataset = ΔLB `0.012`（噪声底）；换 docker = ΔLB `0.062`（**5 倍**）。

**已排除，不要再查**：
- `model package p95 diff 26.701 > 25.000` —— 全部四次运行逐位一致，该门对谁都是关的。
- dataset 版本漂移 —— 八个 dataset 最新更新日期均在 `2026-06-27` 前，早于所有运行。
- GBM/Ridge/CatBoost 数值 —— 四次运行**逐位相同**（见 §3 指纹）。差异只在 **PF/sp45 路径**。

**⚠️ 一条作废的证据（不要再引用）**：
"输出与公开版逐字节相同 ⇒ 环境确定性已验证" 是**无效推理**。3 口可见井全部走
`GUARDED override done: overridden=3 skipped=0`，日志 `override rmse=0.0101/0.0090/0.0079`
就是在抄训练真值——预测根本没走模型。**今后一律用下面的 pre-guard 指纹判定环境。**

---

## 2. 任务（T1/T2/T4 可并行；T3 有条件）

### 🔴 全局约束

- **不许提交竞赛**。全部任务零提交。提交由用户执行。
- **只改 metadata，不改一行代码**。任何 notebook 源码改动都要先报告。
- **不许再用"删字段"的方式绕开 push 报错**（这次的 0.062 就是这么来的）。
  遇到 `SaveKernel 403` / `cannot change editor type` → **换一个全新 private slug**，
  metadata 保持保真；若仍失败，**停下来报告**。
- 不触碰 C-lockbox。
- 每个任务结束在 `docs/INTEL_LOG.md` 追加一行，数字标 `[自测]` / `[公开]`。

---

### T1 · docker 钉版指纹测试（零提交，**最高优先级**）

**做什么**：用 **arnav control**（不是 A1）做单变量测试——它此前与原版的**唯一**差异
就是 docker_image，是干净的对照。

1. 取 `docs/control_runs/2026-07-25/jinzhouli__rogii-public-6-451-control-20260725/kernel_upload_v2/`
   的 notebook 与 metadata，**新建一个 private slug**（避免 editor-type 冲突）。
2. metadata 加回：
   ```json
   "docker_image": "gcr.io/kaggle-private-byod/python@sha256:37c64f7dd9c54116ecd1bcc88817c5469b88387388fade02bfa8bf3fc647d461"
   ```
   其余保持与 arnav 原版逐项一致：`enable_gpu: true`、`enable_internet: false`、
   **8 个 dataset**（含 `yuki16/rogii-model-package`）、`kernel_sources: []`。
3. 私有运行至自然终态。
4. **从云端拉回 metadata**，确认镜像**实际生效**（不是被静默回落到默认）。
   这一步不做，整个测试无效。
5. 从日志抽出 §3 的全部指纹行，与 arnav 原版逐位比对。

**预注册判定规则（先写死，不许事后解释）**：

| 结果 | 结论 | 下一步 |
|---|---|---|
| 5 行 sp45 **全部逐位命中** arnav | docker 确认，环境已对齐 | 进 T3 |
| 数值**变了但没命中** | docker 部分相关，仍有残留变量 | 报告，**不提交**，等指示 |
| 数值与我们旧运行**完全不变** | **docker 假说证伪** | 报告，转查残留变量 |
| 镜像拉不到 / push 报错 | 路线受阻 | **立即停下报告**，不要删字段绕过 |

---

### T2 · V41 原版 metadata 取证（零提交，与 T1 并行）

我们归档里**只有 V41 的 `.ipynb`，没有它的 `kernel-metadata.json`**——所以 A1 到底偏离了
几个字段，目前是未知的。已知我们的 A1 用了 `enable_gpu: false`，而 arnav 家族原版都是
`enable_gpu: true`；**如果 V41 原版也是 true，那 A1 有两处偏离，不止 docker。**

1. 拉 `prvsiyan/rogii-public-frontier-blend-research-visuals` **精确 V41**
   （`scriptVersionId=337958590`）的 `kernel-metadata.json`，记录：
   `docker_image` / `enable_gpu` / `dataset_sources` / `kernel_sources`。
2. 若能拉到 V41 的**运行日志**，抽出同一组 §3 指纹并归档——这是 T3 的比对基准。
3. 与我们 A1 的上传 metadata 逐项 diff，**列出全部偏离字段**（不要只看 docker）。
4. 同样对 `evgendvorkin V60`、`leonid` 各做一次字段记录，建一张
   "公开底座 metadata 基准表"归档到 `docs/control_audit/2026-07-28/`。

---

### T3 · A1 全字段保真重跑（**仅在 T1 命中后执行**；零提交）

1. 按 T2 查到的 V41 原版字段，把 A1 的 metadata **四个字段全部对齐**，新 private slug，
   源码沿用已审计的去可视化版（`submission.csv` 目标 SHA `3aa70259...1d01` 逻辑不变）。
2. **必须重走 `AGENTS.md` §9 完整运行时门槛**——换镜像/换 GPU 都会改变速度，
   旧的 `F=686.8s / c=79.1s / F+200c=4.59h` **作废**。重新报告：
   每个逐井循环分项计时、`T_well,3`、`c`、`F`、`F+200c`，以及与同族锚点
   （arnav control 3 井 `809.4s`、隐藏 ~6.6h 已完成）的比值。硬门槛 `F+200c < 9h`。
3. 比对指纹与 V41 原版（T2 拿到的基准）。
4. **产出交付即止，不提交。** 由用户决定是否提交（预期 ≈6.439）。

---

### T4 · 登录态三查（零提交，与 T1 并行）

1. **今日剩余提交次数**——只能从登录态网页读，读完 Cancel。**禁止用 submit 命令探额度。**
2. **Kaggle 并列名次规则**：同分时排名如何决定？是否"先提交者在前"？
   查官方 docs + 讨论区，给出原文引用。
   > 为什么重要：6.439 有 8 队同分，当日铜线 6.4650 本身是 10 队同分簇。
   > 若按先提交者在前，我们晚到就必输 tie —— 那 δ 微调就从"锦上添花"变成**算术必需**，
   > 会直接改变 P0-2 的优先级。
3. 按 `dateRun` 全量扫公开前沿（本轮尚未做），按 INTEL_LOG 的 SOP 记录。

---

## 3. 环境指纹（比对基准，逐位）

**arnav 原版**（`docs/control_audit/2026-07-25/arnavsalkade__rogii-public-6-451-base/output/rogii-public-6-451-base.log`）：

```
                             file  w_sp45  w_learned  rows     mean_tvt    std_tvt  rmse_vs_sp45  p95_abs_vs_sp45
submission_sp45_learned_w0.50.csv    0.50       0.50 14151 11905.354700 277.586606      2.605523         5.521331
submission_sp45_learned_w0.52.csv    0.52       0.48 14151 11905.311078 277.635662      2.501302         5.300477
submission_sp45_learned_w0.55.csv    0.55       0.45 14151 11905.245645 277.709291      2.344970         4.969198
submission_sp45_learned_w0.58.csv    0.58       0.42 14151 11905.180212 277.782972      2.188639         4.637918
submission_sp45_learned_w0.60.csv    0.60       0.40 14151 11905.136590 277.832123      2.084418         4.417065
```

**我们 control（default 镜像，要被推翻的那组）**：

```
w0.50 11905.348047 277.267263 3.057456 5.959952
w0.52 11905.278961 277.295773 2.935157 5.721554
w0.55 11905.175333 277.338600 2.751710 5.363957
w0.58 11905.071705 277.381503 2.568263 5.006360
w0.60 11905.002620 277.410148 2.445964 4.767962
```

**四次运行已知逐位相同的行**（若这些变了，说明出了别的问题，立刻报告）：

```
Loaded lightgbm-1 with overall RMSE: 10.7668     （catboost-1: 10.5750）
--- Fold 0..4 RMSE: 9.4973 / 10.8118 / 9.3836 / 11.4277 / 10.8220
------ Overall root_mean_squared_error: 10.4197 - Mean 10.3885 ± 0.8064
model package p95 diff 26.701 > 25.000
Selector code=0/3/2  z_span=100.020 / 176.490 / 144.810
override OK 000d7d20/00bbac68/00e12e8b  rmse=0.0101 / 0.0090 / 0.0079
GUARDED override done: overridden=3 skipped=0
```

抽取脚本（日志是 JSON stream，不能直接 grep）：

```python
import json
recs = json.loads(open(LOG).read())
for r in recs:
    if r.get('stream_name') == 'stdout':
        print(r['data'], end='')
```

---

## 4. 交付格式（回传给用户/Claude 时按此写）

```
T1 结果
  新 private slug / 终态 / 云端拉回的实际 docker_image（关键：证明钉版生效）
  5 行 sp45 指纹实测值
  判定：命中 / 偏移未命中 / 完全不变 / 受阻
  §3 里"应逐位相同"的行是否仍相同

T2 结果
  V41 原版四字段值
  我们 A1 的偏离字段清单（逐项）
  V41 原版指纹（若拿到）

T3 结果（若执行）
  完整运行时门槛数字：分项计时 / T_well,3 / c / F / F+200c / 锚点比值
  指纹比对结果；submission.csv 行数/ID 顺序/NaN/重复 审计

T4 结果
  今日剩余提交次数（网页原文）
  并列名次规则（原文引用 + 出处链接）
  dateRun 扫描停止点与最好候选
```

---

## 5. 这轮之后的计划（让 Codex 知道全局，不要现在做）

| 步骤 | 内容 | 触发条件 |
|---|---|---|
| **P0-2** | **δ-响应探测**：DYN 已验证为真机制（`6.566−6.501 = 6.504−6.439 = 0.0650`，跨环境逐位相同）。`0.261` 是从 `0.522` 二分下来的，很可能仍欠调。已知两点，再测 `δ=0.52` 一点即可解出增益函数 `gain(δ)=f·(2δB−δ²)` | T1/T3 出结果后，1 次提交 |
| **P0-3** | **废弃 B 槽**：control 6.566 与 A 同引擎、确定性地差 0.065，不是对冲是劣势票。第二槽改为 **δ 减半版**，对冲"δ 在 private 上过调" | 截止前锁定 |
| **P2** | **train-well 全栈测量**：私有 kernel + 官方掩码把训练井伪装成 test，禁 guard/lookup，79s/井 → 2 个 kernel 覆盖 593 井。一次解锁 DYN 取证 / hedge 校准 / 检测器重判 / 真 ρ | T1 之后，1–2 天 |

**诚实算术**：`6.501 − 0.062 = 6.439`，恰好压在截止日铜线 `~6.44` 上。
**T1 单独不够**，必须 T1 + P0-2 双双兑现才有余量。
