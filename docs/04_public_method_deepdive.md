# 04 · 公开方案深研（源码级，2026-07-24）

拉取并精读了 6 个头部公开 notebook 源码（`kaggle kernels pull`）。**结论：所有头部方案是同源 fork，核心配方一致**，都挤在 7.1–7.5；依赖 `koolbox`(自定义包)+`ravaghi/...artifacts`(预计算)，但**核心 PF 自包含，可自建**。

## 🔑 头部方案的统一核心配方（→ ~7.15）
### 1. 粒子滤波，追踪 U = TVT + Z（不是 TVT！）★最关键★
因 corr(TVT,Z)≈−0.999 → `U=TVT+Z` 近似常数(地层基准面)、极光滑。PF 对 U 建模，再用**已知 Z** 反推 `TVT=U−Z`。这破解了纯几何/纯 GR 都失败的困境。
参考实现要点（bernubritz `run_particle_filter`，n_particles≈500）：
```
状态: pos(=tvt+z), rate(=dU/dMD)
初始: ls=last_tvt+last_Z; pos~ls+4.5·N(0,1); rate=ir+0.01·N(0,1)
      ir=median((dtvt+dz)/dmd) 取已知段末30点   # = dU/dMD 初始漂移
每步(dm=ΔMD): rate=0.998·rate+0.002·N;  pos+=rate·dm+0.005·N
      tvt_p=clip(pos−z, tw_tvt0−100, tw_tvt1+100); pos=tvt_p+z
观测: eg=interp(tvt_p, tw_tvt, tw_gr); d=(gr−eg)/gs
      gs=clip(std(known_gr − typewell_gr@known), 10, 60)
      lk=exp(−0.5·min(d²,600)); w*=lk; 归一
重采样(n_eff<0.5N): systematic + jitter(pos+0.1N, rate+0.001N)
估计: res[i]=Σ w·(pos−z);  同时累计 log_lik=Σ log(mean lk)
GR 缺口先 interpolate 再跟踪
```
### 2. 对数似然加权的多 seed 集成（稳住随机性）
`run_pf_lik_ensemble`：跑 n_seeds(128) 条 PF，按各自 log_lik softmax 加权：`w=exp((lik−max)/scale)`，scale≈5。分数抖动 ±0.4 靠这个压平。
### 3. U 的稳健多项式去噪投影
`U=tvt+z−anchor` vs 归一化 MD 做 deg5 稳健多项式拟合(迭代降权离群)，`T_proj=(1−λ)T+λ(Û−Z)`, λ≈0.75。
### 4. 学习型残差分支 + blend
LGBM/CatBoost/Ridge 预测**残差**(target=TVT−baseline)，按井 GroupKFold。blend: `w_sub1≈0.60`·learned +(1−)·PF；PS 后 warm-up 阻尼 tau≈85ft。
### 5. 逐井 selector / 自校验
按井特征(n_eval、Z-span 分箱)选 PF 变体(scale/beam/hold)；pilkwang 用**可见脚跟段留出 RMSE** 逐井选最优生成器（self-verification）。

## 🧭 pilkwang Working Note 额外招法
- **Heel 标定**: 脚跟段拟合 (α,β) 把水平 GR 映射到 typewell 尺度，再做 datum 扫描。
- **datum 扫描**: 对候选整体位移 Δ，`J(Δ)=mean clip((G̃−G_tw(T+Δ))/s,−6,6)²`，稳健。
- **双峰对冲**: 扫描有两个极小时不硬选，按 `p_eff=τ·p_scan+(1−τ)·0.5` 取两分支后验均值（应对反问题多解）。
- **Guarded contact 重建**: 用地层接触 `T_contact=T_c^tw−(Z−C)+b_c`，仅当可见脚跟 RMSE<1ft 才接受（自校验门控）。注：用到地层列，测试无 → 只能借训练井建偏置/邻井迁移。

## 🎯 冲铜牌的改进杠杆（beat the ~7.15 wall → <6.54）
大家都 fork 同一套 → 想拿牌必须比公开方案更好。可下手处（按预期性价比）：
1. **PF 观测升级**：把点式高斯换/加 **窗口 NCC(形状、幅度不变)**；或学习型发射模型。
2. **邻井(offset) 强先验**：用 X,Y KDTree 找近邻**训练井**，用其 U=tvt+z 轨迹约束 PF 漂移/范围(hengck23 强调；只有 69 unique typewell 可池化)。
3. **更强残差 GBM**：更多特征(GR窗口统计、NCC滞后、几何、dip、邻井)、干净 GroupKFold。
4. **双峰对冲 + 逐井自校验**选择（pilkwang），提鲁棒性。
5. **多样化 blend**：几条真正不同的 pipeline 融合，非同源微调。
6. **种子/版本管理**：多 seed 平均，最终 2 提交按已验证分数选。

## 我们的执行分工
- **Codex**（按升级版 HANDOFF）：先把 #1 核心 PF(追踪 U=tvt+z)+#2 集成 搭出来，本地冲 <10；再加 #3 残差分支 blend。
- **Claude**：设计 #观测NCC/#邻井先验/#对冲，审核、blend、管控提交、迭代打榜。
