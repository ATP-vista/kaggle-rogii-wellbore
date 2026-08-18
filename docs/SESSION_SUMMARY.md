# SESSION 1 总结 / 新 session 接手入口（2026-07-25）

> 🚨 **先读 `docs/06_third_party_review_and_plan.md`（Claude 第三方复盘，2026-07-25）再读本文。**
> 本文第 9 行"公开墙 ~7.15"、第 33 行"公开最好 7.09 / 铜牌大概率够不到"**已被证实为过期情报**：
> 公开 notebook 前沿实际是 **6.21–6.45**，铜牌线 **6.497**，本文据此得出的战略结论需按 06 号文档修正。

> 新 session 先读：本文件 → `AGENTS.md` → `docs/progress.md`（逐步流水账）→ `docs/02_experiments.md`（实验细节）。
> 分工：**Claude 出想法/设计/审核/管控 Kaggle 提交；Codex 具体实现**。用户协调 Codex 轮次并转达结果。

## 🏁 当前战绩（best）
- **公开榜 best = gate3 8.001，第 ~2506/5580（前 45%）**。
- 轨迹：carry 15.883(前82%) → PF v1 9.547(54%) → gate2 8.963(51%) → **gate3 8.001(45%)**。
- 榜首 4.86｜中位 8.82｜公开墙 ~7.15(前26%)｜🥉铜牌 6.54(前10%)。
- **截止：2026-08-05（最终提交）**；每天 5 次提交，最终选 2。

## 🧠 方法（当前最好 = gate3）
`submission TVT = carry(最后已知TVT) + 残差`，残差由 **PF + 残差GBM(含邻井特征)** 给出：
1. **PF 追踪 U=TVT+Z**（近常数,再减已知Z反推TVT）,500粒子×8seeds,log-lik加权集成 → `src/particle_filter.py`(reference_core)。
2. **残差 LGBM**：76 个推理安全特征(几何/GR窗口/PF诊断/typewell统计),5折按井GroupKFold,warmup tau=85 → `src/residual_gbm.py`。
3. **+6 个偏置不变邻井特征**：同一邻井内 `U(X,Y)-U(PS)` 作差(抵消每井基准)再跨井IDW → `src/neighbors.py`。gate3 就是 gate2+这6特征。
- 提交 notebook 由 `notebooks/build_notebook.py`(METHOD=carry/align/pf/gate2/gate3)生成；每折用对应训练井库(测试时从竞赛train/建)。
- 模型 dataset：`jinzhouli/rogii-gate2-lgb-models`、`jinzhouli/rogii-gate3-neighbors-models`(私有,已上传)。

## ✅ 已验证有效 / ❌ 已排除（别重试）
- ✅ U=TVT+Z 参数化(破局点)、PF、残差GBM、偏置不变邻井特征。
- ❌ 几何外推(崩)；手调GR-DP对齐(线上更差)；NCC观测(反问题多解,有害)；naive绝对邻井U(每井基准偏移)；逐井selector(GBM已隐式做,不显著)；32seeds(变差)；naive blend。
- ⚠️ **邻井特征脆弱(P2空间CV)**:随机CV高估其泛化;100空间块下邻井反而害(G3.2 12.76>gate2 11.24)。真实测试井介于两者→线上净收益+0.96但被折损0.42。**邻井线基本榨尽。**

## 📐 关键校准（估线上用）
- gate2: held-out 8.92 → 线上 8.96（吻合）。
- gate3: held-out 7.58 → 线上 8.00（**折损+0.42**,因邻井空间过拟合）。
- **规律：含邻井的方案按 held-out + ~0.4 保守估线上；纯PF/GBM held-out≈线上。**

## 🎯 诚实定位（session 1 结束时）
- **gate3 8.001(前45%)≈当前方法天花板。** 铜牌(差1.46ft)本 approach **大概率够不到**。
- 剩余增量杠杆(收益小/不确定)：G3.3(CatBoost+LGBM平均/U投影入特征/轻调参)、邻井dip/range喂PF、多pipeline blend、收官选2提交。乐观全加起来或许再挤 0.1-0.4,不足以到墙(7.15)。
- **要真正冲墙/铜牌需换更强方法**：复现公开头部完整栈(PF+selector+blend+128seed,公开最好7.09)、或全新geosteering(头部4.86用更强粒子滤波/物理反演)。这是下一个大方向,非增量。

## ▶️ 新 session 可选起点
1. **收官稳一手**：跑 G3.3(CatBoost/U投影入特征)拿最后一点增量,收官选2提交(建议1个best-heldout gate3 + 1个稳健gate2对冲私榜),整理(可选)Working Note。
2. **搏墙/铜牌**：投入复现公开头部完整栈或全新方法(工作量大,不保证)。参考 `docs/reference_kernels/`(6个公开notebook源码)+`docs/04_public_method_deepdive.md`。
- 提交流程/防御模板见 `notebooks/build_notebook.py`(id硬校验/兜底/无泄漏)；本地验证台 `src/validate_pf.py`、`validate_gate2.py`、`validate_neighbors.py`、`spatial_cv.py`。

## 🗂️ 工作区地图
- `AGENTS.md` 背景｜`docs/01..05` 各阶段文档｜`docs/HANDOFF_codex_*.md` 历次交接｜`docs/reference_kernels/` 公开源码
- `src/` 模型与验证台｜`models/` 训练好的booster｜`data/raw/` 竞赛数据｜`data/processed/` 特征缓存与结果JSON｜`notebooks/` 提交notebook
