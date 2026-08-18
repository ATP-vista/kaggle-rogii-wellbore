"""GR 曲线对齐预测 TVT（向量化动态规划 / Viterbi）。

物理思路：沿水平井逐点(按 MD)给出 TVT。数据项 = 该点水平 GR 与 typewell 在候选 TVT
处 GR 的差；转移项 = 惩罚 TVT 相邻点的跳变（水平段 |dTVT/dMD|~0.015 很小 → 强平滑先验）。
起点锚定在 PS 点已知 TVT。GR 缺失点只靠平滑项传递。

只使用测试集也有的列：MD, X, Y, Z, GR, TVT_input，以及 typewell 的 TVT/GR。
"""
import numpy as np
import pandas as pd


def _calibrate_gr(gr_hor, gr_typ):
    """把 typewell GR 线性映射到水平 GR 的尺度：gr_hor ≈ a*gr_typ + b（已知段最小二乘）。
    返回 (a, b)；样本不足或退化时回退为 (1, 0)。"""
    m = np.isfinite(gr_hor) & np.isfinite(gr_typ)
    if m.sum() < 10 or np.std(gr_typ[m]) < 1e-6:
        return 1.0, 0.0
    a, b = np.polyfit(gr_typ[m], gr_hor[m], 1)
    if not np.isfinite(a) or a <= 0:
        return 1.0, 0.0
    return float(a), float(b)


def _self_template(grid, tvt_known, gr_known, base, grid_res, min_count=1):
    """用本井已知段(GR,TVT)覆盖模板：落在已知TVT范围内的网格格用自参考GR均值，其余用 base(typewell)。"""
    g = base.copy()
    m = np.isfinite(tvt_known) & np.isfinite(gr_known)
    if m.sum() < 10:
        return g
    tk, gk = tvt_known[m], gr_known[m]
    lo = grid[0]
    idx = np.round((tk - lo) / grid_res).astype(int)
    ok = (idx >= 0) & (idx < len(grid))
    idx, gk = idx[ok], gk[ok]
    if len(idx) == 0:
        return g
    sums = np.bincount(idx, weights=gk, minlength=len(grid))
    cnts = np.bincount(idx, minlength=len(grid))
    have = cnts >= min_count
    g[have] = sums[have] / cnts[have]
    # 已知TVT范围内但无样本的空格：用自参考插值填充，范围外保留 typewell
    if have.any():
        i0, i1 = np.where(have)[0][[0, -1]]
        seg = np.arange(i0, i1 + 1)
        filled = np.interp(seg, np.where(have)[0], g[have])
        g[seg] = filled
    return g


def _dip_prior(md, tvt, known, n_tail=300):
    """从已知段末端(水平)估计 dTVT/dMD 作为倾角先验（稳健：中位斜率）。"""
    ki = np.where(known)[0]
    if len(ki) < 30:
        return 0.0
    tail = ki[-min(n_tail, len(ki)):]
    dmd = np.diff(md[tail]); dt = np.diff(tvt[tail])
    r = dt[dmd > 0] / dmd[dmd > 0]
    if len(r) == 0:
        return 0.0
    return float(np.median(r))


def predict_well(hw, tw, grid_res=0.5, half_span=90.0,
                 lam=0.6, band=6, missing_cost=None,
                 use_self=True, kappa=0.0):
    """对单口井预测评测区(TVT_input 为 NaN 段)的 TVT。

    hw: horizontal_well DataFrame（含 MD,GR,TVT_input；训练集另含 TVT）
    tw: typewell DataFrame（含 TVT,GR）
    grid_res: TVT 网格分辨率(ft)。half_span: 以 PS 处 TVT 为中心的搜索半宽(ft)。
    lam: 平滑权重。band: 每步允许的最大网格跳变(格)。
    返回: 与 hw **输入行序** 对齐的 TVT 预测数组(已知段用 TVT_input 原值)。
    """
    # 记录输入原始行序，内部按 MD 排序，最后还原 → id 映射永不错位
    order = np.argsort(hw["MD"].to_numpy(float), kind="stable")
    inv = np.empty_like(order); inv[order] = np.arange(len(order))
    hw = hw.iloc[order].reset_index(drop=True)
    tw = tw.dropna(subset=["TVT", "GR"]).sort_values("TVT").reset_index(drop=True)
    n = len(hw)
    out = hw["TVT_input"].to_numpy(dtype=float).copy()
    known = np.isfinite(out)
    if known.sum() == 0 or (~known).sum() == 0 or len(tw) < 10:
        # 无法对齐 → carry-forward 兜底
        if known.any():
            out[~known] = out[known][-1]
        return out[inv]

    ps_idx = np.where(known)[0][-1]           # PS = 最后一个已知点
    tvt_ps = out[ps_idx]
    md = hw["MD"].to_numpy(float)
    gr = hw["GR"].to_numpy(float)

    # GR 标定：typewell GR(TVT) 映射到水平 GR 尺度
    tw_tvt, tw_gr = tw["TVT"].to_numpy(float), tw["GR"].to_numpy(float)
    gr_typ_at_known = np.interp(out[known], tw_tvt, tw_gr)
    a, b = _calibrate_gr(gr[known], gr_typ_at_known)

    # TVT 候选网格（限制在 typewell 覆盖范围内）
    lo = max(tvt_ps - half_span, tw_tvt.min())
    hi = min(tvt_ps + half_span, tw_tvt.max())
    grid = np.arange(lo, hi + grid_res, grid_res)
    M = len(grid)
    g_on_grid = a * np.interp(grid, tw_tvt, tw_gr) + b   # 候选网格上的“预测水平GR”
    if use_self:  # 用本井 PS 前高分辨率 GR–TVT 覆盖模板
        g_on_grid = _self_template(grid, out[known], gr[known], g_on_grid, grid_res)

    d0 = _dip_prior(md, out, known) if kappa != 0 else 0.0  # 倾角先验 dTVT/dMD

    if missing_cost is None:
        missing_cost = 0.0  # GR 缺失点不加数据成本

    # 评测区点（PS 之后），按 MD 顺序
    eval_idx = np.where(~known)[0]
    eval_idx = eval_idx[eval_idx > ps_idx]
    if len(eval_idx) == 0:
        out[~known] = tvt_ps
        return out[inv]

    # 数据成本尺度：用 GR 的 MAD 归一，避免 lam 依赖绝对量纲
    gr_scale = np.nanmedian(np.abs(gr[known] - np.nanmedian(gr[known]))) + 1e-6

    # 初始化 DP：从 PS(TVT=tvt_ps) 出发
    start = int(np.clip(round((tvt_ps - lo) / grid_res), 0, M - 1))
    INF = 1e18
    cost = np.full(M, INF)
    cost[start] = 0.0
    back = np.zeros((len(eval_idx), M), dtype=np.int32)

    # band 内偏移；平滑代价中心随倾角先验偏移（期望步长 = kappa*d0*dMD）
    offs = np.arange(-band, band + 1)
    offs_ft = offs.astype(float) * grid_res
    md_prev = md[ps_idx]

    for step, i in enumerate(eval_idx):
        dmd = md[i] - md_prev; md_prev = md[i]
        center = kappa * d0 * dmd                      # 期望 TVT 步长(ft)
        step_pen = lam * (offs_ft - center) ** 2       # 每步跳变惩罚
        # 数据成本
        gi = gr[i]
        if np.isfinite(gi):
            dcost = np.abs(g_on_grid - gi) / gr_scale
        else:
            dcost = np.full(M, missing_cost)
        # 转移：new[t] = min over off (prev[t-off] + step_pen[off]) + dcost[t]
        new = np.full(M, INF)
        arg = np.zeros(M, dtype=np.int32)
        for k, off in enumerate(offs):
            src0 = max(0, -off); src1 = min(M, M - off)
            dst0 = src0 + off;  dst1 = src1 + off
            cand = cost[src0:src1] + step_pen[k]
            seg = new[dst0:dst1]
            better = cand < seg
            seg[better] = cand[better]
            arg[dst0:dst1][better] = np.arange(src0, src1)[better]
        cost = new + dcost
        back[step] = arg

    # 回溯
    j = int(np.argmin(cost))
    tvt_pred = np.empty(len(eval_idx))
    for step in range(len(eval_idx) - 1, -1, -1):
        tvt_pred[step] = grid[j]
        j = back[step, j]
    out[eval_idx] = tvt_pred
    # 若评测区中夹着 PS 之前的零星未知（极少），carry
    still = ~np.isfinite(out)
    if still.any():
        out[still] = tvt_ps
    return out[inv]
