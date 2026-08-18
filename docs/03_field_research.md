# 03 · 情报侦察：论坛 + 公开方案（2026-07-24）

来源：Kaggle Discussion（按热度）+ NVIDIA 生成的 top-kernel 拆解报告 + GM hengck23 方法帖。

## 公开方案分数版图（RMSE，越低越好）
| 公开 Notebook | 作者 | 方法 | 最佳公开分 |
|---|---|---|---|
| Public Score [LB 7.159] | degnonguidi | (公开参考法) | **7.159** |
| LB7295 Public Rebuild | bernubritz | 公开参考法重建 | **7.153** (fork v1) |
| Dual-Pipeline Blend | pixiux | 双管道混合 | 7.519 |
| Self-Verifying | lightningv08 | pixiux fork + 自校验混合 | 7.470 |
| Target-Free TVT Geosteering | pilkwang | 地质导向，42版迭代 | 7.501 |
| "Ridge" | ravaghi | **粒子滤波集成 + Ridge 混合** | 7.946 |
| DWT-based | nihilisticneuralnet | 动态时间规整 | 9.251 |
| XGB Starter | **cdeotte(GM)** | 残差XGB over 最后已知TVT | 14.336 |
| 公开榜首(参考) | — | 更强的粒子滤波 | ~5.2 |

**我们现在**：carry-forward = 15.88 ≈ cdeotte starter 水平（不算落后！只是还在起跑线）。

## 🔑 决定性洞察
1. **纯表格模型(XGB/LGBM)撞墙 ~14**。想上分不能只靠 tabular。→ 放弃"纯 LightGBM"原计划。
2. **cdeotte 最大廉价胜招**：`baseline = 最后已知 TVT(carry)`，**只建模残差**（19→14.3）。→ carry 是正确基线，我们方向对。
3. **主流上分方法 = 粒子滤波(Particle Filter, 序贯蒙特卡洛)** 做地质导向。ravaghi/pixiux/榜首都是 PF。典型参数：n_particles≈600、n_seeds≈150、多 pipeline blend(0.3/0.7)。
4. **hengck23(GM) 点破反问题本质**：
   - "GR 拟合好 ≠ TVT 对，这是**反问题**，多解。"
   - **"在 TVT 空间用数据学到的先验优化，不要最小化 GR RMSE。"** ← 我们 align v1 失败的根因：我在最小化 GR 误差。
   - 用 **(md,z) 线性拟合 + tvt_input 初始化**，再平滑。
   - **邻井(offset)约束 TVT 范围**（"neighbour tells you the range of horizontal tvt"）。
   - 只有 **69 个 unique typewell**（773 井共享）→ 可池化建更稳的 typewell 模型。
5. **匹配用 NCC(归一化互相关) 而非原始 GR 差**：幅度不变、只比形状；滑窗 NCC>0.85(30m窗) = 高置信锚点。DTW 要加 Sakoe-Chiba 带 + Subsequence(自由边界)。
6. **分数随机抖动 ±0.4 RMSE**（PF 随机性）→ 固定/管理种子；选版本按"已验证分数"而非"最新"。

## 奖牌几何
- 公开方案墙 ≈ 7.15（大量人 fork 挤此）。**铜牌线 ≈ 6.54 在墙之下** → 光 fork 公开方案≠铜牌，必须**在其上再改进**（更好的 PF / 邻井 / blend）。
- 榜首 5.2 用更强 PF。金牌不现实；**铜牌 = 复现公开 PF(~7.15) + 真实改进压到 <6.5**。

## 修正后的铜牌路线
1. **核心方法换成粒子滤波地质导向**（不是纯 tabular）。状态=TVT(+dip)，观测=NCC(水平GR vs typewell+邻井GR)，运动=平滑 dip 演化，锚定最后已知TVT，**在 TVT 空间正则化到数据先验**。
2. **残差框架**：预测 = carry 基线 + 修正。
3. **邻井先验**：用 X,Y 建近邻索引，约束 TVT 范围/dip。
4. **多 seed 集成 + blend**。
5. 本地 pooled-RMSE 验证台已校准可信（本地≈线上+1.5），先本地过 carry 再提交。

## 相关文献线索（次优先，精准查）
- LWD 电磁测井实时正演与反演（horizontal wells）。
- 测井曲线自动对比：DTW / 子序列DTW / NCC。
- 序贯蒙特卡洛 / 粒子滤波做地质导向 (geosteering)。
