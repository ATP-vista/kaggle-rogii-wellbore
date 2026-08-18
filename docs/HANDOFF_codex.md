# 交接文档 → Codex：实现「粒子滤波地质导向」模型

> 作者：Claude（负责策略/情报/改进/提交）。执行：Codex。
> **动手前必读**：`AGENTS.md`、`docs/01_eda_findings.md`、`docs/02_experiments.md`、`docs/03_field_research.md`、**`docs/04_public_method_deepdive.md`（源码级配方，本 HANDOFF 的第3节即其精炼，务必对照）**。
>
> ⚠️ **2026-07-24 重大更新**：经公开方案源码深研，核心方法已明确——**粒子滤波追踪 `U=TVT+Z`（不是 TVT）**。若你已按旧版(追踪 TVT)开工，请改为追踪 U。详见下方第3节与 docs/04。
> 环境：工作区内 `.venv`（`source .venv/bin/activate`），数据在 `data/raw/`。

## 0. 一句话任务
新建 `src/particle_filter.py`，实现**粒子滤波(PF)地质导向**预测评测区 TVT，接口与 `src/gr_align.py::predict_well` 一致（**按输入行序返回 TVT 数组**），用 `src/validate.py` 的 pooled-RMSE 评估。**目标：核心 PF 本地 <11（carry 是 17）；加残差分支后 <9**。（校准：本地≈线上+1.5）

## 1. 为什么是 PF（背景，别走弯路）
- 论坛拆解：**头部方案几乎都是粒子滤波**（ravaghi/pixiux/榜首）；纯表格 XGB 撞墙 ~14。
- GM hengck23 点破：这是**反问题**——"GR 拟合好 ≠ TVT 对，多解"。**必须在 TVT 空间用数据先验正则化，不要去最小化 GR 误差**（Claude 的 align v1 就是最小化 GR 误差，线上 16.7 反而比 carry 15.9 差）。
- 已知物理量级（见 01）：水平段 `|dTVT/dMD|` 中位 ~0.015、90分位 ~0.03、上限 ~0.06 ft/ft；评测区 TVT 跨度中位 ~27ft。GR ~28% NaN。水平GR 与 typewell(对应TVT)GR 相关 ~0.83。

## 2. 只能用的列（测试集约束，务必遵守）
水平井：`MD, X, Y, Z, GR, TVT_input`；typewell：`TVT, GR, Geology`。
**训练专属、禁止当特征**：`TVT`(仅做验证真值)、地层深度列 `ANCC/ASTNU/ASTNL/EGFDU/EGFDL/BUDA`。

## 3. 算法规格（粒子滤波，追踪 U=TVT+Z）★核心★
**关键**：不要追踪 TVT，追踪 **`U=TVT+Z`（地层基准面）**。因 corr(TVT,Z)≈−0.999，U 近似常数、极光滑；PF 对 U 建模，再用**已知 Z** 反推 `TVT=U−Z`。这是头部方案统一采用的破局点（详见 docs/04）。

处理评测区（`TVT_input` NaN 段）按 MD 递增逐点滤波，锚点=PS(最后已知点)。
**参考实现（bernubritz `run_particle_filter`，可直接照此搭 `predict_well_pf`，N≈500）**：
```
tw 按 TVT 排序; tw_gr 填均值。kn=已知段, ev=评测段
last_tvt,last_Z,last_MD = kn 末行
gs = clip(std(kn_GR − typewell_GR@kn_TVT), 10, 60)            # GR 噪声尺度
ir = median((dtvt+dz)/dmd) 于 kn 末30点(dmd>0)                # 初始 dU/dMD
pos  = (last_tvt+last_Z) + 4.5*randn(N)                        # 追踪 U=tvt+z
rate = ir + 0.01*randn(N);  w = 1/N
gr_v = hw.GR.interpolate(both).fillna(tw_gr.mean())[ev]        # 先补 GR 缺口
for i in ev(按MD):
    dm = max(MD_i-prev_MD, 1.0)
    rate = 0.998*rate + 0.002*randn(N)                         # 动量+过程噪声
    pos  = pos + rate*dm + 0.005*randn(N)
    tvt_p= clip(pos - Z_i, tw_tvt[0]-100, tw_tvt[-1]+100); pos = tvt_p + Z_i
    eg   = interp(tvt_p, tw_tvt, tw_gr)                        # 观测: typewell GR@候选tvt
    d    = (gr_v[i]-eg)/gs;  lk = exp(-0.5*min(d²,600)); w*=lk; 归一
    log_lik += log(mean(w_before_norm*lk))                    # 累计对数似然(集成用)
    if 1/Σw² < 0.5N:  systematic 重采样; pos+=0.1*randn; rate+=0.001*randn; w=1/N
    res[i] = Σ w*(pos - Z_i)                                   # TVT 估计
return res(按输入行序), log_lik
```
**集成（必做）**：`run_pf_lik_ensemble` 跑 n_seeds(先8~16, 力所能及再加到128) 条 PF，按各自 log_lik softmax 加权：`w_s=exp((lik_s−max)/scale)`, scale≈5，加权平均各 seed 的预测。**用固定 seed=0..n-1 保证可复现**。分数随机抖动±0.4 靠此压平。

**改进钩子（基础版跑通后再上，留好接口）**：
- 观测项可选 **窗口 NCC**(幅度不变形状匹配)替代/叠加点式高斯：水平GR窗口 vs typewell GR@tvt 窗口的 Pearson，`lk*=exp(β·NCC)`。
- 运动项 rate 可对**邻井 dip** 做均值回归(见第4节)。

## 4. 邻井先验（stretch，做完基础再上，价值高）
- 用 `X,Y`（PS 处或侧钻段均值坐标）对**训练井**建 KDTree；对目标井取 k 近邻训练井。
- 邻井有完整 TVT → 提供目标井评测区 **TVT 范围/典型 dip 的软先验**：在运动模型里把 `v` 的均值回归目标设为邻井 dip，或对 tvt 落在邻井范围外加惩罚。
- 测试时邻井仍来自训练井（我们有其真值），合法。

## 5. 验证协议（必须遵守，别重蹈覆辙）
- 用 `src/validate.py` 的思路：训练井 `TVT_input` 空段当评测区，**pooled RMSE**（所有井评测点汇总算，不是每井平均）。
- **别信 <0.5 的本地小优势**（align v1 教训：本地小胜、线上翻车）。用**足够多井(≥150)**、并**分两组井调参/报告**（GroupKFold 思想，按井分组，防过拟合）。
- 新增 `src/validate_pf.py` 或在 validate.py 里**追加函数**（**不要改** gr_align.py / 现有函数签名）。
- 报告：carry vs PF 的 pooled-RMSE、胜率、每档超参的结果表。

## 6. 交付物
1. `src/particle_filter.py`：`predict_well_pf(hw, tw, neighbors=None, seed=0, **params)`，按**输入行序**返回 TVT（NaN 兜底 carry）。
2. `src/validate_pf.py`：一键在 N 口训练井上对比 carry vs PF（pooled RMSE）。
3. 在 `docs/02_experiments.md` **追加**一行实验记录（方法/超参/本地分/结论）。
4. **不要提交 Kaggle**（提交由 Claude 统一管控，5次/天很宝贵）。若 PF 本地稳定 <12，用 `notebooks/build_notebook.py` 的模式把 PF 打包成一个自包含 notebook（可加 `METHOD="pf"` 分支），**只生成 ipynb 交给 Claude 审核后提交**。

## 7. 验收标准（校准参考：本地 pooled ≈ 线上 +1.5；carry 本地17.4/线上15.9）
- **第一关**：核心 PF(追踪U)+log-lik集成，本地 pooled-RMSE **< 11**（对应线上~9-10；公开纯PF量级）。这是从 carry 17→11 的一大跳，说明方法搭对了。
- **第二关**：加残差 GBM 分支 + blend + U 投影去噪，本地冲 **< 9**（对应线上~7.x，接近公开墙）。
- ≥150 井、含调参外 held-out 井评估；结论可复现(固定 seed)；**不碰 Claude 现有模块**；实验记录进 docs/02。
- 失败方向如实记负结果+原因（Working Note 看重）。
- ⚠️ 若本地远好于上述但怀疑泄漏：检查是否误用了训练专属列(TVT/地层列)。

## 8. 提交流程备忘（Claude 用，Codex 了解即可）
`kaggle competitions submit rogii-wellbore-geology-prediction -k jinzhouli/<kernel> -v <ver> -f submission.csv -m "msg"`；数据挂载 `/kaggle/input/competitions/<comp>/`（递归 glob）；运行时 test/ 仅3样例井，正式打分换隐藏~200井。
