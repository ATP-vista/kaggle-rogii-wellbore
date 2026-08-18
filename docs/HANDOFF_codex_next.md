# 交接 → Codex：下一轮（提交 GBM + gate3 破墙）

> 背景：gate2 残差 GBM 已达 本地 9.53/held-out 8.92（PF 基线 10.74），预期线上 ~8。Claude 审核无泄漏，决定**提交**。
> 当前最好线上 = PF v1 9.547；公开墙 7.15；铜牌线 6.54。校准：线上≈本地−1.2。
> 分工不变：Codex 实现，Claude 审核+提交。**别改 particle_filter.py 的核心**（reference_core 就是提交用的）。

## 任务 1（最高优先）：构建 gate2 提交 Notebook（GBM 残差）
目的：让 Claude 提交，确认线上分并重新校准。
- 方案（推荐 A）：**把 5 个 booster (`models/gate2_lgb_full_fold*.txt`) 作为 Kaggle 私有 dataset 上传**并挂到 notebook；notebook 内联 `residual_gbm.py` 的 `build_well_features/predict_model_ensemble/residual_to_tvt` + `particle_filter.py`，对**测试井**跑 PF(reference_core,8seeds)→建特征→5 折模型平均预测残差→`residual_to_tvt`(tau=85)→`submission.csv`。
  - 备选 B：notebook 内**重训** GBM（需在关网环境对 773 训练井算 PF 特征，约 15-25 分钟，总时 ≤9h 可行；更自包含但慢）。你判断哪个稳。
- 硬约束：关网、≤9h、输出 `submission.csv`(id,tvt)、id 用输入行序、单井 try/except 兜底 carry、无 NaN。
- 复用 `notebooks/build_notebook.py` 的模式加 `METHOD="gate2"` 分支。**只产出 ipynb + 说明用了哪个方案/挂了哪个 dataset，交 Claude 审核后提交，别自己提交。**
- 自检：本地用 3 样例测试井跑通、行数/ID 与 sample 一致、无兜底井。

## 任务 2（gate3 破墙杠杆，按序做，各自验证增量）
目标：本地从 ~9.5 压向 <8（线上逼近/突破墙 7.15→铜牌 6.54）。每项用 `validate_gate2.py`/`validate_pf.py` 口径、≥150 井、A/B 分组验证，**增量为正才留**。

### G3.1 逐井 selector（公开方案的关键，预期最大头）
- 公开 7.15 方法靠**逐井选择**生成器/权重。做法：**可见脚跟段自校验**——把已知段末端 hold 出一小段，对每个候选(PF、GBM、U投影、不同blend权重)算该井 holdout RMSE，逐井选最优或据此定 blend 权重。
- 也可按井特征(n_eval、Z-span、PF 置信度 pf_effective_seeds/entropy)分箱选策略。
- 产出 `src/selector.py`；验证逐井选择 vs 全局固定的增量。

### G3.2 邻井"偏置不变"先验（Claude 设计，详见 docs/05_gate3_research.md）
> ⚠️ **G3.1 selector 已搁置**：held-out 仅 +0.076 且 CI 跨零（GBM 已吃 PF 置信度特征、隐式做了逐井加权，selector 无新增信息）。**教训：能上分的必须是 GBM 还不知道的信息 → 邻井地质结构是唯一未开发的新信号。G3.2 现在是最高优先。**

**核心做法：把邻井信息做成 GBM 特征（不是独立预测、不是 blend）。必须偏置不变，避开每井 TVT 基准偏移。**
产出 `src/neighbors.py`：KDTree over 训练井(X,Y)点(下采样)，**留一井法**(target 自身点剔除；测试时邻居=训练井合法)。对目标井每个评测点 i：
1. **邻井预测 TVT（偏置不变，最关键）**：设 PS 锚点 (X_ps,Y_ps,Z_ps)。用 k-NN 训练井的 U=TVT+Z 做 IDW 得 `U_nb(X_i,Y_i)` 与 `U_nb(X_ps,Y_ps)`；**U 漂移** `dU = U_nb(X_i,Y_i) − U_nb(X_ps,Y_ps)`（同一邻井面作差 → 绝对基准抵消，偏移不变）。则邻井 TVT 预测 `nb_tvt_i = baseline + dU − (Z_i − Z_ps)`。喂 GBM 特征：`nb_tvt_i`、`nb_delta = nb_tvt_i − baseline`、`nb_pf_diff = nb_tvt_i − pf_tvt`。
2. **邻井倾角** `nb_dip = median_kNN(dU/dMD)` → GBM 特征（偏移不变）。
3. **邻井漂移范围**（相对锚点）`nb_dU_min/max` → GBM 特征 + 备用 PF `neighbors` 软约束。
- **先只把这些加进 residual GBM 特征集重训**（最简、最可能上分），用 validate_gate2/held-out 验证增量；有正增益且 A/B 同向再考虑喂 PF。
- 泄漏红线：邻居库只含**训练井**、剔除 target 自身；neighbors 特征进 assert_no_leakage 白名单审查；GroupKFold 仍按井。

> **执行结果（Codex，2026-07-25）**：✅ GBM 分支通过。严格按折建邻井库
> （验证井完全不入库），773 井 OOF 在固定 150 井上从 9.5341 降至
> **8.5582**；A/B 分别改善 +0.6799/+1.3422，按井 bootstrap 95% CI
> `[+0.1378,+1.9581]`。直接邻井预测为 20.2642，禁止独立使用/blend。
> 代码与完整口径见 `src/neighbors.py`、`src/validate_neighbors.py` 和
> `docs/02_experiments.md`；5 个折安全模型已保存，尚未接入提交 Notebook。

### G3.3 GBM 增强（若 G3.1/3.2 后仍有空间）
- 把 U 投影后的 PF 也作为特征；加 CatBoost 与 LGBM 平均；轻调超参。**别过拟合小样本波动**（A/B 一致才算数）。

## 验收 & 纪律
- 每项：本地增量为正、A/B 同向、无泄漏(assert_no_leakage 覆盖新特征)、可复现。
- 负结果照记 docs/02。selector 里若用"可见脚跟段"，注意别把 hold 段泄漏进训练。
