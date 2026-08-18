# Seed 集成底座可行性判断（只读，不实现）

日期：2026-07-26  
范围：arnav / V41 同源公开引擎；仅讨论降方差，不把 seed 当作抢分超参数。  
结论：**技术上可做，但预期收益小、估计置信度低；当前不应优先于已经过门槛的长尾检测后续。**

## 可改 seed 位

1. `run_particle_filter(..., seed=42)` 的默认 `42`：当前主调用都显式传入
   `seed=s`，所以只改默认值**不会改变输出**。
2. submission selector 的 `for s in range(n_seeds)`：当前实际集合是
   `0..127`，需新增 `seed_base` 后改为 `seed_base+s`，才能得到独立的
   `128..255`、`256..383` 两组。
3. notebook 后段 Numba lik-PF 已有 `seed_base=0` 参数，改成 128/256 即可；
   `CFG.PF_SEEDS=128` 和 `SELECTOR_PF_SEEDS=128` 是集合大小，不是随机起点。
4. CatBoost `random_seed=7,123`、LightGBM `seed/random_state=123,0,29`、
   Ridge `random_state=42`：有公开 artifact 时代码直接加载 `trainer.pkl` / 
   `lgb*.pkl`，构造器参数不执行。只改这些数字对当前推理**零影响**；要生效必须
   重训并重新提供 pickle，成本与风险都不是“轻量 seed 集成”。

## 预训练 pickle 复用

- 只平移 PF seed 集合时，pickle 文件仍可机械加载，不会触发重训，故复用路径
  不失效。
- 但后段预训练 LGBM 的输入包含 lik-PF 派生特征；换 `seed_base` 会轻微改变这些
  特征，而模型是在原 `seed_base=0` 分布上训练的。因此“能加载”不等于“校准仍
  完全成立”。三次完整推理后平均可降低这一扰动，但必须视为待验证假设。
- 若试图改 CatBoost/LightGBM 的训练 seed，现有 pickle 会让改动无效；删除/绕过
  pickle 后成本会翻到完整重训，且不再是本报告建议的方案。

## 三次独立 PF 抽样平均的量级

在权威 593 开发井、500 particles、seed `0..127` 的推理期分歧上，用
`pointwise weighted variance / effective seed count` 近似单次128-seed加权均值的
残余蒙特卡洛方差。以主 selector 的 scale 8 计：

- 估计单次 PF 均值残余方差：`1.1611 ft²`；
- 若三组128 seeds 独立且噪声无偏，平均三次相对单次可减少约 `2/3` 该方差；
- 在 RMSE 6.566 一阶线性化下，纯 PF 的预估改善约 `0.0589 ft`；
- 再按 selector 在主要融合中的约0.70权重折算，预估 final-stack 改善约
  **`0.0289 ft`**。

scale 5/12 的同口径折算约 `0.0369/0.0309 ft`；scale 3 为 `0.0560 ft`，但
有效 seed 数最低、受少数多模态井影响最大，不应用作中心估计。

这不是 OOF 实测增益。历史固定150井 seed sweep 中，8→32 seeds 的 PF/投影 RMSE
反而变差，说明“更多 seeds = 更准”没有经验保证；上面的 `0.029 ft` 只是在独立、
无偏蒙特卡洛噪声假设下的方差上界式估计。

## 风险、置信度与反证条件

- V41 的 DYNQ0261 依赖 PF branch 的方向与 applied 判定；换 seed 集合可能离散地
  改变命中井，不再是平滑降方差。若未来实施，优先在干净 arnav control 上测，
  不把 DYN 层的跳变混进 seed 方差。
- 三组 PF 会把动态 PF 计算近似放大三倍；公开三井运行约 809–1007 秒不能证明
  隐藏评测仍小于9小时，实施前必须做离线全规模 runtime gate。
- 置信度：**低（0.35）**。可行性高，正增益量级的可信度低。
- 反证条件：用三组互不重叠 seed_base 在冻结的同口径 OOF 上，逐行平均相对单组
  没有正增益；或增益小于0.01 ft；或 pickle 特征漂移导致某一单组明显恶化；或
  端到端 runtime 超9小时。任一成立即否决。

限定语：**这是降方差用途，符合手册对 seeds 的限定，不是拿 seed 抢分。**
