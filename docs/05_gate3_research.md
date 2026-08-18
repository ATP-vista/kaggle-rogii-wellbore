# 05 · gate3 破墙杠杆预研（NCC + 邻井，2026-07-24）

Claude 预研，目标：找到能把 PF(本地~10.3/线上9.5)压到铜牌带(<6.54)的改进。**结论：两个候选杠杆一个死、一个需重构。**
⚠️ 方法学教训：research 快脚本(research/*.py)样本方差极大且 pooled 口径易受掩码污染，**绝对数只认 `src/validate_pf.py`（≥150井）**。

## 杠杆 A：NCC 观测 —— ❌ 负结果，砍掉
`research/exp_ncc.py`（seed2024, 40井, 6seeds）：
| 配置 | pooled |
|---|---|
| reference_core（点式GR高斯，现状） | **10.917** |
| 扩展路径 ncc=0 | 12.551 |
| 扩展 ncc=2 | 14.532 |
| 扩展 ncc=5 | 15.102 |
| 纯 NCC(point_beta=0) | 48.865 |
- NCC 越加越差；纯 NCC 灾难。原因：反问题多解——NCC 形状匹配找到大量**虚假高相关窗口**注入噪声。点式 GR 高斯 + 序贯平滑 + log-lik 集成已隐式用了形状信息。
- 附带结论：**扩展路径(reference_core=False)本身比干净 core 差**(12.5>10.9)。→ 提交继续用 reference_core。**particle_filter.py 的 NCC/扩展分支可弃用或仅留作实验。**

## 杠杆 B：邻井先验 —— ⚠️ naive 版不稳，需重构为"偏置不变量"
- 空间密度好：最近邻井中位 483ft，94% 井 2000ft 内有邻居。
- `U=TVT+Z` 空间光滑：raw 邻井 IDW 预测 U 在某样本 pooled 9.9(打平PF)…但换样本 22.7、加偏置标定崩到 52.7。**根因：部分井有"每井 TVT 基准偏移"**，naive 绝对邻井 U 在这些井灾难失败，主导 pooled。公开方案正是用 per-well bias + 逐井 guarded 门控才敢用。
- 🔑 **正确设计（待验证）**：不用绝对 U，用**偏置不变量**喂 PF 先验：
  1. 邻井**局部倾角 dU/dMD** → PF 运动模型 `target_dip`/均值回归（几何倾角邻井相似，偏移无关）。
  2. 邻井评测段**相对锚点的 U 漂移范围** → PF `tvt_min/tvt_max` 软约束（差值，偏移无关）。
  - PF 已在 PS 做每井锚定，只需邻井告诉"往哪漂、漂多远"。钩子已在 `particle_filter.py`(neighbors: dip/tvt_min/tvt_max/strength)。
  - **必须用 validate_pf 在≥150井上验证增量，勿用 research 快脚本下结论。**

## 对 gate3 的战略结论
- 通往公开墙(7.15)的**可靠**路是 **gate2**（残差GBM+U投影+更多seed+blend，公开已验证）——Codex 在做，这是主线。
- 我的两个"新杠杆"：NCC 死；邻井需重构为偏置不变先验并谨慎验证，属**高风险高回报的加分项**，不是主线。
- 破墙(<6.54)现实路径 = gate2 到位(~7.15) + 更强 blend/selector + 邻井偏置不变先验(若验证为正)。

## 产出文件
- `research/exp_neighbor_u.py`、`exp_neighbor_blend.py`、`exp_ncc.py`（预研脚本，含口径 caveat）。
