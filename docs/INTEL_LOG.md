# 情报日志 · 每日核实（强制）

> 规则见 `AGENTS.md` §8。**每个新 session 开工第一件事：跑下面的命令，追加一行到本文件。**
> 没有当日条目 → 不许基于榜单 / 公开方案 / 讨论区做任何战略判断。
> 距截止 **2026-08-05 UTC 23:59**。最后 3 天每次开工都核。

---

## 一、每日核实命令（复制即可跑）

```bash
cd ~/Desktop/kaggle-rogii-wellbore && SNAP=$(date -u +%Y%m%dT%H%M)Z && mkdir -p data/intel/$SNAP && .venv/bin/kaggle competitions leaderboard rogii-wellbore-geology-prediction --download -p data/intel/$SNAP && .venv/bin/kaggle competitions submissions rogii-wellbore-geology-prediction | head -20 | tee data/intel/$SNAP/our_subs.txt
```

```bash
cd ~/Desktop/kaggle-rogii-wellbore && for p in 1 2 3; do .venv/bin/kaggle kernels list --competition rogii-wellbore-geology-prediction --sort-by dateRun --page-size 50 --page $p; done | grep -iEn "6\.[0-4]|5\.[0-9]|lb.?6|frontier|guard|new.?strategy"
```

> ⚠️ **按 `dateRun` 排，不要按 `voteCount` 排。** 票数只反映谁先发，不反映分数。

### 固定公开前沿扫描 SOP（2026-07-26 起）

从现在到 `2026-08-05 23:59 UTC`，每次开工都必须执行，不能因已有当日快照而省略：

1. 按 `dateRun` 从新到旧分页扫描**全部**公开 kernel；上面的前三页命令只可作为快速入口，正式扫描必须继续翻页直到返回空页。
2. 标题分数不算证据。每个疑似前沿候选必须打开登录态页面，只记录真实 `Public Score / Best Score` 与精确版本。
3. 扫描目标首先是找**不同的引擎**，不只是更低的分。优先留意 `transformer / seq2seq / DTW / CRF / HMM / optimal transport / diffusion / GNN` 与任何非 `PF+GBM` 路线。
4. 扫描面必须同时覆盖：按 `dateRun` 的竞赛 kernel 全量列表、讨论区正文/回复引用的 notebook、以及已出现异构线索作者（例如 `tiktoktrendz`）的其他版本或同族作品；不能只扫竞赛列表。
5. 每个候选都与 arnav 家族做抽取代码 SHA、逐-cell 相同数与代码行覆盖比对，并审计真实页面分、license、`Copied from private`、依赖完整可访问性、合规性、可见井硬编码常数及逐井绘图/重报告尾巴。最高价值是“arnav 行覆盖 <80% + 有真实页面分 + 依赖完整可访问 + 无硬编码可见井常数 + 无重报告尾巴”的异构 blend 引擎；分数高低不是先决条件，`6.6` 的低相关引擎可比 `6.42` 的同源引擎更有组合价值。
6. 每发现一个满足异构定义的候选就立即报告用户，不论分数高低；同源候选标记“无 blend 价值”，但保留直接替换 A 槽的资格。
7. 发现真实页面分严格低于当日铜线，同样立即停下扫描并报告用户，先做 license/input/合规/离线只读审计；不自动运行或提交。
8. 每次在本文件追加 UTC 时间、榜单/奖牌线/本账号名次、扫描页数或停止点、最好候选、页面证据、同源性、讨论区变化、访问状态及**今日剩余提交次数**。

当前最终槽位（2026-08-02 15:47Z 已显式选定）：A=`55151528 / 6.437 / a=-0.55`；
B=`55056680 / 6.446 / exact-BYOD control`。后续 `a=-0.55` 纯开采若得到 `<6.437`
的新最好分，只报告需人工替换 A；Codex 不打开或修改最终选择页面。B 继续冻结作对冲。

### 底座提交前运行时外推 SOP（2026-07-27 起，强制）

1. 私有 3 井运行必须给**所有逐井循环**分别计时；逐井绘图、报告和诊断循环与预测循环
   同等计入。逐项记录循环名、井数、总秒数。
2. `T_well,3 = sum(各逐井循环秒数)`；`c = T_well,3 / 3`；
   `F = T_total,3 - T_well,3`。计时不得重叠；若 `F < 0`，本次数据无效。
3. `[自测]` `N=292` 只是 A1 单次 `F/c` 对 6.6h 锚点的反解点估计；同代码四次的
   `c=79.11–133.61s/井` 证明预热会在 `F/c` 桶间漂移，`N` 未识别。目前按
   `N∈[239,401]` 报告 `T_239/T_292/T_401`，禁止继续用旧 `T_200`，也禁止把单次
   `T_292` 当唯一验收。官方隐藏井数若出现，以官方为准。
4. 主验收为同一消融台上目标逐井循环合计耗时至少降低 50%，并做两次独立私跑；同时
   报告 `T_total,3`、各循环秒数和区间外推。仍须锚定一次同族、已知隐藏重跑自然完成的
   运行；缺少锚点、计时不完整或相对降幅不足，一律停止并报告，不许据此提交。
5. 3 井端到端时长只能作稳定性旁证，不能直接判隐藏运行时；若需识别真实边际成本，优先
   在同一私跑重复处理同一组井，用第 2..N 遍斜率剥离 JIT/冷读/缓存预热。
6. 当前底座约占 `7.16h / 9h`（约 80%）。任何需要再跑一遍模型的“底座 + 增量”
   一律判定装不下，不得实现或用缩小 seed 数抢救；只允许向量化事后算术。异构引擎若
   拟作为串行增量，必须先按当前 `N∈[239,401]` 区间证明最坏端外推 `<1.5h`。

统计脚本（榜单形状 + 我们的名次 + 奖牌线）：

```bash
cd ~/Desktop/kaggle-rogii-wellbore && .venv/bin/python -c "
import pandas as pd, numpy as np, glob, sys
f=sorted(glob.glob('data/intel/*/rogii*publicleaderboard*.csv'))[-1]
s=pd.read_csv(f)['Score'].astype(float); n=len(s); print('file',f); print('teams',n)
for lbl,r in [('gold(10+0.2%)',10+int(0.002*n)),('silver(5%)',int(0.05*n)),('bronze(10%)',int(0.10*n))]:
    print(f'  {lbl:16s} rank {r:5d} -> {s.iloc[r-1]:.3f}')
ours=float(sys.argv[1]) if len(sys.argv)>1 else 8.001
print(f'  ours {ours} -> rank {int((s<ours).sum())+1}')
print('  pile [6.3,6.7]:', int(((s>=6.3)&(s<=6.7)).sum()), 'teams')
"
```

**核实清单（逐项打勾，缺一项就报告用户）：**

- [ ] 榜单快照拉到了（队伍数 / 铜银金线 / 我们的名次）
- [ ] 公开 kernel 按 dateRun 扫了一遍，记下**当前最好公开分数**及其 ref
- [ ] 讨论区扫一眼有没有规则变更 / 官方澄清 / 新的 leak 或 legality 结论
- [ ] 今日剩余提交次数
- [ ] **有任何访问受阻 → 立即告诉用户，不要绕过、不要用旧数字顶替**（单个 Kaggle kernel/API 端点异常先按 `AGENTS.md` §8 在 `status` / `output` / `pull` 各只读复核一次；登录态失效、Chrome remote debugging 没开、配额用尽仍立即报告）

---

## 二、日志（新条目加在最上面）

### 2026-08-05 03:32 UTC ｜ Codex Round 14 D-0 ｜ `[公开]` CLI + 登录态 Chrome

#### 最后五抽先 launch；当日榜单

- `[自测]` 按 Round 14 明确授权，五次 exact-BYOD control V1 已于
  `03:30:36–03:31:03Z` 全部 launch。submission IDs 为
  `55257055/55257058/55257063/55257065/55257069`，实际 submit 正文严格递减
  `4/3/2/1/0 submissions remaining today`；五条均带 `-f submission.csv`。
  唯一一次 score-filtered 登记读取确认当时全部 `PENDING`，此后停止读取分数/状态。
- `[自测]` 交接目标窗口是 `00:05–00:30Z`，本 session 首次时间检查已是 `03:28:57Z`；
  实际相对窗口上沿晚 `3:00:36`，但仍早于 `15:00Z` 硬兜底。按历史 6–7h 口径，
  预计约 `09:31–10:31Z` 出分（只作工程估计）。
- `[公开]` leaderboard archive：
  `data/intel/20260805T0335Z/rogii-wellbore-geology-prediction.zip`，SHA-256
  `43c4a36638cce7d87f8a5195e0b41c59992d73cb0b565023f0885d3d873147de`；内含
  `2026-08-05T03:32:32Z` CSV。当前 **6,143** 队；金/银/铜为 rank 22/307/614 的
  **`5.518 / 6.353 / 6.401`**。
- `[公开]` 本账号仍为 `6.437`、官方 **Rank 936**，距铜线 `+0.036`；同分 13 队。
  今日剩余提交 **0**，来源是五次实际 submit 回包，不是 quota probe。

#### dateRun 全量扫描、页面前沿与讨论区

- `[公开]` 按 `dateRun`、每页 100 条扫描第 1–11 页共 **1,100 refs**；第 12 页原文
  `Not found`。原始列表存 `data/intel/20260805T0335Z/kernels_page_*.txt`。
- `[公开]` 当日页面最好公开候选仍为
  `evgendvorkin/rogii-physics-lb-7-872-v48` 的 **Best Score `6.361 V59`**；当前页面
  Version 105、Apache-2.0、当前运行 14m。精确 V59 的既有 Gate 1 失败证据不变：
  `target_well=00e12e8b`、`changed_rows=4301`、`rows=14151`，manifest 固定三口可见井，
  故继续 BLOCK，不因页面分低于铜线而恢复。
- `[公开]` 08-04 晚间新增页面逐个核实：Hellbore Best `394.379 V4`；Geographic
  Restoration Best `14.814 V76`；Anubhav challenge Best `1332.268 V9`；AeroRidge
  Best `6.511 V22`。前三者页面分直接失格；AeroRidge 输入页明确显示
  `[Private Dataset]`，精确失败换底座门槛 3，且目录仍含 `Codex Q0522 Consensus
  Gate / GS1.30 + Q0522` 同源链。没有发现新的可用异构引擎或低于铜线的合规候选。
- `[公开]` Recent Comments 与 `Inference time inconsistency`、final-two、scoring-time
  三个当前主题已读。没有组织方新规则、官方 leak 或 legality 结论；CPU 1.0x/1.6x/1.8x
  波动及“200 hidden wells”均为参赛者发言，后者只是复述比赛说明。

**访问与权限状态**：CLI leaderboard/kernels 正常；Chrome 前置检查
`node v24.13.1 / Chrome 9222 / proxy ready`。所有 Codex 新建后台 tab 已关闭；用户已有
Submissions tab 与最终选槽页面未操作。零 quota probe、零 C-lockbox、零公开发布，
五条 `public_score/private_score` 保持 `null`。

### 2026-08-04 15:46 UTC ｜ Claude Round 13 回分复核附带快照 ｜ `[公开]` Kaggle CLI leaderboard

| 项 | 值 |
|---|---|
| 队伍数 | 6,121 |
| 🥈 银（rank 306） | 6.356 |
| 🥉 **铜（rank 612）** | **6.407** |
| **我们** | **6.437，官方 Rank 891** |
| 名次轨迹 | 727 → 773 → 830 → **891** ｜ 分数四天未动 |
| 铜线轨迹 | 6.438→6.430→6.424→6.421→6.417→6.412→**6.407**，近 25h `-0.0048/天` |
| 外推 08-05 23:59Z | **6.4006** ｜ 进铜需 ≤6.407，当前差 `+0.0300` |
| 铜线 ±0.01 内 | 188 队 → 每 0.001 分约 9.4 队 |
| 今日剩余提交 | 0（08-04 已用满，01:45–02:12Z） |

**结论**：两槽均不替换（control 最好 `6.447`，差槽 B `6.446` 仅 `0.001`；shift 最好
`6.463`），**选槽页面未打开**。方差证据减弱：`F` 由 `3.22 (p=0.0675)` 降到
`2.20 (p=0.163)`，μ 差也由 `+0.015` 缩到 `+0.0064`。最后 5 抽仍定为 **5×control**
（尾部 + 槽 B 更易改善，双重理由，见 Round 14 交接 §2）。

**访问状态**：`leaderboard --download` + 一次 `submissions --csv`；未打开选槽页面、
未做额度探测。快照存 `data/intel/20260804T1550Z/`。


### 2026-08-04 14:45 UTC ｜ Codex Round 13 回分附带快照 ｜ `[公开]` Kaggle CLI

**性质：不是重复完整 routine**（当日 01:25Z routine 已完成），是用户通知出分后的
单次 score readout、榜单快照与分配收束。

| 项 | 值 |
|---|---|
| 五条 public score | control `6.447/6.518`；shift `6.570/6.463/6.510` |
| 槽位判定 | shift 最好 `6.463 > 6.437`，control 最好 `6.447 > 6.446`，两槽均不换 |
| 队伍数 | 6,119 |
| 金 / 银 / 铜 | `5.518 / 6.356 / 6.407`（rank 22/305/611） |
| 本账号 | `6.437`，官方 Rank 887 |
| 当前差铜线 | `0.030` |

- `[公开]` 五条 submission 均为 `COMPLETE`，private score 均空；score 证据存
  `docs/control_runs/2026-08-04/official_score_evidence_20260804.txt`。
- `[自测]` 加样后实际为 control `n=11, mean=6.503636, sd=0.048804`，shift
  `n=16, mean=6.497250, sd=0.032919`；`F=2.197959 (df 10,15)`、双侧
  `p=0.163359`、方差比 95% CI `[0.718241,7.740492]`。方差差异方向仍在，但证据
  较 Round 12 的 `p=0.0675` 减弱，不能视为确证。
- `[自测]` 在经验分臂 sd 和 pooled sd 两种情景下，5×control 改善槽 B 的概率
  `46.868% / 32.278%`，均高于 5×shift 改善槽 A 的 `15.711% / 28.990%`。
  沿用既定 `q∈[0.20,0.65]` 枚举，当前铜线和旧外推线两种目标均由 5×control
  排名第一。因此仅形成规划：**08-05 若另获授权则 5×control**；本次没有提交授权。
- `[自测]` 访问边界：用户通知后只读一次 scores、下载一次 leaderboard archive；
  未轮询、未 quota probe、未打开或修改最终槽位页面、未触碰 C-lockbox、未 push/run/
  submit。archive 存 `data/intel/20260804T1445Z/`，SHA-256
  `1f90f7a1e82b0162af42bfbffecdb3ebec669d7bdf85a51b9ad813614af48e51`。

**置信度与证伪**：五条 score 与“不换槽” `>0.999`，若官方映射不同则推翻；
5×control 规划排序约 `0.85`，若 μ/σ 独立正态模型不适用、目标规则改变或新一手证据
改变两臂分布，则推翻。具体尾部概率置信度低。

### 2026-08-04 01:25 UTC ｜ Codex Round 13 D-2 ｜ `[公开]` CLI + 登录态 Chrome

#### 榜单、时间戳计数与两条 Round 13 tripwire

- `[公开]` leaderboard archive：
  `data/intel/20260804T0125Z/rogii-wellbore-geology-prediction.zip`
  （SHA-256 `945c274904e127bb5f8425a21e12600f7b488822d7a3d876ccbd9f01d028215e`；
  内含 `2026-08-04T01:25:34Z` CSV）。当前 **6,102** 队；金/银/铜为
  第 22/305/610 名，分数 **`5.562 / 6.361 / 6.410`**。
- `[公开]` 本账号最好分仍为 `6.437`，官方 **Rank 858**；距铜线 `0.027`。
  铜线 `±0.01` 内 178 队，`[6.40,6.50)` 共 889 队。
- `[自测]` `submissions --csv` 没有 `2026-08-04 UTC` 时间戳，故仅按历史时间戳
  推得今日已用 **0/5、剩余 5/5**；没有打开提交弹窗或调用额度探测接口。
- **tripwire 1 未触发**：当日铜线 `6.410 < 6.437`，尚未进入铜牌区。
- `[自测]` 以 `2026-08-03T14:41:57Z, 6.412` 到本快照的短窗斜率
  `-0.0044747/天` 外推截止为 **`6.401320`**，相对交接基准 `6.3998` 偏
  `+0.001520`；**tripwire 2 未触发**（远小于 `±0.05`）。该短窗外推只作
  tripwire 检查，不当作已知截止线。

#### 公开 kernel 全量扫描与新页面低分候选关单

- `[公开]` 按 `dateRun`、每页 100 条扫描第 1–11 页共 **1,100** 条；第 12 页
  返回原文 `Not found`。原始列表存 `data/intel/20260804T0125Z/kernels_page_*.txt`。
- `[公开]` 新出现的
  `evgendvorkin/rogii-physics-lb-7-872-v48` 页面真实 **Best Score `6.361 V59`**，
  Apache-2.0；V59 历史行显示运行 `13m50s`。另核到
  `rokaiyasomapti/fork-of-rogii-pf-contact-gold-calibra-0b19e9` 当前页面
  **Public/Best `6.402 V5`**；均不是标题分冒充页面分。
- `[公开]` **`6.361 V59` Gate 1 精确失败，候选 BLOCK**：精确 V59 cloud output
  的 `q0522_final_summary.json` 明确写出 `target_well=00e12e8b`、
  `target_rows=changed_rows=4301`、`rows=14151`，且
  `gs130q0522_visualization_manifest.json` 固定列出三口可见样例井
  `000d7d20/00bbac68/00e12e8b`；运行日志又显示 Q0522 仅改变该 4,301 行。
  这是只对可见样例成立的井 ID/固定行数干预，不能外推隐藏输入，故未运行、fork
  或提交。证据存 `data/intel/20260804T0125Z/candidate_evgendvorkin_v59/`。
- 精确 `/59 pull` 单次返回原文 `403 ... GetKernel`；同一精确版本 `status` 成功为
  `COMPLETE`、`output` 成功，因此按端点级故障记录，不判整体访问受阻。

#### 讨论区与访问边界

- `[公开]` Recent Comments 及当日新增的最终两槽、leaderboard、teammate ban、
  scoring time、9 小时 private rerun、Notebook Threw Exception 主题均已读。
  未见组织方新规则、官方 leak 或 artifact legality 新结论；9 小时与异常主题仍只有
  参赛者回复，不能升级为官方事实。固定 `len(sample_sub)==14151` 被参赛者指出会在
  hidden rerun 报错，与本项目既有隐藏兼容门槛方向一致。
- `[自测]` Chrome 前置检查原文为 `node: ok (v24.13.1)`、
  `browser: ok (Chrome, port 9222)`、`proxy: ready`；CLI leaderboard/submissions/
  kernels 正常。仅创建并关闭 Codex 自己的后台 tab，未操作已有 Submissions tab，
  未打开或修改最终选槽页面。

**当日判断**：两条 Round 13 tripwire 均未触发，可继续交接授权的
`3 × a=-0.55 + 2 × exact-BYOD control`。候选 `6.361 V59` 的 BLOCK 置信度
`>0.999`；只有精确 V59 证明 Q0522/固定三井/14,151 行完全位于评分完成后的只读展示、
且最终 `submission.csv` 的评分路径对任意隐藏井与任意行数无该干预，才推翻。榜单与
tripwire 置信度 `>0.999`；若同一时间戳官方 CSV 给出不同队数/分数则推翻。

#### Round 13 执行后额度闭环（02:12Z）

- `[自测]` 交接授权的 2×不可变 exact-BYOD control + 3×`a=-0.55` 均已受理，
  submission id 依次为 `55225992/55225995/55226343/55226345/55226544`；submit
  正文的今日剩余次数严格为 `4/3/2/1/0`，故 08-04 UTC 已用 `5/5`。
- `[公开]` 批后唯一一次官方登记读取在 CLI 投影层只保留
  `ref/fileName/date/description/status`，五条均存在且当时为 `PENDING`；没有返回或
  记录 public/private score。此后不监控判分，不读取分数，不触碰最终槽位页面。
- `[自测]` 三个新 shift authoring V1 为 `340028694/340028706/340030332`；两个
  control 按同版本 rerun 条款共享不可变 `338352660`，以两个不同 competition
  submission ID 证明独立 hidden rerun。当前剩余 **0/5**，不是 quota probe 结果，
  而是第五次有效 submit 的成功正文。


### 2026-08-03 14:41 UTC ｜ Claude Round 12 回分附带快照 ｜ `[公开]` Kaggle CLI leaderboard

**性质：不是完整 D-3 routine**（Codex 当日 routine 另记），是回分与写 Round 13 交接所需的单次只读快照。

| 项 | 值 |
|---|---|
| 队伍数 | 6,084 |
| 🥈 银（rank 304） | 6.365 |
| 🥉 **铜（rank 608）** | **6.412** |
| **我们** | **6.437，官方 Rank 830** |
| 名次轨迹 | 727 (08-01) → 773 (08-02) → **830 (08-03)** ｜ 分数未动，被别人超过 |
| 铜线轨迹 | 6.438 → 6.430 → 6.424 → 6.421 → 6.417 → **6.412**，近 24h `-0.0051/天` |
| 外推 08-05 23:59Z | **6.3998** |
| 铜线 ±0.01 内 | 172 队 → 每 0.001 分约 8.6 队 |
| 今日剩余提交 | 0（08-03 已用满 5/5，03:18Z） |

**结论**：本轮最好 `6.470 > 槽 A 6.437`，**不触发槽位替换，选槽页面未打开**。
🔴 位移臂加到 `n=13` 后暴露方差异常：`sd 0.0280` vs control `0.0503`，`F=3.22`、
双侧 `p=0.0675`。因距目标 2–3σ，σ 的影响压倒 μ 的 `0.0150` 优势 ⇒ 08-04 配比
由「5 抽全位移」改为 **3 位移 + 2 control**（详见 Round 13 交接 §2）。

**访问状态**：`leaderboard --download` + 一次 `submissions --csv`；未打开选槽页面、
未访问讨论区/notebook、未做额度探测。快照存 `data/intel/20260803T1445Z/`。


### 2026-08-03 02:22 UTC ｜ Codex Round 12 D-3 ｜ `[公开]` CLI + 登录态 Chrome

#### 榜单、时间戳计数与两条 Round 12 tripwire

- `[公开]` leaderboard archive：
  `data/intel/20260803T0222Z/rogii-wellbore-geology-prediction.zip`
  （SHA-256 `a8410a177c0d3856493f657934b8b33d8edf60e076be7451ac52d772182e9d25`；
  内含 `2026-08-03T02:22:47Z` CSV）。当前 **6,076** 队；金/银/铜为
  第 22/303/607 名，分数 **`5.606 / 6.367 / 6.415`**。
- `[公开]` 本账号最好分仍为 `6.437`，按榜单 CSV 计算 Rank **808**；距铜线
  `0.022`。铜线 `±0.01` 内 170 队，`[6.40,6.50)` 共 866 队。
- `[自测]` `submissions --csv` 没有 `2026-08-03 UTC` 时间戳，故按时间戳计数
  今日已用 **0/5**；没有打开提交弹窗或以提交探测额度。
- **tripwire 1 未触发**：当日铜线 `6.415 < 6.437`，尚未进入铜牌区。
- `[自测]` 以 `2026-08-02T15:13Z, 6.417` 到本快照的短窗斜率
  `-0.004300/天` 外推截止为 **`6.402530`**，相对交接基准 `6.4051` 偏
  `-0.002570`；**tripwire 2 未触发**（远小于 `±0.05`）。短窗外推和上一轮
  趋势端 `6.383` 都只作情景量，不当作已知截止线。

#### 公开 kernel 全量扫描与 `6.390` 候选关单

- `[公开]` 按 `dateRun`、每页 100 条扫描第 1–11 页共 **1,100** 条；第 12 页
  返回原文 `Not found`。原始列表存 `data/intel/20260803T0222Z/kernels_page_*.txt`。
- `[公开]` 新候选
  `daniilkrasnovvv/rogii-solution-on-6-390-in-lb` 的精确 V2
  (`scriptVersionId=339647580`) 页面显示 **Public Score = Best Score = `6.390`**、
  runtime `12m 49s · GPU P100`、Apache-2.0、4 个 inputs（competition、
  `koolbox offline`、`rogii-claude-models-pub`、`Wellbore Geology Prediction | Artifacts`）。
- `[公开]` **Gate 1 精确失败，候选 BLOCK**：V2 页面执行证据固定
  `target_well=00e12e8b`、`target_rows=4301`、总行数 `14151`，并只改变该可见井
  4,301 行；可视化/审计又固定列出 `000d7d20/00bbac68/00e12e8b` 三口可见井。
  这是可见样例专属干预，不能外推到隐藏输入，故不进入底座、blend 或提交候选。
  版本化 `pull /2` 单次返回 `403 GetKernel`；同 ref 的 `status` 成功为
  `COMPLETE`、`output` 成功（但下载的是当前 V5 输出），因此按端点级故障记录，
  不判整体访问受阻。没有运行、fork 或提交该候选。

#### 讨论区、默认选槽原文与访问边界

- `[公开]` Recent Comments 页未见组织方规则变更、leak 或 legality 新结论。
  最新主题仅有参赛者称当前判分已长达约 8 小时；“9 小时是否覆盖 private rerun”
  主题只有非官方参赛者回复，均不升级为规则事实。此延迟提示支持继续提前 launch。
- `[转述]` 按 08-02 15:44Z 已留存的一手页面证据，默认选槽官方原文为：
  “If less than 2 are selected, Kaggle will automatically select from your best
  scoring submissions.” 本 session 未打开或修改最终选择页面；既有显式两槽保持不动。
- `[自测]` 访问正常：leaderboard/submissions/kernels CLI、登录态 notebook 与 discussion
  页面均成功。公开 V2 的版本化 pull 是唯一端点级 403，已按三端点规则关单。

#### Round 12 执行后额度闭环（03:19Z）

- `[自测]` 本轮五次授权提交均受理，submission id 为
  `55201080/55201084/55201088/55201093/55201097`；submit 正文的今日剩余次数依次
  `4/3/2/1/0`，因此 08-03 UTC 已用 `5/5`。批后唯一一次无分数字段登记读取时五条均
  为 `PENDING`；此后不监控判分，不读 public/private score，不触碰最终槽位页面。

**当日判断**：`6.390` 是真实公开分，但其样例井/行数硬编码使其不具隐藏兼容性；
因此不会打断 Round 12 已冻结的 `a=-0.55` 纯开采臂。该 BLOCK 置信度 `>0.99`；若
精确 V2 源码证明这些常数只存在于评分完成后的只读可视化、且评分路径对任意隐藏井和
任意行数无同类常数，才推翻。榜单/名次置信度 `>0.999`；若同一时刻官方 CSV 给出不同
行数或分数则推翻。

### 2026-08-02 15:13 UTC ｜ Claude Round 11 回分复核附带快照 ｜ `[公开]` Kaggle CLI leaderboard

**性质：不是完整 D-3 routine**，只是为写 Round 12 交接而取的单次只读快照。

| 项 | 值 |
|---|---|
| 队伍数 | 6,066（08-01 12:01Z 时 6,034） |
| 🥇 金（rank 22） | 5.640 |
| 🥈 银（rank 303） | 6.371 |
| 🥉 **铜（rank 606）** | **6.417** |
| **我们** | **6.437，官方 Rank 773** ← 分数未变，27h 内被约 46 队超过 |
| 铜线 ±0.01 内 | 176 队 → 每 0.001 分约 8.8 队 |
| `[6.40, 6.50)` | 861 队 |
| 今日剩余提交 | 0（08-02 已用满 5/5，02:22Z） |

**结论**：铜线漂移**明显减速** —— `6.438(07-30) → 6.430(07-31) → 6.424 → 6.421(08-01)
→ 6.417(08-02)`，近 27h 只有 `-0.0035/天`（此前 `-0.0084/天`）。线性外推
`08-05 23:59Z = 6.4051`，比上一轮的 `6.383 / 6.3748` 乐观得多。**但最后 48h 常有冲刺
加速，两个值都要继续跟。** Round 12 tripwire 1 阈值维持 `6.437`（= 本账号最好分）。

**🔴 一条官方事实（15:44Z，登录态 Submissions 页面原文）**：

> "Select up to 2 submissions that will count towards your final leaderboard score.
> If less than 2 are selected, Kaggle will automatically select from your best
> scoring submissions."

即**默认按 public 最好分自动选**。此前该项标注为待查，现已 `[公开]` 解决。
比赛页显示 `3 DAYS TO GO`。

**访问状态**：`kaggle competitions leaderboard --download`、一次 `submissions --csv`；
15:44–15:47Z 经用户单独授权，在登录态浏览器打开最终选槽页面并**实际选定两槽**
（`55151528 / 6.437` + `55056680 / 6.446`，刷新后服务端 `2/2`，截图存
`docs/control_runs/2026-08-02/final_slot_evidence/`）。未访问讨论区/notebook 页面，
未做额度探测。快照存 `data/intel/20260802T1515Z/`。


### 2026-08-02 01:36 UTC ｜ Codex Round 11 D-3 ｜ `[公开]` CLI + 登录态 Chrome

#### 榜单、额度、密度与两条 tripwire

- `[公开]` leaderboard archive：
  `data/intel/20260802T0136Z/rogii-wellbore-geology-prediction.zip`
  （SHA-256 `8b05f1d9cc85a9ffb77520cb14db27ff58082721ec229aa961f5f18e4a701e93`；
  内含 01:36:49Z CSV）。当前 **6,051** 队；金/银/铜为第 22/302/605 名
  `5.648/6.374/6.419`。本账号最好 `6.437`，官方 **Rank 755**；同分 8 队，
  strict-`<` 口径第 754。
- `[自测]` 本账号 submission history 没有 `2026-08-02 UTC` 时间戳，按时间戳计数
  已用 `0/5`、剩余 `5/5`；没有调用额度接口或打开 submit 弹窗。
- `[公开]` 榜单密度复核：`[6.40,6.50)` 有 **867 队**（14.33%），`<6.40`
  有 **448 队**；铜线 `±0.001/0.002/0.005` 三个窗口折合每 `0.001` 分
  `8.0/9.25/8.9` 队，与 Round 11 交接的 `8–9` 队量级一致。
- `[自测]` 铜线五点为
  `6.438(07-30 13:12Z) → 6.430(07-31 04:56Z) → 6.424(08-01 01:18Z) →`
  `6.421(08-01 12:01Z) → 6.419(08-02 01:36Z)`，线性斜率
  `-0.007513/day`，截止外推 `6.387910`。排除 08-01 01:19 重复快照后的
  34 点全量/最近 8 点外推为 `6.377399/6.384050`；均只是线性情景。
- `[自测]` tripwire 1 **不触发**：`6.419 < 6.437`，账号仍在铜牌区外。
  tripwire 2 也**不触发**：五点外推相对交接参照 `6.383` 仅 `+0.004910`，
  34 点外推也仅 `-0.005601`，都远小于 `±0.05`。

#### dateRun 全扫与公开候选

- `[公开]` 按 `dateRun` 全量扫描：第 1–11 页各返回 100 refs，第 12 页原样
  `Not found`；JSON 与 stderr 原文归档于
  `data/intel/20260802T0136Z/kernels_page_*`。相对 08-01 12:01Z，共核实 9 个
  新增/更新页面。
- `[公开]` 新近页面的真实 Best Score：
  `koushikkumardinda/...` `20.879 V2`；
  `raunakdey07/rogii-physics-informed-stacked-ensemble-v2` `9.711 V4`；
  `yaroslavkholmirzayev/rogii-contact-and-u-restore` `6.488 V7`；
  `taylorclark637/...` `394.379 V4`；`paulodmayra/...` `14.814 V76`；
  `anubhavtyagi1212/...` `1332.268 V9`。它们均没有低于当日铜线。
- `[公开]` 既有低分页仍包括
  `evgendvorkin/rogii-physics-lb-7-872-v48`（当前 V90 Public `6.515`，
  Best `6.361 V59`）与 `tamerlanomralinov/hahaha-det-agi`
  （当前 V7，Best `6.420 V5`）。`[自测]` 两个精确最佳版本已有固定可见井/行数/SHA
  的 Q0522 scoring-transaction 审计，Gate 1 FAIL；前者虽低于铜线但不是新候选，
  后者现已比铜线高 `0.001`。本轮没有四门全过的新底座或异构 blend 候选。

#### 讨论区与访问边界

- `[公开]` Recent Comments 最新活动是参赛者关于最终两槽、CV 与 public LB 偏差的讨论；
  其中“约 50 口 public 井”仍是参赛者口径，没有 organizer/Kaggle Staff 背书。
  置顶 organizer 主题最近回复仍为 9 天以上；未见新的官方规则、时间线、
  leak/artifact legality、隐藏井数或 public/private assignment-unit 结论。
- `[自测]` leaderboard/submissions/kernels CLI 与登录态 Chrome 页面均成功；
  `web-access` 旧 CDP Proxy 自建页仍落在 `about:blank`，按其回退指引改用已连接的
  Chrome 扩展，只读核验完成后已清理本轮自建页。routine 阶段零竞赛提交、零额度探测、
  零 C-lockbox 身份/标签访问，未改最终两槽。

置信度：`>0.999`（榜单/奖牌线/账号官方名次/页面分/全量分页停止点）；
`0.8`（线性截止情景）；`>0.95`（现有一手来源仍不足以识别 public/private 按行或按井）。
证伪条件：同一 01:36Z 官方 archive/API 返回不同队伍、分数、名次或 08-02 submission
时间戳；精确候选源码证明 Q0522 事务不在评分路径；或 organizer/Kaggle Staff 公布新的
规则、隐藏井数或 assignment 单位。

### 2026-08-01 12:01 UTC ｜ Claude Round 10 回分附带快照 ｜ `[公开]` Kaggle CLI leaderboard

**性质：不是完整 D-3 routine**，只是回分后核对榜位的单次只读快照。当日完整 routine
由 Codex 于 `01:18Z` 完成（见下一条）。08-02 开工仍须按 §8 规则 2 重跑完整 routine。

| 项 | 值 |
|---|---|
| 队伍数 | 6,034（01:18Z 时 6,016） |
| 🥇 金（rank 22） | 5.648 |
| 🥈 银（rank 301） | 6.379 |
| 🥉 **铜（rank 603）** | **6.421**（01:18Z 6.424；07-31 6.430；07-30 6.438） |
| **我们** | **6.437，官方 Rank 727**（01:18Z 以 6.446 排 793，前进 66 名） |
| 距铜线 | `129` 名 / `+0.016` 分 |
| 今日剩余提交 | 0（08-01 已用满 5/5，02:05Z） |

**结论**：`55151528` 的 `6.437` 刷新账号最好分并推动 D-5 槽 A 更新。铜线四点漂移
`6.438 → 6.430 → 6.424 → 6.421`，约 `-0.0084/天`；线性外推到 `08-05 23:59Z` 约 `6.383`，
与 Codex 32 点外推 `6.374849` 同量级。Round 10 tripwire 1（铜线 ≥ 我们最好分）**未触发**。

**访问状态**：只跑了 `kaggle competitions leaderboard --download` 与一次
`submissions --csv`；未访问讨论区/notebook 页面，未做额度探测。
快照存 `data/intel/20260801T1200Z/`。


### 2026-08-01 01:18 UTC ｜ Codex Round 10 D-3 ｜ `[公开]` CLI + 登录态 Chrome

#### 榜单、额度与两条 tripwire

- `[公开]` leaderboard archive：
  `data/intel/20260801T0118Z/rogii-wellbore-geology-prediction.zip`
  （SHA-256 `356dd05423de2cd00139c386625978f9c1f675b9b0fde30086b8aaee4f49eaf7`；
  内含 01:18:20Z CSV）。当前 **6,016** 队；金/银/铜为第 22/300/601 名
  `5.648/6.381/6.424`。本账号最好 `6.446`，官方第 **793**；同分 9 队。
- `[自测]` 当日 submission history 在 routine 时没有 `2026-08-01 UTC` 时间戳，
  按时间戳计数已用 `0/5`、剩余 `5/5`；没有调用额度接口或打开 submit 弹窗。
- `[自测]` 铜线相对 2026-07-31 04:56:53Z 的 `6.430` 下移 `0.006`；间隔
  `0.847998 d`，折合 `-0.007074/day`。排除同一 routine 因浏览器授权延迟产生的
  01:19 重复快照后，32 个本地一手快照的线性回归斜率为 `-0.009720/day`，
  截止 2026-08-05 23:59 UTC 外推 `6.374849`；最近 8/5 个快照外推
  `6.373699/6.375902`。这些只是线性情景，不冒充临近截止的真实非线性轨迹。
- `[自测]` tripwire 1 **不触发**：铜线 `6.424 < 6.446`，账号仍在铜牌区外。
  tripwire 2 也不触发：新全量外推相对交接情景 `6.3746` 仅移动约 `+0.00025`，
  远小于 `±0.05`。

#### dateRun 全扫与公开候选

- `[公开]` 按 `dateRun` 全量扫描：第 1–11 页各返回 100 refs，第 12 页原样
  `Not found`；JSON 与 stderr 原文归档于
  `data/intel/20260801T0118Z/kernels_page_*`。相对 07-31 04:56Z，共核实 7 个
  新增/更新页面。
- `[公开]` 新近前沿 `nikitagajbhiye30/rogii-0001` 精确 V11
  (`scriptVersionId=337976814`) 为 Public/Best `6.435`、777.8s/P100、Apache-2.0。
  `[公开输出审计]` 同一精确版本 output 含 `GS1.30+Q0522`，最终固定
  14,151 行/SHA `b192d3f3…`，branch report 固定样例井 `00e12e8b`、4,301 行；
  因此可见井硬编码 Gate 1 FAIL。`status` 与 `output` 成功；精确 `pull` 未产出源码，
  但不是整体访问受阻。
- `[公开]` 既有低分页当前仍包括
  `evgendvorkin/rogii-physics-lb-7-872-v48` Best `6.361 V59` 与
  `tamerlanomralinov/hahaha-det-agi` Best `6.420 V5`；后者比当日铜线低 `0.004`。
  `[自测]` 两个精确版本均已有固定样例井/行数/SHA 的 Q0522 scoring-transaction
  审计，Gate 1 FAIL，故没有四门全过的新候选，未运行、未 push、未提交公开候选。

#### 讨论区、切分事实与访问边界

- `[公开]` Leaderboard 页面仍只明确 public 约占 test data 的 `26%`、private 为其余
  `74%`。Recent Comments 可读；最新高价值主题是 9 小时前的最终两槽讨论，参赛者
  多次把 public 口径描述为约 50 口井，但没有 organizer/Kaggle Staff 背书。
  因此比例为 `[公开]`，按行还是按井继续 **`NOT ESTIMABLE`**。
- `[公开]` 置顶 organizer 主题最近回复仍为 7 天以上；未见新的官方规则、时间线、
  leak/artifact legality、隐藏井数或 public/private assignment-unit 结论。
- `[自测]` leaderboard/submissions/kernels CLI 与登录态 Chrome 页面均成功；
  `web-access` 旧 CDP proxy 未返回 targets 后改用已连接 Chrome 扩展，仅作只读页面核验。
  本 routine 零竞赛提交、零额度探测、零 C-lockbox 身份/标签访问，未改最终两槽。

置信度：`>0.999`（榜单/本账号官方名次/页面分/全量分页停止点/26% 与 74%）；
`0.8`（线性截止情景）；`>0.95`（现有一手来源仍不足以识别按行/按井）。
证伪条件：同一 01:18Z 官方 archive/API 返回不同队伍、分数、名次或 08-01 submission
时间戳；精确候选源码证明固定 Q0522 事务不在评分路径；或 organizer/Kaggle Staff
明确公布 public/private 的 usage assignment 单位。

### 2026-07-31 04:56 UTC ｜ Codex Round 9 D-3 ｜ `[公开]` CLI + 登录态 Chrome

#### 榜单、当日额度与截止情景

- `[公开]` leaderboard archive：
  `data/intel/20260731T0456Z/rogii-wellbore-geology-prediction.zip`
  （SHA-256 `c255917e064c90195de130b9541378acce0cfc4d654db8fc68dd2f4dad4ef0a6`；
  内含 04:56:53Z CSV，SHA-256
  `b06cb708575d519ae17bcae69c85429870e7c8ce75a8029ed0bfca300b781a24`）。
- `[公开]` 当前 5,989 队；金/银/铜为第 21/299/598 名
  `5.648/6.389/6.430`。本账号最好 `6.446`，官方第 736；strict-`<` 口径第 734，
  同分 8 队；`[6.3,6.7]` 堆积 1,436 队。
- `[公开]` 本账号 submission history 没有 `2026-07-31 UTC` 时间戳；按每日 5 次与
  时间戳计数，开工时已用 `0/5`、剩余 `5/5`。这是 submission history 计数，
  **没有打开 submit 弹窗或调用额度接口探测**。
- `[自测]` 铜线相对 2026-07-30 13:12:23Z 的 `6.438` 下移 `0.008`；
  间隔 `0.655903 d`，折合 `-0.012197/day`。当前本地 21 个一手 CSV 快照的
  线性回归斜率 `-0.009980/day`，外推 2026-08-05 23:59 UTC 为 `6.372612`；
  最近 8/5 个快照外推分别为 `6.372781/6.366275`。这些只是线性情景，
  不冒充奖牌概率或临近截止的真实非线性轨迹。

#### dateRun 全扫与公开候选

- `[公开]` 按 `dateRun` 全量扫描：第 1–11 页各返回 100 refs，第 12 页完整输出
  `Not found`。CLI 即使请求 `page-size=200` 仍实际返回 100；完整 JSON/错误原文归档于
  `data/intel/20260731T0456Z/kernels_page_*.json`。
- `[公开]` 13:12Z 后新增/更新的页面逐一核实：
  `ylevan78/...test01` Best `15.579 V4`；
  `koushikkumardinda/...` Best `20.879 V2`；
  `taylorclark637/hellbore-v-6` Best `394.379 V4`；
  `paulodmayra/...geographic-restoration` Best `14.814 V76`；
  `anubhavtyagi1212/...challenge` Best `1332.268 V9`。它们均不是新前沿。
- `[公开]` 当前最低已核页面仍为
  `evgendvorkin/roggi-physics-lb-7-872-v48`：当前 `V80` Public `6.464`，
  Best `6.361 V59`，`13m44s · GPU T4×2`、Apache-2.0。`[自测]` 既有精确
  V59 源码审计已定位 Q0522 可见井/固定行数/SHA scoring transaction，故四门中的
  Gate 1 继续 FAIL；本轮没有出现四门全过的新候选，未运行、未 push、未提交公开候选。

#### 讨论区、public/private 事实与访问边界

- `[公开]` Recent Comments 可读。最新非置顶活动为 8 小时前的地质解释问题、
  13 小时前的上传耗时帖、20 小时前的 public-LB 偏差讨论；置顶 organizer 主题最近
  回复仍为 7 天以上。未见新的 organizer/Kaggle-staff 规则、时间线、leak/artifact
  legality 结论或官方隐藏井数。
- `[公开]` Leaderboard 页面明确写明 public 约占 test data 的 `26%`，最终 private
  使用另外 `74%`。Data 页只说明隐藏 test 约 200 口井；Kaggle Staff 的旧置顶帖只说明
  private test 中一口异常井被排除评分。三者均未说明 usage assignment 是按行还是按井。
  参赛者把 public 解释为约 52 口固定井，但其正文同时承认该井数未核实；因此
  **`26%/74%` 为 `[公开]`，按行/按井严格为 `NOT ESTIMABLE`**，不得据此确认
  public→private 或 best-of-N 的迁移性。
- `[自测]` Kaggle leaderboard/submissions/kernels CLI 与登录态 Chrome 页面均成功。
  `web-access` 旧 CDP Proxy 自建页仍停在 `about:blank`，按既有回退使用已连接 Chrome
  扩展；这是访问路径差异，不判 Kaggle 受阻。浏览页结束后清理本轮自建 tab。
  本 routine 零竞赛提交、零额度探测、零 C-lockbox 身份/标签访问，未改 metadata 四字段。

置信度：`>0.999`（榜单/账号名次/页面分/26% 与 74%/全量分页停止点）；
`0.8`（线性截止情景）；`>0.95`（现有一手来源不足以识别按行/按井）。
证伪条件：同一 04:56Z 官方 archive/API 返回不同队伍、分数、名次或 07-31 submission
时间戳；精确 V59 source 证明 Q0522 transaction 不进入 scoring path；或 organizer/Kaggle
Staff 明确公布 public/private 的 usage assignment 单位。

### 2026-07-30 13:12 UTC ｜ Codex P-1/P-3 launch 前快照 ｜ `[公开]` CLI + 登录态 Chrome

- `[公开]` leaderboard archive：
  `data/intel/20260730T1312Z/rogii-wellbore-geology-prediction.zip`
  （SHA-256 `a49f4e9ea80ed619bcbfaab6109c6c41e06bd8bac9d8dea74719cb9aded114d0`；
  内含 13:12:23Z CSV，SHA-256
  `2f820a620f48358c05788c385d273fd3b2f0751931b143d0b0f38dbafd9174df`）。
  当前 5,963 队；金/银/铜为第 21/298/596 名
  `5.661/6.394/6.438`；本账号 `6.446` 官方第 679、strict-`<` 第 677，
  同分 9 队，`[6.3,6.7]` 堆积 1,394 队。相对 11:33Z，铜线不变、银线
  `-0.001`、本账号下降 5 名。
- `[公开]` launch 前 submission 列表没有 2026-07-30 UTC 时间戳，故当日已用
  `0/5`、剩余 `5/5`；只按时间戳计数，没有 quota probe。
- `[公开]` dateRun `page-size=100` 已全扫：第 1–11 页各 100 refs，第 12 页原样
  `Not found`，完整输出在 `data/intel/20260730T1312Z/kernels_page_*.txt`。相对
  11:33Z，Evgen notebook 更新到 12:59:35Z，Farhan notebook 更新到 12:07:33Z；
  两者均未改变既有精确版本审计的准入结论。当前低铜停止点仍是外部 V59 页面
  `6.361`，但 Q0522 scoring transaction 使 Gate 1 继续 FAIL。
- `[公开]` Recent Comments 可读。最新非置顶活动仍是参赛者 public-LB 偏差讨论，
  最近回复约 4 小时；置顶 organizer 主题最近回复仍为 6 天以上。没有新的
  organizer/Kaggle-staff 规则、时间线、leak/artifact legality 结论或官方隐藏井数。
- 本快照发生在本轮任何 push/submit 之前。用户已要求此后只确认今日五抽已提交，
  不实时监控回分；下一次分数、submission id/kernel version 对照与 D-5 更新等
  score-dependent 工作延后到用户明日通知。

置信度：`>0.999`（官方 archive、CLI submission/dateRun 与登录态页面字段）。
证伪条件：同一 13:12Z 官方 archive/API 显示不同队伍、分数、名次或当日 submission
时间戳；或 Kaggle 官方新帖证明本轮漏读了规则/时间线变更。

### 2026-07-30 11:33 UTC ｜ Codex Round 8 D-3 ｜ `[公开]` CLI + 官方 API + 登录态 Chrome

#### 榜单、日漂移与 launch 截止

`[公开]` 新 leaderboard archive
`data/intel/20260730T1133Z/rogii-wellbore-geology-prediction.zip`
（SHA-256 `f5d8bee7790ff1221dd052c8371814e0a86187e061cf6a068032a6c506a9a2ef`；
内含 `...publicleaderboard-2026-07-30T11:33:28.csv`）：

| 项 | 当前值 | 相对 09:39Z |
|---|---:|---:|
| 队伍数 | 5,958 | `+5` |
| 金线 | 第 21 名 `5.661` | 不变 |
| 银线 | 第 297 名 `6.395` | `-0.003` |
| 铜线 | 第 595 名 `6.438` | `-0.002` |
| 我们 | `6.446`，官方第 674 | 下降 16 名 |

`[自测]` strict-`<` 口径为第 672；`6.446` 共 9 队同分；`[6.3,6.7]` 堆积
1,391 队。submission 列表仍没有 `2026-07-30` UTC 时间戳：今日已用 `0/5`、剩余
`5/5`；只按时间戳计数，未探测额度。

`[自测]` 铜线从 2026-07-29 13:52:09Z 的 `6.448` 到当前 `6.438`，0.9037 天内
漂移 `-0.010`，即 `-0.01107/day`。29 个本地一手快照的线性回归为
`-0.00975/day`、截止 `2026-08-05 23:59 UTC` 外推 `6.3746`；最近 8/5 个快照分别
外推 `6.3713/6.3702`。这些都是线性情景，不是奖牌概率，且临近截止时趋势可能非线性。
最后一次有实际价值的 launch 硬截止仍为 **2026-08-05 约 15:00 UTC**；此后只做最终
两槽选择。

#### dateRun 全扫与低铜停止点

`[公开]` `page-size=100` 全量扫描：第 1–11 页各 100 个 ref，第 12 页完整输出
`Not found`；快照为 `data/intel/20260730T1133Z/kernels_page_*.txt`。相对 09:39Z，
新/更新运行首先为：

- `evgendvorkin/roggi-physics-lb-7-872-v48`，`lastRunTime=11:13:47Z`；
- `itsyoursumit/rogiiv2`，`lastRunTime=10:59:22Z`。

按停止规则先打开第一个 ref。登录态精确页面当前显示
`evgendvorkin/...@V59`、`scriptVersionId=338134500`、Public/Best **`6.361`**、
`13m51s · GPU T4×2`、Apache-2.0；该分严格低于铜线，故停止扩展候选页面扫描。
其竞赛源 + 7 个 dataset 的 `files --page-size 1` 端点本轮全部 exit 0。

`[自测]` 本地留存的同一 notebook lineage 源码与 V59 output 仍固定
`Q0522 / 00e12e8b / 4,301 / 14,151 / b192…`，既有精确 V59 审计已证明该事务在
scoring cell；因此 Gate 1 继续 **FAIL / BLOCK**。页面分从此前记录的 `6.397`
变为当前 `6.361` 的平台侧原因未识别，不据此解除硬编码门槛，也不把页面分写成本账号
复现分。未运行、未提交该对象。

#### 讨论区与访问状态

`[公开]` Recent Comments 登录态可读；最新非置顶活动为 2 小时前的参赛者 public-LB
偏差讨论。置顶 organizer 主题最近回复仍为 6 天前；未见新的 organizer/Kaggle-staff
规则、时间线、leak/artifact legality 结论或官方隐藏井数。参赛者意见不写成官方结论。

`[自测]` leaderboard/submissions/kernels/datasets CLI、官方 GetSubmission API 与登录态
Chrome 均成功。旧 CDP proxy 新页仍停在 `about:blank`，改用已连接 Chrome 扩展后页面
可读，属于访问路径差异。本轮零竞赛提交、零额度探测、零 cloud run/fork/push、零
C-lockbox 身份/标签访问；没有修改 metadata 四字段、系统设置或依赖。

置信度：`>0.999`（榜单/提交/API/精确版本页面字段）与 `0.8`（线性截止情景）。
证伪条件：同一 UTC 快照的 Kaggle 官方 archive/API 复核出不同队伍、分数、名次或
submission 时间戳；或后续铜线轨迹显著偏离当前线性斜率。V59 Gate 1 仅在官方精确
V59 source 证明 Q0522 transaction 不进入 scoring path 时才可解除。

### 2026-07-30 09:39 UTC ｜ Codex Round 7 shift-family 复核 ｜ `[公开]` CLI + 官方 API + 登录态 Chrome

#### R1 · 榜单与额度

`[公开]` 新 leaderboard archive
`data/intel/20260730T0939Z/rogii-wellbore-geology-prediction.zip`
（SHA-256 `f28c04aca6a4329e7b4d7f39028f38de2fb81ea66d5799f350cba5f116899838`；
内含 `...publicleaderboard-2026-07-30T09:39:05.csv`）：

| 项 | 当前值 | 相对 02:38Z 快照 |
|---|---:|---:|
| 队伍数 | 5,953 | `+15` |
| 金线 | 第 21 名 `5.661` | 不变 |
| 银线 | 第 297 名 `6.398` | `-0.002` |
| 铜线 | 第 595 名 `6.440` | `-0.003` |
| 我们 | `6.446`，官方第 658 | 下降 24 名 |

`[自测]` strict-`<` 口径为第 656；`[6.3,6.7]` 堆积 1,388 队。提交列表没有
`2026-07-30` UTC 时间戳：今日已用 `0/5`、剩余 `5/5`；只按时间戳计数，
未探测额度。

#### R2/R4 · dateRun 全量扫描与页面复核

`[公开]` `page-size=100`：第 1–11 页各 100 个 ref（CLI 文件含表头/分隔线共
102 行），第 12 页原样 `Not found`；快照在 `data/intel/20260730T0939Z/`。
相对 02:38Z 的新/更新 ref 页面核验：

- `shorooghahmadi/rogii-custom-model`：当前 V7，Best `32.182 V3`，T4×2
  `18m29s`，Apache-2.0；
- `farhanabidtech786/rogii-best-score-wellbore-geology-prediction`：当前 V4，
  Best `14.311 V3`，P100 `13m42s`，Apache-2.0，arnav 同族；
- `brianbovell/akiirolabs-tvt-prediction-model`：当前 V11，Best `7.554 V10`，
  T4×2 `10m44s`，Apache-2.0；代码仍含固定可见井 branch hedge，不进入四门；
- `blacklions/rogii-wellbore-geology-prediction-final-hierarch`：当前 V6，
  Best `17.984 V2`，`15m31s`，Apache-2.0；
- `koushikkumardinda/rogii-wellbore-geology-prediction`：当前 V18，
  Public `22.966`、Best `20.879 V2`，T4×2 `6m35s`。

`[公开]` 本轮重新打开当前最低页面证据：
`my0705/rogii-stacked-ensemble-highscoring-6-391` 当前 V5 为 `6.403`，
Best 仍为 **`6.391 V3`**（`scriptVersionId=338751682`），P100 `12m46s`、
Apache-2.0。其 V3 固定可见井/Q0522 的 Gate 1 FAIL 结论不变；本轮没有四门全过的
新底座或异构候选。

#### Round 7 C-1 · submission ↔ artifact 核对

`[公开]` 官方 API 与登录态 Submissions 页证明：exact-BYOD 的 7 次计分均指向同一
kernel version `338352660`，却得到 `6.524/6.446/6.565/6.577/6.503/6.472/6.560`；
隐藏完整 pipeline 确有随机源。每次计分对象的 API `total_bytes≈31.20 MB`，不同于本地
visible artifact 的 `464,612 bytes / 14,151 rows`；Kaggle 未提供逐 submission 隐藏
CSV 或 SHA，故评分文件与本地 `b192…/3aa7…/fdf4…` 的对应关系严格为
**`NOT ESTIMABLE`**。旧 `a*=7.484` 二次曲线与 `5.9872/5.8285` 预测撤回，
C-2 `a=5/7.5` 按停止规则 `STOP / NOT BUILT`。

一手快照：
`data/intel/20260730T0939Z/submissions.json`、
`data/intel/20260730T0939Z/submission_source_version_evidence.json`；
完整复核：
`docs/control_audit/2026-07-30/submission_score_reconciliation.md`。

#### R3 · 讨论区

`[公开]` 登录态 Recent Comments 可读；最新 25 分钟内为参赛者讨论 public LB
偏差，没有新的 organizer/Kaggle-staff 规则、时间线、leak/legality 结论或官方隐藏井数。
参赛者意见未写成官方结论。

#### 访问与权限边界

`[自测]` leaderboard/submissions/kernels CLI、官方 API 与登录态 Chrome 均成功。
旧 CDP proxy 创建的 `about:blank` 临时页已关闭，审计页也已关闭。本轮零竞赛提交、
零额度探测、零 cloud run/fork/push、零 C-lockbox manifest/身份/标签读取；
没有修改 metadata 四字段、系统设置或依赖。

### 2026-07-30 02:38 UTC ｜ Codex 第三方 review 复核轮 ｜ `[公开]` CLI + 登录态 Chrome

#### R1 · 榜单与额度

`[公开]` 新 leaderboard 文件
`data/intel/20260730T0237Z/rogii-wellbore-geology-prediction-publicleaderboard-2026-07-30T02:38:10.csv`：

| 项 | 当前值 | 相对 01:00Z 快照 |
|---|---:|---:|
| 队伍数 | 5,938 | `+4` |
| 金线 | 第 21 名 `5.661` | 不变 |
| 银线 | 第 296 名 `6.400` | `-0.002` |
| 铜线 | 第 593 名 `6.443` | 不变 |
| 我们 | `6.446`，官方第 634 | 下降 9 名 |

`[自测]` strict-`<` 口径为第 632；`6.446` 共 10 队同分，战略报告继续以官方行
第 634 为准。提交列表仍没有 `2026-07-30` UTC 时间戳：今日已用 `0/5`、剩余 `5/5`；
只按时间戳计数，未探测额度。

#### R2/R4 · dateRun 全量扫描

`[公开]` `page-size=100` 继续全扫：第 1–11 页各 100 条，第 12/13 页为空。
相对 01:23Z 唯一更新 ref 为
`koushikkumardinda/rogii-wellbore-geology-prediction`
（`lastRunTime=2026-07-30 01:51:52.597000`，通用标题）；status 为 `COMPLETE`，
没有新的低分或异构证据，故不进入四门候选审计。

#### R3 · 讨论区

`[公开]` 登录态 Recent 区可读；最新普通参赛者主题约 13 小时前。
未发现新的 organizer/Kaggle-staff 规则、时间线、leak/legality 结论或官方隐藏井数，
战略状态不变。

#### 访问与权限边界

`[自测]` leaderboard/submissions/kernels CLI 与登录态 Chrome discussion 均成功。
旧 CDP proxy 新 tab 停在 `about:blank`，改用已连接的 Chrome extension 后页面可读；
这是访问路径差异，不判 Kaggle 受阻。本轮零竞赛提交、零额度探测、零 cloud
run/fork/push、零 C-lockbox manifest/身份读取；没有修改 metadata 四字段、系统设置或依赖。

### 2026-07-30 01:23 UTC ｜ Codex Round 6 常规轮 ｜ `[公开]` CLI + 登录态 Chrome

#### R1 · 当日榜单与额度

`[公开]` 官方 leaderboard 文件时间 `2026-07-30 01:00:07 UTC`：

| 项 | 当前值 | 相对 2026-07-29 13:52Z 基线 |
|---|---:|---:|
| 队伍数 | 5,934 | `+42` |
| 金线 | 第 21 名 `5.661` | `-0.025` |
| 银线 | 第 296 名 `6.402` | `-0.006` |
| 铜线 | 第 593 名 `6.443` | `-0.005` |
| 我们 | `6.446`，官方第 625 | 名次下降 57 |
| 榜首 | `4.679` | 不变 |

`[自测]` 账号的严格小于分数口径为第 623；CSV 官方行显示第 625，差异来自
`6.446` 的 10 队同分，本文以官方名次为准。铜牌余量从基线的**区内 21 名**变成
**区外 32 名**，位置余量恶化 53 名。

`[自测]` 提交列表没有任何 `2026-07-30` UTC 时间戳：今日已用 `0/5`、剩余 `5/5`；
只按时间戳计数，未做额度探测。

#### R2/R4 · dateRun 全量扫描与异构四门审计

`[公开]` 使用 `page-size=100`：第 1–11 页各 100 条，第 12 页原样 `Not found`；
停止判据为首个 `Not found`，共 1,100 个非空 ref。上轮“page-size 50 第 13 页仍非空”
与本轮并不矛盾：50 条/页的第 13 页是第 601–650 条，对应 100 条/页的第 7 页。
`[自测]` 因而该差异由**分页口径**解释，不是列表增长的证据；相对基线确有 7 个新运行
ref，但 page-size-100 的停止页仍是第 12 页。

`[公开]` 两个新页面 Best Score 严格低于当日铜线，但均在第一硬门失败：

- `my0705/rogii-stacked-ensemble-highscoring-6-391`：V5 当前 `6.524`；Best
  **`6.391 V3`**，`scriptVersionId=338751682`，P100 903.6s、Apache-2.0。
  `[公开输出审计]` V3 固定 `00e12e8b`、4,301/14,151 行、Q0522 及记录 SHA/统计签名，
  **Gate 1 FAIL**。
- `tamerlanomralinov/hahaha-det-agi`：V6 当前 `6.499`；Best **`6.420 V5`**，
  `scriptVersionId=338638978`，P100 904.9s、Apache-2.0。
  `[公开输出审计]` V5 日志对三口可见井执行 `TRAIN_TVT_DIRECT` 全行覆盖，并固定对
  `00e12e8b` 的 4,301 行施加 Q0522，**Gate 1 FAIL**。

当前 dateRun 扫描中页面核验到的最低 Best Score/ref 即
`my0705/rogii-stacked-ensemble-highscoring-6-391` 的 `6.391 V3`；该分数因上述
Gate 1 失败只作公开页面情报，不进入底座、blend 或抽签候选。

两者精确版本 `pull` 单端点均为 403；按规则各做一次 `status/output` 复核，`status`
均为 `COMPLETE`、`output` 均成功，故记为 GetKernel/pull 单端点故障，不判整体访问受阻。

`[公开]` 其余新页面 Best 分为 Farhan `14.311 V3`、Taylor `394.379 V4`、Paul
`14.814 V76`、Anubhav `1332.268 V9`、Roman `14.569 V5`，均非前沿。Anubhav 已到
V89，但三井运行 11,049.7s 且没有 hidden-scale 完成锚点，已知 TCN 线的 Gate 2 仍 FAIL。
`tiktoktrendz` 的 HMM ref 仍停在 `2026-07-26T02:51:11.310000`，没有新版本/ref。
**本轮无任何四门全过的新候选，不报告 μ 或 best-of-N 期望。**

#### R3 · 讨论区

`[公开]` Recent Comments 与相关正文可读；未发现新的 organizer/Kaggle-staff 规则、
时间线、leak、overlap/artifact 合法性或官方隐藏井数结论。讨论 729837 的 train-copy
override 只有参赛者回复，没有 organizer/Kaggle staff 回答，不把参赛者意见写成官方结论。
Kaggle staff 在旧讨论 707695 只确认 private test 的 1 口异常井被排除计分但仍保留在
测试数据中，未给 hidden 总井数。故 `N in [239,401]` 仍未识别，不收窄。

#### R5 · ARM-A 依赖可访问性与访问状态

`[公开]` 8 个 dataset 的 `files` 端点全部返回至少一个文件且 exit 0：
`phongnguyn23021656/koolbox-offline`、`nina2025/rogii-03`、
`pilkwang/rogii-model-package`、`thbdh5765/rogii-v10-fresh-artifacts`、
`yuki16/rogii-model-package`、`fleongg/rogii-claude-models-pub`、
`needless090/rogii-tabicl-mirror`、`ravaghi/wellbore-geology-prediction-artifacts`。
ARM-A 依赖当前无失访。

访问状态：沙箱内 Kaggle CLI 仅因 DNS 隔离失败，按规则在沙箱外只读重试后
leaderboard/submissions/kernels list/datasets files/status/output 均成功；登录态 Chrome
页面与讨论区可读。完整快照：`data/intel/20260730T0059Z/`。

本轮严格零竞赛提交、零额度探测、零 C-lockbox；未删改 metadata 四字段，未安装依赖、
未改 `.venv`，未运行/fork/push 任何候选，也未绕过 403。

### 2026-07-29 13:52 UTC ｜ Claude ｜ 🔴 今日 5 抽全部出分：ARM-B 崩，Gold 前缀标定被证实值 ~0.97

`[自测]` 今日 5 个对象全部 `COMPLETE`，这是本项目第一个**远超噪声**的实测效应。

| 臂 | 提交 | publicScore |
|---|---|---|
| ARM-A control draw 5 | `55070895` | `6.472` |
| ARM-A control draw 6 | `55070897` | `6.560` |
| ARM-B A1-noGold draw 1 | `55073374` | **`7.446`** |
| ARM-B A1-noGold draw 2 | `55073377` | **`7.504`** |
| ARM-B A1-noGold draw 3 | `55073379` | **`7.533`** |

`[自测]` ARM-A 累计 8 抽 `6.566/6.524/6.446/6.565/6.577/6.503/6.472/6.560`：
`mu_A=6.5266`、`sd_A=0.04888`（与既有 `sigma_LB=0.0501` 一致）。
ARM-B 3 抽：`mu_B=7.4943`、`sd_B=0.0443`。
**`mu_B - mu_A = +0.9677`，`se=0.0309`，`t=31.4`，合 `19.8 sigma_A`。**
对 A1 自身单抽 `6.501` 的差为 `+0.993`。

`[自测]` 归因干净：`rogii-a1-nogold-draw.log` 第 179 行
`Visible-prefix calibration disabled; keeping current submission.csv`，
其余 `guarded_overlap_override: True`、DYN 0.261、docker/GPU/dataset 四字段与 A1 一致，
唯一变量就是 `RUN_VISIBLE_PREFIX_CALIBRATION`。
→ **结论：`ROGII_GOLD_PREFIX_CAL`（visible-prefix 标定）在隐藏集上价值约 `0.97 ft` RMSE。**
这是本赛季唯一一个 `>0.065–0.08` 工程门槛的确证效应，其余全部历史"效应" `<1 sigma`。
**ARM-B 立即废弃，不再抽。**

`[公开]` 榜单 `13:52:09 UTC` 快照：5,892 队；金第 21 `5.686`、银第 294 `6.408`、
铜第 589 `6.448`；本账号 `6.446` → 第 **568**，距铜线仅 **21 名**。
铜线漂移（本地 17 份快照回归）：07-25 `6.495` → 07-29 `6.448`，近 4 日稳定
约 **`-0.008/day`**；线性外推到 `2026-08-05 23:59 UTC` 约 **`6.389`**。
名次余量塌陷速度：07-29 03:24 余 53 名 → 13:52 余 21 名，约 **-73 名/日**，
`6.446` 预计 **今晚至明晨掉出铜牌区**。

`[自测]` 额度：今日（07-29 UTC）5 个对象时间戳全部落在本 UTC 日内 → **已用 5/5，剩余 0**，
未做任何额度探测。下次重置 `2026-07-30 00:00 UTC`（GMT+8 08:00）。
截止前剩余 **7 个 UTC 日 × 5 = 35 抽**。

`[自测]` 用 `mu_A/sd_A` 算 best-of-N 期望：`E[best of 43] = 6.4198`，
仍高于外推铜线 `6.389`。**纯重抽已被算术否决**，必须叠加一个真实增量。

`[公开]` dateRun 扫描：本次扫第 1–6 页（覆盖 2026-07-22 至今，即上轮 07-29 07:06
快照之后的全部新增），第 13 页仍非空（列表已比 Codex 上轮的"第 12 页 Not found"增长，
停止点变化已记录）。异构引擎命中仍只有已审计的 `tiktoktrendz/rogii-dip-aware-hmm-gbm`
（07-26，无新版本）。**没有新候选四门全过。**
`[未核实]` 讨论区本次未复查（上轮 07:06 快照无 organizer 规则/leak/合法性变更）。

### 2026-07-29 07:40 UTC ｜ Codex dev593 private diagnostic ｜ `[公开]` CLI + 登录态页面

- 榜单 CSV：5,886 队；金/银/铜线 `5.686 / 6.412 / 6.451`。账号
  `JINZHOU LI` 官方行 `6.446`、Rank `544`（按严格小于分数重算为 542，差异来自同分）。
- 本账号提交列表只读刷新：2026-07-29 的 5 个对象均仍为 `PENDING`；没有创建竞赛提交，
  没有打开提交对话框或探测剩余额度。
- 公开 kernel 按 `dateRun`、每页 100 条扫描：第 1–11 页有记录，第 12 页 `Not found`。
  最新 `paulodmayra/rogii-geologia-v92-geographic-restoration` 登录态页面为 V138、
  `Best Score 14.814 V76`、Apache-2.0，不是前沿候选；未发现新增低于铜线且四门待审的底座。
- Recent Comments 登录态页面已刷新；最新为 submission format/Notebook exception 等操作主题，
  未见新的 organizer 规则变更、官方 leak 或 overlap/artifact legality 结论。
- 访问状态：leaderboard/submissions/kernels CLI 均成功；Chrome extension 登录态页面可读。
  本条只作当日情报保鲜，不授权任何竞赛提交。

### 2026-07-29 07:27 UTC ｜ Codex Round 5 C1–C4 ｜ `[自测 proxy]` best-of-N 二分与预测平均

`[自测 proxy]` 本地零提交完成 dev593 的 K=6 显式 PF-seed 重放：593 井、
2,900,305 行、500 particles，固定二分 seed `20260729`（A=296 井/B=297 井）。
`sd(RMSE_A/B/full)=0.514695/0.299363/0.150256`，
`corr(A,B)=-0.883189`、Fisher 95% CI `[-0.987178,-0.252890]`。但该代理按
`run_seed:well` 独立哈希，未复现完整 A1-noGold 的 128-seed 线程竞态/GBM/selector/DYN，
所以**原 C1 仍未解决**；它只说明这个显式 seed 代理不支持全局质量迁移，不能证明真实
best-of-N 为假。exact cloud 草稿因会上传本地 dev593 ID 而在 push 前停止。

`[自测 proxy]` C2 严格为正：单次均值/最好单次
`13.360295/13.149222`，K=2..6 累计平均 RMSE
`12.633523/12.458781/12.333608/12.184170/12.116767`；K=6 比最好单次低
`1.032456`。因此触发 C3。

`[推断，源自既有两对 private N=6 warmed-repeat]` no-Gold 2× seed
`m/m_control=1.455098/1.423179`，3× 为 `2.182646/2.134768`；完整 pass 样本已保留，
没有新启 cloud 2×/3× 直接运行，也未作部署决定。`[自测]` C4 已把
`AGENTS.md` 的增量测量门槛从 `<0.15` 更正为约 `0.065–0.08`，依据六次真实 LB
抽样 `sigma_LB=0.0501`；DYN 仍未证实。

完整报告与置信度/证伪条件：
`docs/control_runs/2026-07-29/round5_best_of_n_dev593/ROUND5_REPORT.md`。
本条零竞赛提交、零额度探测、零 C-lockbox。

### 2026-07-29 07:06 UTC ｜ Codex Round 5 C5 ｜ `[公开]` 榜单/dateRun/页面/讨论区只读刷新

`[公开]` 官方 leaderboard (`06:54:09 UTC`) 为 5,886 队；金第 21
`5.686`、银第 294 `6.412`、铜第 588 `6.451`；本账号 `6.446`、第 542、
17 submissions。提交列表显示 control draw 5/6 与 A1-noGold draw 1/2/3 共 5 个
今日对象全部仍 `PENDING`；今日槽位已用满，按 handoff 记剩余 **0**，本轮没有额度
探测、没有竞赛提交。

`[公开]` dateRun page-size 100 第 1–11 页有记录、第 12 页原样 `Not found`。
新增 `my0705/...6-520` 当前 V3、Best `6.520 V1`、903.6s/P100/Apache-2.0，但
`[自测]` 当前源码候选侧 arnav 覆盖 89.7613%，并含 `Q0522`、固定 14,151 行、
`00e12e8b`、4,301 行和统计签名，硬门槛 1 FAIL。Akiiro 当前 V10、Best
`7.572 V9`、666.5s/T4x2/Apache-2.0；源码候选侧覆盖 57.9378%，但仍是
PF+beam+LGBM/CatBoost 重构，且无声明并实测的 hidden 锚点比值/逐井 `F+c`，
硬门槛 2 FAIL。两者依赖由只读 files 端点确认可访问；dataset status 端点统一 404
是端点故障。tiktoktrendz 无 07-26 后新版本。

Recent Comments 新活跃项仍为 submission format / notebook exception 求助；未见
organizer 新规则、leak 或 overlap/artifact-legality 澄清。完整证据与置信度：
`docs/control_runs/2026-07-29/round5_best_of_n_dev593/C5_INTEL_SNAPSHOT.md`。
本条零 C-lockbox 访问。

### 2026-07-29 05:35 UTC ｜ Codex Round 4 收口 ｜ `[公开]` 精确 V8 record + `[自测]` private/paired audit

`[公开]` 用户允许后已从登录态 Kaggle 页面官方版本服务取得精确 V8
`scriptVersionId=338353575` record：默认 CPU image 为
`gcr.io/kaggle-images/python@sha256:c370a5ff...80b08`，`usedCustomDockerImage=false`、
GPU=false、internet=false、6 datasets，kernel source 为
`packagemanager/pm-125564438-at-07-07-2026-07-28-00`。这纠正了此前把 V20 metadata
倒灌给 V8，以及把 notebook source 识别成 `AmgedAlfaqih/7-091-public` 的错误。

`[自测]` 精确 V8 原样 private run 已自然 `COMPLETE`：上传 notebook 与公开 V8 均为
SHA `3efeed099b...05c4`，云端回拉四字段保真；`submission.csv` 为 14151 行、无 NaN、ID
顺序正确、SHA `50f36175...58bb`。对 control 终稿 SHA `b192d3f3...ed4a`，4301 行
（30.3936%）变化，RMSE `0.672591 ft`、max_abs `1.22 ft`，改动行全为约 `-1.22 ft`，
确认是同源 DYNQNEG1220 分支而非异构模型。

`[自测]` 两次 N=6 hidden-path warmed-repeat 均已回拉完整报告/日志/cloud metadata；终态
`ERROR` 是报告写入后的显式预期停止。Frontier/control `m(s/井)` 分别为
`71.753922/112.609524` 与 `75.850177/116.837330`，paired ratio
**`0.637192 / 0.649195`**，均满足 handoff `<=1.0`，runtime admission PASS。
可见井硬编码、license/依赖、原样 private output 也全部 PASS。

但 `[公开]` V8 真实页面分为 `7.505`。`[规划假设]` 以该单抽作 `mu_hat` 并迁移
control `sigma_LB=0.0501`，39 抽最好值约 `7.407`（handoff 分位近似），远差于当前
`6.446`，故最终 **四门技术准入 PASS、换底座 REJECT**。本条目零 Kaggle 竞赛提交、
零额度探测、C-lockbox 未触碰。完整报告：
`docs/control_runs/2026-07-29/frontier_ii_v8_validation/ROUND4_REPORT.md`。

### 2026-07-29 03:50 UTC ｜ Codex Round 4 ｜ `[公开]` 榜单/dateRun/登录态页面 + `[自测]` 源码审计

| 项 | 值 |
|---|---|
| 队伍数 | **5881** |
| 金（第 21）/银（第 294）/**铜（第 588）** | **5.690 / 6.414 / 6.452** |
| 我们 | 官方榜单行 **6.446，Rank 537**，17 submissions |
| 今日剩余提交 | 页面原文 `You have 3 submissions remaining today. This resets in 20 hours.`；已 Cancel，本轮零提交 |
| dateRun | 第 1–11 页有记录，第 12 页原样 `Not found`；最新 10 个 ref 均拉当前源码并核页面 |
| 本账号新状态 | DRAW 5/6 (`55070895/55070897`) 均仍 `PENDING` |

`[公开]` Frontier-II 精确 V8 (`338353575`) 页面为 `Public/Best 7.505 V8`、
`500.8 second run - successful`、CPU、Apache-2.0。`[自测]` 精确下载 SHA
`3efeed099b…05c4`，48 code cells；code-only 复审只有 visualization `DEMO=00bbac68`
和 OOF 注释 `773`，`14151/4301`、固定 SHA、Q0522 均 0 命中。最终 DYNQNEG1220
transaction 从本次 branch report 动态取井/方向/行数，硬编码门 PASS。

但交接所引的是当前 V20 metadata：V8 精确 Input 实际为 6 datasets +
`AmgedAlfaqih/7-091-public`，不是 V20 的 7 datasets + 0 kernel source；V8 精确 docker
仍未确认。旧 CDP helper 的沙箱外启动因可能写 `config.env`、启 detached proxy/临时日志
而被安全审查拒绝，本轮没有绕过。按 §8-5 四字段 stop rule，V8 private run 与两次
warmed-repeat 均 **NOT STARTED**，不能用 V20 digest 冒充 V8。

今日源码发现唯一真实异构件为 `anubhavtyagi1212/...` 的 Dilated 1-D TCN + LGBM，
arnav 覆盖仅 `0.6163%`、无可见井常数、Apache-2.0、仅竞赛输入；但页面 Best
`1332.268 V9`，三口 runtime `12304.3s`、无 hidden 锚点，故 runtime gate FAIL。
今日高分更新 Nikita/GeoAnchor/Stacked/evgendvorkin/hahaha 均含 Q0522 或同类固定
井/行数/SHA，按可见井硬编码 BLOCK。Hellbore 当前源码只有未调用且依赖未定义的
`main()`，Geologia 当前源码 0 bytes；Harshini 三口 13674.4s。没有四门全过的新底座。

Recent Comments 最新活跃帖为 submission exception 求助，未见 organizer 新回复；置顶官方帖
无新规则/leak/artifact-legality 澄清。完整报告：
`docs/control_runs/2026-07-29/frontier_ii_v8_validation/ROUND4_REPORT.md`。

### 2026-07-28 16:08 UTC（北京时间 07-29 00:08）｜附录 A 底座回溯重审｜`[公开]`

| 项 | 值 |
|---|---|
| 队伍数 | **5846** |
| 金（第 21 名）/ 银（第 292 名）/ **铜（第 584 名）** | **5.697 / 6.418 / 6.455** |
| 我们 | **6.501，第 972 名**；账号 `jinzhouli` |
| 今日剩余提交 | 登录态弹窗原文：`You have 0 submissions remaining today. This resets in 8 hours.`；已点 Cancel，本 session **零竞赛提交** |
| dateRun 扫描 | 第 1–11 页各 100 条，第 12 页原样 `Not found`；最新三条仍为 GeoAnchor、Frontier-II、evgendvorkin |
| 当前最好已计分公开页 | `evgendvorkin/roggi-physics-lb-7-872-v48` 精确 **6.397 V59** (`scriptVersionId=338134500`) |

`[公开]` 附录 A 四项回溯结论：精确 V59 页面 `830.5s successful / T4×2 / 7 datasets /
Apache-2.0`，但 scoring cell 内含 Q0522 固定 `00e12e8b`、4301 行、14151 行统计与固定
SHA，故按**可见井硬编码** BLOCK；不再以 `<0.15` 或同源为理由。
`lucifer19/rogii-geoanchor@V9` (`338415852`, 6.498, 801.5s successful, Apache-2.0)
内嵌同一 Q0522 事务，同样 BLOCK。`prvsiyan/rogii-public-score-frontier-ii-visuals@V8`
(`338353575`, 7.505, 500.8s successful, CPU, Apache-2.0) 的 scoring transaction 从本次
branch report 动态取得井/行数/方向，datasets 与 `AmgedAlfaqih/7-091-public` 当前可访问，
硬编码、依赖、license 三项 PASS；500.8s 只覆盖 3 口公开样例，不能外推 hidden，故
runtime 记 **PENDING**、不能宣布四项完整准入。按附录的 `+0.062 / N=43` 规划假设为
`μ≈7.567 / E[min]≈7.37`，被 control 的 `6.545 / 6.34` 规划支配，不追加私测；这里没有
把分数设成技术准入阈值，而是用于硬审后的底座优先级规划。
完整证据见 `docs/control_audit/2026-07-29/ROUND3_BASE_REPLACEMENT_REAUDIT.md`。

精确历史 `kernels pull .../<version> -m` 三次均为 `403 GetKernel`；按三端点 SOP，三个
精确 ref 的 `status` 均 `COMPLETE`、`output` 均成功，故是单端点故障而非全面受阻。
Frontier-II 的 output 端点实际返回最新版产物，未用来冒充 V8；exact 代码来自登录态
`scriptVersionId` 页面 iframe。

讨论区 Recent Comments 已刷新。新增/活跃的 train-copy 合规帖只有参赛者回复，未见组织方
新公告；AI coding-assistant 帖同样没有组织方回复。未发现新的官方规则、leak 或 artifact
legality 结论。CLI submissions 另显示 4 个由其他执行者在本 session 前发起的 best-of-N
竞赛提交仍 `PENDING`；本 session 没有追加竞赛提交。

**置信度：** 榜单、精确版本页面分/三井运行时/license、Q0522 源码与依赖状态高；V8
hidden 出分率未确认；`+0.062` 规划惩罚低到中。**可证伪：** 精确 hidden-ready 源码证明
V59/V9 的固定签名在隐藏运行可靠跳过；或同版本 V8 hidden-scale 成功记录闭环 runtime。

### 2026-07-28 14:22 UTC ｜ Codex Round 3 ｜ `[公开]` CLI 全量 dateRun + 登录态网页 + 当前源码

| 项 | 值 |
|---|---|
| 队伍数 | **5840** |
| 金（第 21 名）/ 银（第 292 名）/ **铜（第 584 名）** | **5.697 / 6.419 / 6.456** |
| 我们 | **6.501，第 963 名**；账号 `jinzhouli` |
| 今日剩余提交 | 登录态弹窗原文：`You have 0 submissions remaining today. This resets in 9 hours.`；已点 Cancel，**本条目零提交** |
| dateRun 扫描 | 第 1–11 页有记录，第 12 页原样 `Not found`；最新 ref 为 `lucifer19/rogii-geoanchor`；另扫 `tiktoktrendz` 全部 4 个公开作品 |
| 当前最好已计分公开页 | `evgendvorkin/roggi-physics-lb-7-872-v48`：登录态 **Best `6.397 V59`**（`scriptVersionId=338134500`）；当前页面 V67，806.2s 成功 |

**新门槛判断**：`6.501−6.397=0.104 < 0.15`，且该 notebook 延续既有 arnav
高同源路线；精确 V59 源码本条目未单独 pull，故只把“同 notebook lineage”作为高同源
旁证，不冒充精确 V59 覆盖率。按 Round 3 规则，它不是可动用额度的机会。
新跑的 `lucifer19/rogii-geoanchor` 页面当前 `Public 7.114`、Best `6.498 V9`；本条目
pull 的最新公开源码对 arnav 行覆盖 `98.1341%`，含 `Q0522`、三口可见井 ID、
`14151/4301` 字面量和 50 个 plot/display 调用，papermill `776.521s`，依赖已挂且页面
Apache-2.0。它相对 6.501 仅好 0.003，明确是同源 public-LB 调参件，不报为机会。
`prvsiyan/rogii-public-score-frontier-ii-visuals` 当前 V20、Best `7.505 V8`；最新源码
对 arnav 覆盖 `99.9824%`、Apache-2.0、7 datasets/0 kernel input、`749.4s` 成功，
同样排除。

**本条目异构候选六项审计**：

| 候选 | 登录态真实分 | arnav 行覆盖 | 依赖可访问性 | license | 可见井硬编码 | 运行时量级 / 结论 |
|---|---:|---:|---|---|---|---|
| `tiktoktrendz/rogii-dip-aware-hmm-gbm` | **无 Public/Best 分** | **0.9505%**（54/5681 行） | metadata 仅竞赛输入，但源码硬读 3 个未挂 dataset 路径 | 页面未显示，**未确认** | 三口 ID、14151/4301 均 0 | 当前源码 code-cell papermill `43200.006s`，0 output；>9h，BLOCK |
| `tiktoktrendz/rogii-hybrid-neural-sequence-model-physic@V6` | **9.705** | **1.0385%**（59/5681 行） | 8 个 kernel input 中 2 个已删除；源码硬读的 3 个 dataset 路径未挂，实际走 fallback | Apache-2.0 | 三口 ID、14151/4301 均 0 | `131.5s` 成功，但当前代码无 active neural/transformer 标记，不能把标题当异构引擎实跑 |

HMM 当前 pull 与 07-26 快照 notebook/metadata SHA 均逐字节相同；它仍是真正的
PF+beam+HMM+HistGBM 非同源线索，但分数、依赖、许可和运行时四个门槛未过。Hybrid
只是低覆盖线索，当前成功分对应 fallback，不能作为 neural 路线证据。07-27 已逐项审计的
SGY DTW、Koushik DTW+LGB、Tamam DTW+LGB、CNN-MTP、Harshini 本次 dateRun 均未重跑；
本条目未把旧页面分伪装成重新实测。

**讨论区与访问状态**：Recent Comments 已刷新；新增方法讨论量化 fixed public slice 与
pipeline rerun scatter，但不是组织方公告，也未引用新的可执行 notebook。未见新的官方规则、
leak 或 artifact-legality 结论。Kaggle CLI 与 Chrome Extension 登录态均正常；本条目只读
打开额度弹窗后 Cancel，未作竞赛提交。原始榜单与当前候选源码位于
`data/intel/20260728T1421Z/`。

### 2026-07-28 07:40 UTC ｜ Codex Round 2 ｜ `[公开]` CLI 榜单/dateRun + 登录态网页

| 项 | 值 |
|---|---|
| 队伍数 | 5811 |
| 金（第 21 名）/ 银（第 290 名）/ **铜（第 581 名）** | 5.833 / 6.422 / **6.459** |
| 我们 | **6.501，第 932 名**；A1 redraw `55045199` 仍显示 `Notebook Running`，未擅自操作 |
| 今日剩余提交 | 登录态弹窗原文：`You have 4 submissions remaining today. This resets in 16 hours.`；已点 Cancel，未提交 |
| dateRun 扫描 | 第 1–11 页有记录，第 12 页原样返回 `Not found`；最新 ref 为 `koushikkumardinda/rogii-wellbore-geology-prediction` |

**当日结论**：榜单 zip、账号 submissions、按 `dateRun` 的公开 kernel 全量列表和
Recent Comments 均已刷新。最新讨论仍为提交格式求助（约 9 小时前），未见组织方新增规则、
leak 或 artifact legality 结论。本轮不基于标题分数建立新候选，继续执行 Round 2 私有测量。
成功 control 的 Submission Details 原文只有 `Succeeded · 3d ago` 与 `Score: 6.566`，
没有隐藏重跑精确时长；故 arnav `~6.6h` 仍标 `[存疑]` 近似，未升级为 `[公开]` 精确锚点。

**R5（`[自测]`，零提交）**：3 井 balanced 零命中由硬门槛 `rank_margin>=0.10` 导致；
三井 margin=`0.053325/0.020225/0.000423`，其余主要门槛通过。全 773 口 train 井的快速
poly-U + carry 代理在同一三切分聚合与 balanced 阈值下命中 `446/773=57.70%`
（Wilson 95% `54.18%–61.13%`）。这是**低置信度代理**，不是含 PF/surface 的精确 Gold
重放；足以否定“隐藏井继续 0 命中”的中性假设，但不能作为精确影响比例。
`v41_runtime_cut_minimal_review` 已重新定性为预测改动候选，禁止按等价件提交。

**R7（`[自测]`，零提交）**：同代码同镜像 no-gold 两跑最终差 `0.318898 ft` RMSE、
14151 行全变；`sp45_projection_submission.csv` 差 `0.972535 ft`。已写入 `AGENTS.md` §8：
跨运行 diff 禁止单变量归因，必须同运行 paired 或多次重复；best-of-N 有量化依据但不授权提交。

**R8（`[自测]`，零提交）**：同代码同 `dafd4ce…40b9` 镜像的 no-gold 第三次 private
measurement run 已归档。三口已知 train 真值井的 RMSE-to-truth 为
`5.921848/5.717703/5.842222`，运行间样本 SD `0.102892`，两两绝对分差中位
`0.124519`、最大 `0.204145`。数量级明显大于 `0.042`，故当前 `6.566 vs 6.524`
可以完全由抽签解释；但样本仅三口重复井、三次运行，不能据此宣称 docker 平均效应为零。

**R6（`[自测]`，零提交）**：同三井 N=6 warmed-repeat 的 pass2..6 平台为 selector
`186.7482s`、Gold `150.8674s`、likPF `60.8668s`（均为每 3 井），故
`m=132.8275s/井`；pass1−平台合计仅 `2.7804s/3井`。代入 `[存疑] ~6.6h` 锚点反解
`n=175.79`，与 `[239,401]` 冲突，按 stop rule 不硬凑、不收紧。最可能是三口样例井成本
不代表隐藏井总体或近似锚点不准；绝对 `T_n` 继续不得作决策。private kernel 四项 metadata
保真，终态 `ERROR` 为 `WARMED_REPEAT_REPORT` 写盘后的预期旧 SHA 断言。

**访问状态**：Kaggle CLI 与 Chrome Extension 登录态页面均正常；提交弹窗只读后 Cancel，
Submission Details 只读后 Cancel，最后已关闭本轮浏览器标签。榜单原始快照位于
`data/intel/20260728T0739Z/`。本轮目前只推送两个 private measurement kernel，未创建竞赛提交。

### 2026-07-28 04:20 UTC ｜ Codex ｜ `[公开]` CLI 榜单 / dateRun kernel + 登录态网页

| 项 | 值 |
|---|---|
| 队伍数 | 5805 |
| 金（第 21 名）/ 银（前 5%，第 291 名）/ **铜（前 10%，第 581 名）** | 5.836 / 6.424 / **6.460** |
| 我们 | **6.501，第 921 名**（`jinzhouli`，12 次历史提交） |
| 今日剩余提交 | 登录态弹窗原文：`You have 5 submissions remaining today. This resets in 20 hours.`；读完已点 Cancel，**未提交** |
| dateRun 最新候选 | `lucifer19/rogii-geoanchor`、`taylorclark637/hellbore-v-6`、`paulodmayra/rogii-geologia-v92-geographic-restoration`、`prvsiyan/rogii-public-score-frontier-ii-visuals` |

**当日结论**：`[公开]` 榜单 CSV、我方 submissions、按 `dateRun` 排序的公开 kernel 列表和 Recent Comments 均已刷新。公开 kernel 全量扫到第 11 页（每页实际 100 条），第 12 页起返回 `Not found`。讨论区最新未置顶话题是提交格式求助（约 5 小时前），未见改变本轮运行时消融的官方规则公告。登录态页面逐一核验：GeoAnchor 当前显示 `Version 2 of 9`，输入版本链接为 `7.049 V 6`；Hellbore 当前 `Version 40 of 40 (scheduled)`，输入链接 `394.379 V 4`；Geologia 当前 `Version 137 of 137 (scheduled)`，输入链接 `14.814 V 76`；Frontier II 当前 `Version 15 of 15`，输入链接 `7.505 V 8`。这些输入链接分数都不是当前版本的本账号实测分；未发现真实页面分严格低于当日铜线的新候选。本轮继续只做私有运行时消融。

**访问状态**：Kaggle CLI 榜单 / submissions / kernels 正常；旧 CDP 检查在沙箱内返回权限阻断，但 Chrome Extension 登录态页面可读。只打开并取消 Submit Prediction 对话框，无竞赛提交。原始榜单快照：`data/intel/20260728T0420Z/`。

**R1 运行时消融台完成（`[自测]`，零提交）**：baseline-nonguard 的云端代码与四项 metadata 均保真，三条同井真值路径未触发；`submission.csv` SHA `b3663e35a9e22b0a965a7d525299af4a61415a7c1912e0b0bf71c08f1b14d9dd`。计时 `F=413.6801s`、`c=137.3935s/井`、`T_292=11.2591h`，9h gate 失败。终态 `ERROR` 来自写盘后的预期旧 SHA 断言。

**R2/R3 完成（`[自测]`，零提交）**：R1 三大循环合计 `403.3056s/3井`；砍 selector / Gold / learned likPF 的相对降幅为 `48.0731% / 45.7785% / 12.4063%`，均未过新版 `>=50%` 主门槛。Gold 独立复跑降幅 `39.3145%`；两次 no-gold 的 `c=75.7475/84.6216s/井`，`T_239/T_292/T_401=5.1701/6.2853/8.5788h` 与 `5.7350/6.9808/9.5429h`。只有 Gold 在 R1 同运行内的 anchor→selected paired 输出逐位相同；selector/likPF 都是预测改动。最小 42-code-cell no-gold review 件已生成，但运行时验收失败，不具备提交资格。`N=292` 只保留为 `[239,401]` 区间内点估计。

### 2026-07-28 03:29 UTC ｜ Claude 当日核实 + 两次提交回分 ｜ `[公开]` CLI 榜单 + `[自测]` 登录态 submissions 页

| 项 | 值 |
|---|---|
| 队伍数 | 5804 |
| 金(21) / 银(290) / **铜(580)** | 5.8360 / 6.4240 / **6.4600** |
| **我们 6.501** | **rank 919**（同分 3 队） |
| 若 6.459 | rank **564**，铜线内 |
| 铜线速率 | `6.4640→6.4600` / 10.6h ≈ **0.009/天**（继续减速）；距截止 8.85 天，外推 **6.38–6.41** |
| 今日剩余提交 | ⚠️ **未核实**（见下） |

| ref | 是什么 | 回分 |
|---|---|---|
| `55034461` | arnav control 钉 BYOD `37c64f7d…`（docker 单变量） | **`6.524`** |
| `55035082` | A1 只改 `_DYN_EXTRA_MAGNITUDE_FT: 0.261→0.52` | **未出分 · `Notebook Timeout`** |

- `[自测]` **docker 效应首次在隐藏集测到：Δ = −0.042**（`6.566→6.524`，同代码
  SHA `26e5e0c1` 逐位相同），吃掉 0.062 缺口的 68%。⚠️ n=1，**docker 效应与同代码
  run-to-run 方差在这一对里不可分离**；但"隐藏分对同一份代码是确定性的"已被推翻。
- `[自测]` δ=0.52 死于 **`Notebook Timeout`**（登录态页面原文）。δ 不影响运行时 →
  **A1 家族本来就压在 9h 悬崖上**。同族隐藏重跑记录：arnav control 成功(~6.6h)、
  T1 成功、A1 成功、V41 verbatim 超时、本次超时。**先砍运行时，再谈任何增量。**
- **更正本 session 早先一条错判**："`private_timed` 结构上不可提交"是错的——回 6.501
  的正是该 kernel 的 Version 2，云端 code SHA 与本地归档相同、确实含无保护断言。
  `[存疑]` 解释：断言在 `submission.csv` 写盘后才执行，Kaggle 仍收走已生成的文件；
  timeout 则直接判死。未直接验证。

**访问状态**：Kaggle CLI 榜单/提交记录正常；CDP 登录态 submissions 页读取正常，
读后已关闭自建 tab、未点任何提交按钮。⚠️ **今日剩余次数未读到**——submissions
页面正文不含该字段，而它只在 `Submit Prediction` 弹窗里，本 session 未点。按每日 5 次、
重置约 00:24 UTC、两次提交均在重置前**推断**为 5 次，**这是推断不是实测**。
公开 kernel `dateRun` 全量扫描与讨论区扫描本 session **未做**。

### 2026-07-27 17:48 UTC ｜ Claude 执行两次提交 ｜ `[自测]` 今日已用 2 次，剩 **2** 次

| ref | 时间 UTC | 是什么 | 预期 | 回分 |
|---|---|---|---|---|
| `55034461` | 17:09:13 | T1 arnav control 钉 BYOD `37c64f7d…`（docker 单变量） | 镜像无效→`6.566`；有效→`~6.504` | 待回填 |
| `55035082` | 17:48:23 | A1 只改 `_DYN_EXTRA_MAGNITUDE_FT: 0.261→0.52` | 线性→`~6.436`；最优点在 0.261→`~6.566` | 待回填 |

两次均为代码竞赛隐藏重跑，回分需数小时。验收细节与 §9 计时见 `progress.md` 同日两条。

- `[自测]` δ=0.52 的单变量性已坐实到逐位：`source_file_sha=b192d3f3…`、
  `source_prediction_sha=5e7b6d65…` 与 A1 相同，`submission_before_dynamic_branch.csv`
  与 A1 逐位相同，终稿与 A1 相差**恰好 4301 行、每行恰好 `0.259`**。
- `[自测]` **负结果**：`..._private_timed` 孪生体写死了 A1 的可见井 SHA 自检，
  隐藏集上永远不可能通过 → **结构上不可提交**，只能私跑测 §9；A1 当初提交的是
  `..._review`。该次 ERROR 未消耗提交额度。
- `[自测]` **§9 的 `T_200` 同代码两测差 1.6 倍**（4.586h vs 7.545h），
  单次运行的"安全系数"不可信，锚点法才可靠。两次都 `<9h`，门槛通过。

**访问状态**：Kaggle CLI push / status / output / pull / submit 全部正常。
⚠️ `kernels push` 会用 **title** 而不是 metadata 里的 `id` 解析 slug——第一次落在了
`rogii-v41-dyn-delta-0-52-probe`。已改为让 title 与目标 slug 一致，未用删字段绕开。

### 2026-07-27 16:53 UTC ｜ Claude 复核 Codex T1–T4 ｜ `[公开]` 榜单直拉 + `[自测]` 归档复算，零提交

| 项 | 值 |
|---|---|
| 队伍数 | 5788 |
| 金(21) / 银(289) / **铜(578)** | 5.8390 / 6.4300 / **6.4640** |
| **A1 = 6.501** | **rank 877**（同分 3 队） |
| 若 6.436 | rank 325（同分 7 队，**并列判我们输**，须严格低于线） |
| 榜首 | 4.679；`[6.3,6.7]` 堆叠 1153 队 |
| 今日剩余提交 | `[转述]` Codex 16:24Z 网页原文 4 次，8h 后重置；本 session 未再核 |

**结论：T2 成立且已被 A1 自己的云端记录独立坐实；T1 的判定口径无效，其"未命中"不构成证据。**

1. `[自测]` **A1 实际运行镜像已确认**：`kaggle kernels pull -m
   jinzhouli/rogii-v41-devisualized-dynq0261-private-timed` 回包
   `docker_image=gcr.io/kaggle-images/python@sha256:dafd4ce…40b9`、`enable_gpu=false`
   —— 与 T2 取得的 V41 精确记录**同一镜像**。此前 T2 只是从"字段缺失=default"推断，
   现在是 A1 云端实测。A1↔V41 的 `0.062` **确定不含任何 docker 成分**。
   （`…-review` 那只 kernel GetKernel 仍 403，但产出被提交的是 `…-private-timed`，
   已成功拉回，按 §8-7 记为单端点故障，非访问受阻。）
2. `[自测]` **sp45 五行指纹不是有效的环境指纹，T1 的验收门槛在原理上不可能通过。**
   07-26 两次运行 `rogii-v41-ablation-dyn0` 与 `rogii-v41-original-dynq0261`
   云端 metadata 均为同一 `dafd4ce…`，源码 diff 只有 `_DYN_EXTRA_MAGNITUDE_FT:
   0.261→0.0`（code cell 43），而该常数在日志 `t≈851s` 才被使用、sp45 表 `t≈676s`
   就已写出——**因果上不可能影响 sp45**。实测两次 sp45 却不同：
   w0.60 `mean_tvt` 差 `0.027629`、`rmse_vs_sp45` 差 `0.031169`；
   `submission_sp45_learned_w0.60.csv` 逐行比对 RMS `0.144569 ft`、**逐位相同行 0%**。
   我们三次 V41 族运行的 `rmse_vs_sp45` 跨度 `2.091915–2.156055`（`0.064`）、
   `mean_tvt` 跨度 `0.193`。
   → T1 相对 arnav 的残差 `+0.069045` **落在我们自己同镜像的抖动带内**。
   T1 只能说"分辨率不够"，不能说"docker 不解释这 0.062"。
3. **`AGENTS.md` §8 第 4 条须二次修订**：现行文本要求"今后环境一致性必须用 pre-guard
   诊断行（含 sp45 那一行）做指纹比对"——该条按上一点作废。sp45/`learned_trajectory`
   是**同镜像下也不可复现**的通道；只有 `Loaded lightgbm-*/catboost-*`、
   Ridge 5 折与 Overall 在所有归档运行里逐位稳定，可作指纹。
4. `[自测]` **guard 遮蔽范围已量化**：归档 `submission.csv` 只有 **3 口井 / 14151 行**
   （`00bbac68` 6014、`00e12e8b` 4301、`000d7d20` 3836），且三口全走
   `overridden=3 skipped=0`。因此 arnav / leonid / 我们 default control / 我们 BYOD 钉版
   control / 我们 δ=0 消融**五次运行样例输出同为 SHA `b192d3f3…`**，
   δ=0.261 的两次同为 `3aa70259…`——这只证明 guard 抄了同样的真值，
   **对隐藏集零信息量**。推论：docker 对隐藏分的影响**只能靠一次提交测**，
   任何 3 井私跑都判不了。
5. `[自测]` **DYN 是目前唯一被证实能改变交付物的杠杆**：`b192d3f3…` 与
   `3aa70259…` 逐行 diff = RMS `0.143890 ft`、max `0.2610 ft`、**30.39% 行被改动**；
   对应 LB `6.566 → 6.501`（−0.065）。其余（PF/sp45/model-package/branch-hedge/
   gold-prefix）在五次运行里对最终文件零贡献，`model package gate 26.701 > 25.000`
   在每次运行里都是关的。

**访问状态**：Kaggle CLI 榜单/提交记录/自有 kernel metadata 正常；旧版本 GetKernel 403
（已知单端点限制）。本 session 未开登录态浏览器，公开 kernel `dateRun` 全量扫描
沿用 Codex 16:24Z 的第 1–11 页结果，未重复扫描。

### 2026-07-27 16:40 UTC ｜ Codex T1–T4 最终判定 ｜ `[自测]+[公开]` 零提交

**原“0.062 由 docker 差异导致”结论作废。** `[自测]` arnav control 钉回 BYOD 后 5 行 sp45 数值改变但全部未命中 arnav；`[公开]` V41 精确版本记录又证明 V41 与 A1 本来都使用同一 default `dafd4ce...40b9`，四个 metadata 字段无有效偏离。故 docker 会影响 PF/sp45 路径，但不能解释 V41/A1 的 0.062；T3 条件不成立且把 A1 改为 BYOD 会偏离原版。全程零竞赛提交，C-lockbox 未触碰。

### 2026-07-27 16:34 UTC ｜ Codex T1 docker 钉版指纹测试 ｜ `[自测]` 私有 Kaggle 自然运行，零提交

- 全新 private slug `jinzhouli/rogii-arnav-control-byod-pin-20260728a` 自然 `COMPLETE`；终态后云端拉回实际 `docker_image=gcr.io/kaggle-private-byod/python@sha256:37c64f7dd9c54116ecd1bcc88817c5469b88387388fade02bfa8bf3fc647d461`，同时确认 `enable_gpu=true`、8 datasets（含 yuki16）、`kernel_sources=[]`。源码 SHA-256 `d3f8258e...cb90` 与 arnav 归档逐字节相同。
- `[自测]` 5 行 sp45 **全部未命中 arnav**；w0.60=`11904.893872 / 277.739029 / 2.153463 / 4.434069`，相对 arnav `rmse_vs_sp45 +0.069045`，相对旧 default control `-0.292501`。判定：**数值变了但没命中**，docker 相关但仍有残留变量；不是“docker 已确认完全解释”。
- LGB/CatBoost、Ridge folds/Overall、selector、guard 与 model-package gate 均保持预期指纹。按预注册规则 **T3 不执行**；未提交竞赛、未触碰 C-lockbox。完整证据：`docs/control_runs/2026-07-28/jinzhouli__rogii-arnav-control-byod-pin-20260728a/T1_DOCKER_PIN_FINGERPRINT.md`。

### 2026-07-27 16:38 UTC ｜ Codex T2 公开底座 metadata 取证（补查定案）｜ `[公开]` Kaggle 精确版本记录

- `[公开]` Kaggle 页面官方 `kernelsService.listKernelVersions` 对 `run.id=337958590 / V41` 的精确记录：`pinningType=unpinned`、`usedCustomDockerImage=false`、实际镜像为 default `gcr.io/kaggle-images/python@sha256:dafd4ce5668bbf1ad422e4c109e0f18c9623c3a7c7f48b0235f13142755c40b9`、`enable_gpu=false`、网络关闭、7 datasets + `AmgedAlfaqih/7-091-public`。
- A1 与 V41 的 `docker_image / enable_gpu / dataset_sources / kernel_sources` **四字段实际全部一致**；A1 缺 `docker_image` 即未钉版 default，不是 BYOD 偏离。故“V41/A1 的 0.062 来自 docker 差异”被精确 metadata 直接证伪；把 A1 钉到 `37c64f...` 反而会偏离 V41 原版。
- 旧版 CLI pull/GetKernel=403；按 §8 复核 `status=COMPLETE`、`output` 成功，但 CLI output 忽略旧版本，未冒充精确 V41。最终精确证据归档为 `docs/control_audit/2026-07-28/v41_exact_v41/KAGGLE_INTERNAL_VERSION_RECORD.json`。
- `[公开]` 精确 V41 w0.60 指纹：`mean_tvt=11905.037281 / std_tvt=277.488732 / rmse_vs_sp45=2.289750 / p95_abs_vs_sp45=4.960821`；完整 5 行与基准表见 `docs/control_audit/2026-07-28/PUBLIC_BASELINE_METADATA.md`。零 push、零运行、零提交。

### 2026-07-27 16:24 UTC ｜ Codex T4 登录态三查 ｜ `[公开]` Kaggle 登录态网页 + CLI `dateRun`

- 今日剩余提交次数网页原文：`You have 4 submissions remaining today. This resets in 8 hours.`；读取后已点 `Cancel`，**零提交**。
- 并列规则：本竞赛 Rules 原文 `In the event of a tie, the Submission that was entered first to the Competition will be the winner.`；Kaggle Staff 讨论帖同样说明 tied entries 按提交时间先后排序。结论：**同分时先提交者在前**。来源：https://www.kaggle.com/competitions/rogii-wellbore-geology-prediction/rules 与 https://www.kaggle.com/discussions/general/4757 。
- `[公开]` 公开 kernel 严格按 `dateRun` 从新到旧扫描：第 1–11 页均有记录（每页 100），第 12 页首次 `Not found`，覆盖到 2026-05-31。登录态页面依次核到第 5 个最新 ref `evgendvorkin/roggi-physics-lb-7-872-v48`：当前 V62 `Public Score 6.437`，`Best Score 6.419 V60`，严格低于交接铜线 `6.4650`，触发停止线。最好候选仍为 V60 `6.419`，但沿用既有只读审计：arnav 高同源，且 V60 含 Q0522 可见样例硬编码/隐藏不兼容与重可视化尾巴，**BLOCK**；未运行、未提交。

### 2026-07-27 15:46 UTC ｜ Claude（整合轮，A1 回分后）｜ `[自测]` Kaggle CLI 直拉

| 项 | 值 |
|---|---|
| 队伍数 | 5786 |
| 🥇 金 / 🥈 银（289）/ 🥉 **铜（578）** | 5.8390 / 6.4310 / **6.4650** |
| **A1 = 6.501** | **rank 873**（同分 3 队）；较 6.559 前进 0.058 |
| 若得 6.439 | rank 339（同分 8 队），**铜线内** |
| 铜线速率 | 6.495→6.465，已从 0.019/天 减速到 ~0.012/天；截止日外推 **6.44±0.01** |
| `probe`(07-26 22:22) | 终态 COMPLETE **但无 public score** → 与 13:09 V41 verbatim 同属失败提交 |
| 今日剩余提交 | **未核实**（本 session 无登录态浏览器） |

**两项判定性复算（`[自测]`，全部基于仓库归档，可原样复跑）**：

**① DYN 悬案关闭。** `6.566−6.501 = 0.0650`，`6.504−6.439 = 0.0650` —— DYN 增量在两个
环境里**逐位相同**。所以"0.127 算术不通"里的 0.127 从来不是真实量（它是跨环境相减）。
按真值 0.065 重算压力测试：所需条件误差 `10.54 → 5.48 ft`（f=0.304），对双峰长尾子人群
完全正常。**DYN 定性改为"机制真实、跨环境已验证迁移"，private 回吐置信度 0.80 → ~0.25。**

**② docker 假说：改用单变量对照，结论成立但机制大幅缩小。** 三次 code SHA 逐位相同
（`26e5e0c1489da142`/45 cells）的运行，每对只差一个 metadata 字段：

| 运行 | docker | datasets | sp45 `mean_tvt` | `rmse_vs_sp45` | LB |
|---|---|---:|---:|---:|---:|
| arnav 原版 | byod | 8 | 11905.136590 | 2.084418 | 6.504 |
| leonid 原版 | byod | 7（无 yuki16） | 11904.989082 | 2.287303 | 6.516 |
| 我们 control | **default** | 8 | 11905.002620 | 2.445964 | **6.566** |

换 dataset → ΔLB `0.012`；换 docker → ΔLB `0.062`（噪声底的 5 倍）。
**但 GBM/Ridge/CatBoost 栈逐位相同**（四次运行 `Loaded lightgbm-1 10.7668`、Ridge 5 折
`9.4973/10.8118/9.3836/11.4277/10.8220`、`Overall 10.4197`、`p95 diff 26.701`、selector
`z_span`、guard `override rmse` 全部一致到 4 位小数）→ 差异**只在 PF/sp45 路径**。
另排除 dataset 版本漂移（八个 dataset 最新更新均在 `2026-06-27` 前）。

**③ 作废一条全项目用错的证据**：\"输出逐字节相同 ⇒ 环境确定性已验证\" 无效——3 口可见井
全部 `GUARDED override`（`override rmse=0.0101/0.0090/0.0079` 即抄训练真值）。
已改写 `AGENTS.md` §8-4 并新增 §8-5 metadata 保真门槛、§8-6 提交登记。

行动规划见 `docs/08_integrated_review_and_plan_2026-07-27.md`：P0-1 钉回镜像但
**先私跑用 sp45 指纹零提交判定**，P0-2 δ-探测，P0-3 废弃 B 槽改 δ 减半对冲。
本条目未做 dateRun 全量扫描、讨论区与额度核实。

### 2026-07-27 06:10 UTC ｜ Claude（第三方复盘 session）｜ `[自测]` Kaggle CLI 直拉（本次未用浏览器）

| 项 | 值 |
|---|---|
| 队伍数 | 5768 |
| 🥇 金（第 21 名） | 5.8390 |
| 🥈 银（第 288 名） | 6.4350 |
| 🥉 **铜（第 576 名）** | **6.4670** |
| **我们（6.5590）** | 榜单 CSV `Rank=1061`（JINZHOU LI，8 次提交） |
| `[6.3,6.7]` 堆叠区 | 1129 队；`[6.43,6.47]` 内 354 队 |
| 提交状态 | A1 去可视化版 **05:31 UTC 已提交，PENDING**；07-26 22:22 的 `probe` 仍 PENDING（已 >7.7h，接近 9h 墙） |
| 今日剩余提交 | **未核实**（本 session 无登录态浏览器；不冒充） |

**同分簇考古（新增观测口径，`[自测]` 从榜单 CSV 统计）**：6.467×**30 队**（rank 548..577，**恰骑铜线 576**）、6.468×11、6.439×9、6.451×6、6.504×**8**、6.419×5、6.566×**1（不是我们**，该队 LastSubmissionDate=07-23，早于我们 07-25 的 control 提交**）**。铜线即 fork 簇本身。银铜差 0.032。铜线速率减速：07-25 区间 ~0.019/天 → 最近 18h ~0.012/天。

**两项判定性自测**：① carry 3 样例井本地 RMSE=`11.5393` ≠ LB `15.883`，而 773 井 flat oracle=15.91≈LB → **公开榜不是 3 样例井，隐藏集为与训练分布相近的大集合**（同时排除"公开榜=样例井"世界线）。② 结合 V41 verbatim 超时与 control 隐藏重跑 ~6.6h，V60 的 `Q0522` 按字面（`rows==14151`/井 `00e12e8b` 断言）**不可能在隐藏重跑完成**，其页面 6.419 属版本-分数错配 → kernel 页面钉版本读分已两次失灵（arnav 6.504/6.566、V60 6.419），**任何页面分未经本账号重跑一律降级 `[存疑]`**。

**本条目范围声明**：本 session 为第三方复盘，只做榜单/提交 CLI 刷新与本地证据复核；按 dateRun 的全量 kernel 扫描、讨论区、剩余额度三项**未执行**，交由下个 Codex session 补。完整复盘见 `docs/07_third_party_review_claude_2026-07-27.md`。

### 2026-07-27 05:16 UTC ｜ Codex ｜ `[自测]` Tamam V4 运行时 + dev593 严格 OOF

`tamamfajar/notebooke0b75a04a9@V4` 的隐藏兼容 model 路径私有探针自然 `COMPLETE`：
3/3 model、0 lookup、0 const；`F=127.882748s`、`c=2.134657s/井`、
`F+200c=0.154115h < 1.5h`，通过增量运行时门槛。

只用 arnav proxy parquet 显式列出的 593 开发井做严格 5 折 well-OOF，未读取 C-lockbox
manifest/井列表/性能：Tamam `σ₂=13.176885`、arnav `base+d` 代理 `σ₁=10.059772`、
误差 `ρ=0.593518`。该 ρ 仍是已知偏乐观弱代理口径；Track B 先例为代理约 0.385、
实际约 0.48。部署尺度 `6.439/13.190` 的正权重阈值约 0.488，故实测及
`ρ+0.10/+0.15` 三情景最优 Tamam 权重均为 0、blend 均为 6.439。只交分析，
不建提交 notebook。详见 `docs/control_runs/2026-07-27/tamam_v4_dev593_proxy/TAMAM_V4_BLEND_ANALYSIS.md`。

### 2026-07-27 ｜ 用户战略定案 ｜ `[用户提供数据与推演，待后续实时快照逐点更新]`

| 战略量 | 值 |
|---|---|
| 铜线观测 | `6.495 → 6.468`，跨度 `1.8 天` |
| 下降速率 | `0.0149 RMSE/天` |
| 距截止 | `9.9 天` |
| 线性外推铜线 | `6.321` |
| 速率减半外推铜线 | `6.394` |
| 当前银铜差 | `0.033` |

**剩余赛程战略前提**：铜线正在向“最好的公开 kernel 分数”收敛；公开 kernel
人人可获得，最终达到该分的队伍比例可能超过 10%，银铜线压缩是同一现象的旁证。
因此，提交“等于最好公开 kernel”的结果最多提供边界位置，不能作为截止时奖牌保障；
要提高进入奖牌区的概率，必须取得**严格优于公开前沿**的自主增量。异构低相关引擎与
任何经验证严格为正的自主增量因而升为主线，而不是仅按候选单体页面分排序。

上述 `6.321/6.394` 是基于用户给定两点的情景外推，不是假装确定的未来奖牌线；后续
每次当日核实都用新快照更新斜率，并保留线性趋势失效的可能。

### 2026-07-27 04:20 UTC ｜ Codex ｜ `[公开]` dateRun + 登录态页面 + 公开源码

本轮按升级后的异构主线扫描：竞赛 `dateRun` 至少完成前 4 页（覆盖到 07-10），另查
Recent Comments 讨论区、pattern-matching 主题、`tiktoktrendz`/`sgy2512`/Haruki 等作者
版本。候选页面分均取登录态真实 `Public Score / Best Score`，不是标题分。

| 候选 | arnav 行覆盖 | 真实页面分 | 依赖/硬编码/尾巴 | 运行时结论 |
|---|---:|---:|---|---|
| `tiktoktrendz/rogii-hybrid-neural-sequence-model-physic@V6` | 4.83% | 9.705 | 1个 input 已删除，另外3个硬路径未挂载；实际 fallback；无可见井常数/绘图 | 131.5s，但依赖不完整，BLOCK |
| `sgy2512/rogii-lgb-v48@V3` | 8.09% | 10.552 | 仅竞赛数据；DTW/beam/XGB；无硬编码/绘图 | 3井5h33m43s，算法本体运行时必败 |
| `koushikkumardinda/...@V15` | 2.92% | 24.627（Best 20.879 V2） | 仅竞赛数据；DTW+LGB；无硬编码/绘图 | 342.1s；需正式 F/c 并按增量 `<1.5h` 判断 |
| `tamamfajar/notebooke0b75a04a9@V4` | 2.22% | 13.190（Best 12.995 V3） | 仅竞赛数据；DTW+structural blend+learned-GR；无硬编码/绘图 | 117.9s；结构完整，保留低相关候选 |
| `luffyh04/harshini-submission-f@V8` | 3.86% | Best 7.910 V7（非当前V8分） | 仅竞赛数据；LGB/CatBoost；无硬编码/绘图 | 3井3h27m55s，算法本体运行时必败 |
| `kagglebbgg/rogii-cnn-mtp-train@V11` | 1.11% | Best 15.826 V8（非当前V11分） | 仅竞赛数据；TensorFlow Conv2D；无报告尾巴，但源码含3个样例井ID字面量 | 1016.2s；版本分不对齐且硬编码审计不通过 |

同批反例：`mtoshidesu/...` 与 `romanrozen/beam-search...` 虽标题不同，arnav覆盖分别
92.55%/93.89%，仍是同源；`scottweeden/GP-HSMM` 当前版本0输出且历史Best 1231.105；
`paulodmayra/...@V136` 当前源码为空、0输出，历史V76分无法与当前源码对齐；均不进入
可用异构池。讨论区本轮读取的 pattern-matching 主题没有 notebook 链接。

**当前异构池判断**：Tamam 与 Koushik 满足“低覆盖+真实分+依赖完整+无可见井常数+
无重报告尾巴”；CNN-MTP 是方法学异构但因样例井字面量不满足硬门槛。候选单体分均差，
只保留低相关研究价值；未私有运行、未提交、未探提交额度。

### 2026-07-27 03:23 UTC ｜ Codex ｜ `[公开]` Kaggle CLI + 登录态 V60 页面

| 项 | 值 |
|---|---|
| 队伍数 | 5765 |
| 🥇 金（第 21 名） | 5.8390 |
| 🥈 银（第 288 名） | 6.4350 |
| 🥉 铜（第 576 名） | 6.4680 |
| 我们（6.5590） | 原始 CSV score-rank 1053；CLI 已有提交列表仍显示 probe=`PENDING` |
| `[6.3,6.7]` 堆叠区 | 1123 队 |
| 今日剩余提交 | 本次遵守用户指令，**未通过 submit/提交入口探额度**；沿用 02:55 UTC 当日已核值 5 次，不冒充 03:23 刷新值 |

**V60 审计停止结论**：登录态页面确认精确 `V60`、`Public Score/Best Score 6.419`、
`12m36s · GPU T4×2`、Apache-2.0，页面未见 `Copied from private`；7 个 Dataset 的
`files` 端点本次全部可访问。源码与 arnav 匹配5654行、覆盖 arnav `98.7598%`，仍为
同源 A 槽候选、无 blend 价值。但新增 `Q0522` 明确硬编码可见样例井 `00e12e8b`、
`4301` 行、base SHA `b192d3...`、`+0.522ft`、总移位 `2.522ft` 和总行数 `14151`；
按源码字面不兼容约200口隐藏井，且属于手调常数。尾部 25,724 字符视觉 appendix
还被完整重复拼接两遍。审计结论为 **BLOCK / 不运行**；只生成标为【我们的改动】的
本地去可视化审阅副本，未 push、未运行、未提交。

**访问状态**：沙箱内 CLI 首次因 DNS 隔离失败，受控网络只读重试后榜单、已有提交、
kernel status 与7个 dataset files 均成功。榜单 zip SHA-256=
`84e77807a0b1e18910c69237d7d74a39a31513e8935b2be88b2b53632fbf3fa0`，快照位于
`data/intel/20260727T0323Z/`。讨论区沿用同一小时前 02:55 UTC 的登录态核实，未用旧值
冒充本次刷新；C-lockbox 未触碰。

### 2026-07-27 02:55 UTC ｜ Codex ｜ `[公开]` Kaggle 登录态页面 + 原始榜单 CSV

| 项 | 值 |
|---|---|
| 队伍数 | 5766 |
| 🥇 金（第 21 名） | 5.8390 |
| 🥈 银（前 5%，第 288 名） | 6.4350 |
| 🥉 **铜（前 10%，第 576 名）** | **6.4680** |
| **我们（6.5590）** | 登录态页面**第1054名**、Entries=`8`；原始 CSV 同分 score-rank=1053 |
| `[6.3, 6.7]` 堆叠区 | 1123队 |
| 今日剩余提交 | **5次**；网页原文：`You have 5 submissions remaining today. This resets in 21 hours.`，读取后 Cancel |
| 13:09 V41 | `Error / Notebook Timeout`，public score 空；详情原文见下，不是“低分” |

**V41 异常原文**：`Notebook Timeout`；`Your submission notebook exceeded the allowed runtime. Review the competition's Code Requirements page for the time limits. Note that the hidden dataset can be larger/smaller/different than the public dataset.` 页面没有 traceback 或 `DYNQ0261:` 错误。五类 DYN fail-closed 均为即时 `RuntimeError`，错误类型与 runtime timeout 不符；当前证据不支持它们触发。另有一条独立的 `Notebook Running · 5h ago · probe`，不能与13:09 timeout混同。本次未创建或提交任何任务。完整记录见 `docs/control_audit/2026-07-27/V41_SUBMISSION_TIMEOUT_READ_ONLY.md`。

**公开前沿停止点**：最近运行列表先审计 `mtoshidesu/rogii-test-another-approch-2nd`，页面真实分`6.604`，抽取代码SHA=`52fd5957d387c3cf9298041f218cd7662d83ed48c1b819e09f57ef670ae58c70`，代码cell `47`、与arnav逐cell相同`44/47`，匹配5724行、覆盖arnav`99.9825%`（覆盖候选`96.8692%`），同源且更差。随后 `evgendvorkin/roggi-physics-lb-7-872-v48@V60` 页面真实分`6.419`、12m36s、T4×2；代码SHA=`964cf9616c73ab3bc2bd781b138d86d455c81cecc95086b562341818dd576a66`，代码cell `53`、逐cell相同`0/53`，但匹配5654行、覆盖arnav`98.7598%`（覆盖候选`89.7603%`）。因此它是同源更低分，只能替换A槽、无blend价值；因页面分低于当日铜/银线触发停止，不再继续扫，不运行、不提交。

**讨论区与访问状态**：登录态可用。相关旧讨论确认存在“公开三井约15分钟、隐藏评分9小时后timeout”的同类现象，但回复来自参赛者，不是组织方官方解释；未见新的官方规则、leak或artifact legality结论。榜单CSV SHA-256=`050f6101c2f660dd2b372058a66e9c1c22c48f688918987a7d3ab7d95426fb40`；快照和两份候选源码位于`data/intel/20260727T0255Z/`。

### 2026-07-26 13:52 UTC ｜ Codex ｜ `[公开]` Kaggle CLI + 登录态页面

| 项 | 值 |
|---|---|
| 队伍数 | 5731 |
| 🥇 金（第 21 名） | 5.8640 |
| 🥈 银（前 5%，第 286 名） | 6.4410 |
| 🥉 **铜（前 10%，第 573 名）** | **6.4750** |
| **我们（6.5590）** | **第 989 名**（榜单账号 `jinzhouli`，7 次已计分提交） |
| `[6.3, 6.7]` 堆叠区 | 1074 队 |
| 今日剩余提交 | **3 次**（登录态对话框原文：`You have 3 submissions remaining today. This resets in 10 hours.`；只读后 Cancel） |
| 本账号 V41 | 用户已于13:09本地时间提交；19:42 UTC 再次只读刷新仍为 `SubmissionStatus.PENDING`，未用旧页面6.439冒充本账号回分 |

**异构引擎停止点**：按 `dateRun` 已列出前 8 页、每页 100 个公开 kernel；在继续翻页前优先审计最新的明显异构候选 `tiktoktrendz/rogii-dip-aware-hmm-gbm`，并触发“覆盖 <80% 立即停”规则。候选抽取代码 SHA=`0e45428c…34b2f`，arnav=`ee93ce4c…c126088`；候选 1 个代码 cell、arnav 45 个，逐 cell 相同 `0/1`；SequenceMatcher 匹配 54 行，覆盖 arnav `0.9432%`、覆盖候选自身 `7.9295%`。方法确为 PF + beam + HMM + HistGBM，属于非同源引擎线索。

**可用性结论**：候选当前**没有页面真实分**，登录态页面显示仍运行 `39952.4s`、Output `0 B`，已经超过竞赛9小时限制；kernel metadata 只挂竞赛输入、0 Dataset/0 notebook input，但源码硬引用 `ravaghi/wellbore-geology-prediction-artifacts`、`fleongg/rogii-claude-models-pub`、`rogii-model-package` 三个未挂载路径。因此标记为“高价值异构线索，但当前未计分/不可离线复现”，不冒充 ≤6.7 的合格 blend 伙伴，按停止规则不再继续翻页。

**讨论区与访问状态**：Recent Comments/置顶主题已刷新，未见新的组织方规则变更、官方 leak 或 artifact legality 结论。Kaggle CLI 沙箱内首次因 DNS 隔离失败，按规则在受控网络环境重试后榜单、提交记录与 kernel pull 成功；Chrome remote debugging 本次连接成功。榜单 zip SHA-256=`0bc22568…9963`；原始快照、候选源码与 metadata 位于 `data/intel/20260726T1352Z/`。未运行候选、未提交任何东西。

### 2026-07-26 12:05 UTC ｜ Codex ｜ `[公开]` Kaggle CLI + 登录态页面

| 项 | 值 |
|---|---|
| 队伍数 | 5728 |
| 🥇 金（第 21 名） | 5.8640 |
| 🥈 银（前 5%，第 286 名） | 6.4410 |
| 🥉 **铜（前 10%，第 572 名）** | **6.4760** |
| **我们（6.5590）** | **第 983 名**（榜单账号 `jinzhouli`，7 次提交） |
| V41（6.4390）的当时点 score-rank | 第 266 名 |
| `[6.3, 6.7]` 堆叠区 | 1067 队 |
| 公开 kernel 复核 | `prvsiyan/rogii-public-frontier-blend-research-visuals` 最新 `dateRun=2026-07-26 11:53:07Z`；登录态页面仍显示 **Best Score 6.439 V41**，当前 notebook 已继续到 V47，故 P0-c 只使用已审计并归档的精确 V41，不跟随最新版 |
| 今日剩余提交 | **4 次**（登录态对话框原文：`You have 4 submissions remaining today. This resets in 12 hours.`） |

**当日结论**：榜单、公开 kernel 三页和 Recent Comments 均已刷新；讨论区未见新的组织方规则变更、官方 leak 或 artifact legality 结论。用户已授权 P0-c：原样推送已审计 V41 到私有 kernel 并运行验收，但竞赛提交仍由用户执行；P0-d 必须等 P0-c 完成后才建立。

**访问状态**：Chrome 前置检查原文为 `node: ok (v24.13.1)` / `chrome: ok (port 9222)` / `proxy: ready`。Kaggle CLI 榜单、提交记录、kernel 列表全部成功；只打开提交对话框读取配额后点击 Cancel，未提交。原始榜单快照及 zip SHA-256 `305a4dfdc0303b6ec04990cd878cb190d3b92ab611574b2d7161bda9bca3ea76` 位于 `data/intel/20260726T1205Z/`。

### 2026-07-26 10:51 UTC ｜ Codex ｜ `[公开]` Kaggle CLI + 登录态页面

| 项 | 值 |
|---|---|
| 队伍数 | 5726 |
| 🥇 金（第 21 名） | 5.8680 |
| 🥈 银（前 5%，第 286 名） | 6.4420 |
| 🥉 **铜（前 10%，第 572 名）** | **6.4760** |
| **我们（6.5590）** | **第 976 名**（榜单账号 `jinzhouli`，7 次提交） |
| `[6.3, 6.7]` 堆叠区 | 1063 队 |
| P0 候选 | `prvsiyan/rogii-public-frontier-blend-research-visuals`：精确 `V41 / scriptVersionId=337958590`，页面 `[公开]` `Public Score 6.439 / Best Score 6.439 V41`，Apache-2.0，929.2s successful |
| 今日剩余提交 | **4 次**（登录态对话框原文：`You have 4 submissions remaining today. This resets in 13 hours.`） |

**纠正定位（用户指示，已由 Codex 复核）**：V41 与 arnav 代码 99.98% 同源，所以**没有独立 blend 分量价值**；但这不削弱它作为**直接替换底座**的价值。`data/intel/20260726T1036Z/` 快照为5724队：V41 `6.439` 对应 score-rank 260，银线 `6.4420`、铜线 `6.4760`，本账号 `6.559` 第975名。10:51Z刷新后仅因榜单流动变为 score-rank 262 / 本账号第976名；战略定位不变：若原样私有复现通过，V41 应替换 6.559 底座，而不是拿去做同源 blend。

**当日结论**：榜单、按 `dateRun` 的公开 kernel、精确 V41 页面/Input/源码与 Recent Comments 已刷新。讨论区未见新的组织方规则变更、官方 leak 或 artifact 禁令。V41 P0-b 合规/离线审计条件通过，但唯一数值增量是对运行时 PF branch 命中井追加 sign-aware `0.261 ft`；`0.127=6.566-6.439` 缺少独立 OOF，public-LB 过拟合风险高。完整结论见 `docs/control_audit/2026-07-26/V41_READ_ONLY_AUDIT_AND_LONG_TAIL.md`。按用户停止线，未运行/推送候选、未提交。

**访问状态**：Kaggle CLI 沙箱内首次因 DNS 隔离失败，沙箱外榜单/提交记录/kernel列表全部成功。Chrome 前置检查沙箱内误报未连接；沙箱外原始结果 `chrome: ok (port 9222)` / `proxy: ready`，登录态页面可读。只打开提交对话框读配额后 Cancel。原始榜单：`data/intel/20260726T1050Z/`；精确 V41 下载已归档并核对 SHA。

### 2026-07-26 10:29 UTC ｜ Codex ｜ `[公开]` Kaggle CLI + 登录态页面

| 项 | 值 |
|---|---|
| 队伍数 | 5725 |
| 🥇 金（第 21 名） | 5.8680 |
| 🥈 银（前 5%，第 286 名） | 6.4420 |
| 🥉 **铜（前 10%，第 572 名）** | **6.4770** |
| **我们（6.5590）** | **第 975 名**（榜单账号 `jinzhouli`，7 次提交） |
| `[6.3, 6.7]` 堆叠区 | 1061 队 |
| P0 命中候选 | `prvsiyan/rogii-public-frontier-blend-research-visuals`：页面真实 **Public Score / Best Score `[公开]` 6.439 V41**（不是标题分），Apache-2.0，V41 成功运行 929.2s |
| 候选依赖 | 页面汇总 8 个 Input：7 个外部 Dataset + `AmgedAlfaqih/7-091-public` notebook input；7 个 Dataset 的 `files` 端点全部可读，notebook `status=COMPLETE`；竞赛数据另挂 |
| 候选来源 | 页面未显示 `Copied from private`。V41 抽取代码 SHA-256 `a5b416fd…`，arnav 同规范 SHA `ee93ce4c…`；48 个代码 cell 中 44 个完全相同，arnav 代码行覆盖 99.98%，判定同属 arnav 家族，**无独立 blend 价值** |
| 今日剩余提交 | **4 次**（登录态对话框原文：`You have 4 submissions remaining today. This resets in 14 hours.`） |

**当日结论（后续纠正）**：严格按 `dateRun` 从最新运行向后刷新公开 kernel 列表；扫至 2026-06-20 后，对最新重跑候选做页面复核并命中真实页面分 `<6.48`。依用户“发现即停”指令，立即停止继续扫描旧条目，**未运行候选、未提交、未进入 P1**。该候选不能提供组合多样性，但正确定位是**直接替换底座**，不是仅作为同族情报；详见上方 10:51 UTC 条目。

**访问状态**：`pull` V41 单端点 403；按规则对 `status/output/pull` 各复核一次，`status` 与 `output` 成功，因此记为单端点/版本对象故障，不判整体受阻。登录态页面可读，候选 `.ipynb` 通过官方 Download 获取并只用于 SHA 比对。只打开提交对话框读取配额后点击 Cancel，未发生提交。原始快照：`data/intel/20260726T1017Z/`。

### 2026-07-26 01:25 UTC ｜ Codex ｜ `[自测]` Kaggle CLI + 登录态网页

| 项 | 值 |
|---|---|
| 队伍数 | 5711 |
| 🥇 金（第 21 名） | 5.8990 |
| 🥈 银（前 5%，第 285 名） | 6.4450 |
| 🥉 **铜（前 10%，第 571 名）** | **6.4810** |
| **我们（6.5660）** | **第 946 名**（榜单账号 `jinzhouli`，6 次提交） |
| `[6.3, 6.7]` 堆叠区 | 1036 队 |
| 当前最好公开 notebook | `blacklions/rogii-contact-gated-stratigraphic-alignment`（`[公开]` 登录态页面 `Best Score 6.467 V4`；本账号未重跑） |
| 次优当日公开页面分 | `prvsiyan/rogii-public-frontier-blend-research-visuals`（`[公开]` `6.478 V15`）；`tamerlanomralinov/hahaha-det-agi`（`6.503 V3`） |
| 今日剩余提交 | **5 次**（`[公开]` 登录态提交对话框原文：`You have 5 submissions remaining today. This resets in a day.`） |

**当日结论**：`[公开]` 榜单、按 `dateRun` 排序的公开 kernel 三页与 Recent Comments 讨论区均已刷新。标题不能当成绩：新出现的 `raunakdey07/rogii-ultra-sub-6-rmse` 页面实际 `Best Score 9.472 V7`。讨论区未见新的组织方规则变更、官方 leak 或 artifact legality 结论；“Clarification on AI coding-assistant use”只有参赛者回复，没有组织方确认；最新 “Notebook Threw Exception” 主题暂无回复，属于个案操作问题。

**访问状态**：Kaggle CLI 在沙箱内首次因 DNS 隔离失败，按规则在沙箱外复核后榜单 / 提交记录 / kernel 列表全部成功；Chrome `port 9222` 与本地 proxy 正常，登录态网页可读。只打开提交对话框核实配额，未选择新版本、未提交，随后点击 Cancel。原始快照：`data/intel/20260726T0124Z/`；逐页核验记录：`data/intel/20260726T0124Z/browser_checks.md`。

### 2026-07-25 23:08 UTC ｜ 用户实测 + Codex快照复核 ｜ `[自测·本账号 LB 实测]` + `[公开]` 榜单CSV

| 项 | 值 |
|---|---|
| 队伍数 | 5706 |
| 🥇 金（第 21 名） | 5.8990 |
| 🥈 银（前 5%，第 285 名） | 6.4470 |
| 🥉 **铜（前 10%，第 570 名）** | **6.4830** |
| **我们（6.5660）** | **第 928 名**（`jinzhouli`，6 次提交） |
| control 来源 | `arnavsalkade/rogii-public-6-451-base` 逐cell不动复现；页面`[公开]`6.504，本账号`[自测·本账号 LB 实测]`6.566，版本归属分差`+0.062` |

**更正后结论**：control 将本账号地板从8.001重置到6.566；本账号输出与 arnav 样例逐字节相同（SHA `b192d3f3…`），且同代码同环境流水线确定，因此不能把页面6.504与本账号6.566的`+0.062`分差称为PF重播种漂移。6.566是本账号所跑代码版本的分数；页面6.504较可能属于另一版本。重跑同一代码不会改善。该排名/奖牌线是23:08Z时点快照，后续已由上方新条目更新，不用于冒充当前值。

**访问状态**：Codex已直接读取并复算原始榜单CSV；队伍数、奖牌线和账号行均吻合。原始快照：`data/intel/20260725T2308Z/`。

### 2026-07-25 12:06 UTC ｜ Codex ｜ `[自测]` Kaggle CLI + 登录态网页

| 项 | 值 |
|---|---|
| 队伍数 | 5679 |
| 🥇 金（第 21 名） | 5.899 |
| 🥈 银（前 5%，第 283 名） | 6.453 |
| 🥉 **铜（前 10%，第 567 名）** | **6.492** |
| **我们（8.001）** | **第 2592 名** |
| `[6.3, 6.7]` 堆叠区 | 948 队 |
| 当前最好公开 notebook | `leonidzaporozhets/new-strategy-score-6-213`（`[公开]` 当日 `dateRun` 列表；标题标称 6.213，本账号未重跑） |
| 我们已用提交 | 5 次（CLI 历史记录）；**今日剩余 5 次**（`[公开]` 登录态提交对话框原文：`You have 5 submissions remaining today. This resets in 12 hours.`） |

**当日结论**：`[公开]` 榜单、按 `dateRun` 排序的公开 kernel 列表与 Recent Comments 讨论区均已刷新。近期列表未见新的官方规则变更或已获官方确认的 leak / artifact legality 结论；公开标题分数仅作候选情报，不冒充本账号实测。

**访问状态**：Kaggle CLI 正常；`web-access` 沙箱内首次报告 `chrome: not connected`，沙箱外只读复核为 `chrome: ok (port 9222)` / `proxy: ready`，登录态页面可读。只打开提交对话框核实配额，未选择新版本、未提交，随后点击 Cancel 并关闭本次后台标签。原始快照：`data/intel/20260725T1206Z/`。

### 2026-07-25 07:29 UTC ｜ Codex ｜ `[自测]` Kaggle CLI 直拉

| 项 | 值 |
|---|---|
| 队伍数 | 5664 |
| 🥇 金（第 21 名） | 5.864 |
| 🥈 银（前 5%，第 283 名） | 6.454 |
| 🥉 **铜（前 10%，第 566 名）** | **6.495** |
| **我们（8.001）** | **第 2578 名** |
| `[6.3, 6.7]` 堆叠区 | 926 队 |
| 当前最好公开 notebook | `leonidzaporozhets/new-strategy-score-6-213`（标题标称 6.213；本账号未重跑） |
| 我们已用提交 | 5 次（历史记录完整拉取）；今日剩余次数：CLI 不提供该字段，未确认 |

**当日结论**：`[公开]` 榜单与按 `dateRun` 排序的公开 kernel 列表已刷新；公开标题分数只作为候选情报，不作为本账号实测分。

**访问状态**：榜单 / 提交记录 / kernel 列表 CLI 正常。首次 `web-access` 沙箱探测误报 `chrome: not connected`；只读端口诊断确认 Chrome 正在 `127.0.0.1:9222` 监听，非沙箱复核为 `chrome: ok` / `proxy: ready`。随后已按 Recent Comments 扫描讨论区：未见新的官方规则变更或公开 artifact legality 结论；4 天前商业付费外部数据 clarification 仍为 0 回复，不能外推。T1 拉取 `fleongg/rogii-codex-public-6-40-guard` 两次均返回 `403`，登录态页面显示 `We can't find that page.`，按失效候选淘汰。原始快照：`data/intel/20260725T0729Z/`。

### 2026-07-25 05:18 UTC ｜ Claude ｜ `[自测]` Kaggle CLI 直拉

| 项 | 值 |
|---|---|
| 队伍数 | 5660 |
| 🥇 金（第 21 名） | 5.864 |
| 🥈 银（前 5%，第 283 名） | 6.455 |
| 🥉 **铜（前 10%，第 566 名）** | **6.497** |
| 榜首 | 4.859 |
| **我们（8.001）** | **第 2574 名** |
| `[6.4, 6.6]` 堆叠区 | **733 队** |
| `[7.1, 7.3]` 上一代堆叠区 | 533 队 |
| 当前最好公开 notebook | `leonidzaporozhets/new-strategy-score-6-213` (**6.213**，挂 7 个 artifact dataset，依赖重) |
| 其他公开前沿 | `pi500phys/rogii-public-6-40-guard-repro` (6.40)、`fleongg/rogii-codex-public-6-40-guard` (6.40)、`arnavsalkade/rogii-public-6-451-base` (6.451)、`my0705/...-6-520` (6.520) |
| 我们已用提交 | 5 次（carry 15.883 / align 16.674 / PF 9.547 / gate2 8.963 / gate3 **8.001**） |

**当日结论**：`docs/reference_kernels/` 里研读的 7.09/7.156/7.295 全是 6 月版本，已落后一代。旧地图作废，见 `docs/06_third_party_review_and_plan.md`。

**访问状态**：Kaggle CLI 正常（账号 jinzhouli）。⚠️ Codex 侧因 **Chrome 未开启 remote debugging**，无法用用户登录态独立核验讨论区 —— 已记录，需用户处理后才能核实"讨论区规则/legality"这一项。

---

<!-- 新条目模板，复制到"日志"最上面：
### YYYY-MM-DD HH:MM UTC ｜ 谁 ｜ 来源
| 队伍数 | 铜线 | 我们的分/名次 | 最好公开分数(ref) | 今日剩余提交 |
结论：
访问状态：
-->
