# 交接 → Codex：gate 2（PF 核心 → 逼近公开墙 7.15）

> 前置：gate 1 已完成，PF v1 线上 **9.547**（本地~10.3）。目标 gate2：本地 pooled **<9**（对应线上~7.5-8，逼近公开墙）。
> 必读：`docs/04_public_method_deepdive.md`（源码级配方）、`docs/02_experiments.md`(校准:线上比本地好~1-1.5ft)、`docs/reference_kernels/`(公开源码)。
> 纪律不变：只用推理可得列(MD,X,Y,Z,GR,TVT_input+typewell TVT,GR)；**按井 GroupKFold**；pooled-RMSE；≥150井+held-out；固定 seed 可复现；不改 Claude 正在动的文件(见分工);实验记 docs/02。

## 任务（按优先级，逐项验证增量收益）
### G2.1 残差 GBM 分支（预期最大收益）★
- **baseline = carry**（最后已知 TVT）。**target = TVT − baseline**（只学残差；cdeotte 证实这是关键框架）。
- 特征（**仅推理可得**）：离 PS 的 ΔMD、归一化 MD；GR 窗口统计(均值/std/梯度/分位, 多尺度窗)；局部 dZ/dMD、d(GR)/dMD；PS 前倾角(dU/dMD)；PF v1 预测值本身 + PF 的 log-lik(作为置信度特征)；typewell 统计(GR 均值/范围/TVT 跨度)；X,Y。
- 模型：LightGBM(+可选 CatBoost)，**GroupKFold(按井, n=5)**，early stopping。OOF 预测评估。
- 输出：`src/residual_gbm.py`，函数产出每点残差修正；与 PF 融合见 G2.4。
- ⚠️ 训练用 773 井全量；严禁把 TVT/地层列当特征。warm-up：PS 后前 ~85ft 对修正做阻尼(tau≈85)，避免起步跳变。

### G2.2 U=TVT+Z 稳健多项式投影去噪
- 对 PF/blend 轨迹的 `U=TVT+Z` vs 归一化 MD 做 deg5 稳健多项式(迭代降权离群)，`T_proj=(1-λ)T+λ(Û-Z)`, λ≈0.75(调)。放 `src/postprocess.py`。逐井验证是否降 pooled。

### G2.3 更多 seed
- PF 集成 n_seeds 8→32→(64/128)，看 pooled 边际收益与耗时权衡(线上≤9h)。log-lik 加权已就位。

### G2.4 Blend
- `T_final = w·T_PF_proj + (1-w)·T_residualGBM`，w 用 held-out 井调(参考公开 w_sub1≈0.6 给 learned)。记录 blend 前后 pooled。

## 交付
1. `src/residual_gbm.py`、`src/postprocess.py`；在 `src/validate_pf.py` 加 blend 评估分支(或新 `validate_gate2.py`)。
2. 每个子项(G2.1~2.4)在 docs/02 记一行：本地 pooled 增量 + 结论。
3. 若本地稳定 <9，用 `notebooks/build_notebook.py` 加 `METHOD="gate2"` 分支生成自包含 notebook(内联所需 src + **训练好的 GBM 要么 notebook 内快训、要么存 artifact**；注意 notebook 关网、≤9h)。**只产出 ipynb 交 Claude 审核，不提交**。
4. ⚠️ notebook 内若需训练 GBM：确认在关网环境能跑通(数据来自 /kaggle/input/competitions/...；训练集 773 井都在)。

## 验收
- 本地 pooled(≥150井,含held-out) 相对 PF v1(~10.3) **明显下降，力争 <9**；每组件增量为正才保留。
- 无泄漏(检查特征列)、可复现、GroupKFold 无同井穿越。
- 负结果照记。

## 分工边界（避免与 Claude 冲突）
- **Claude 在做**：`particle_filter.py` 里的 NCC 观测 + 邻井先验(gate3 用，钩子已在)。**Codex 勿动 particle_filter.py 的这两块**；如需调用 PF，`from particle_filter import predict_well_pf_ensemble` 即可。
- Codex 专注 residual_gbm/postprocess/blend/notebook。
