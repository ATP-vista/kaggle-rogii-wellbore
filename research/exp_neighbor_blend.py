"""预研 B(修正版)：邻井U(带横向段偏置标定) 与 PF 的互补性 / blend。
- neighborU: 空间 IDW 预测 U=TVT+Z；用**横向已知段**(|dZ/dMD|小, 匹配评测几何)标定每井偏置。
- 同一批井一致比较 carry/PF/nbU/blend；A/B 分半；打印 PF/nbU 每井误差分布诊断样本难度。
"""
import glob, sys, time
import numpy as np, pandas as pd
from scipy.spatial import cKDTree
sys.path.insert(0, "src")
from particle_filter import predict_well_pf_ensemble

RAW = "data/raw"
SUB, K = 5, 40


def load_lib(files, sub=SUB):
    Xs, Ys, Us, WID, per = [], [], [], [], {}
    for wi, f in enumerate(files):
        df = pd.read_csv(f, usecols=["MD", "X", "Y", "Z", "GR", "TVT", "TVT_input"]).sort_values("MD").reset_index(drop=True)
        z = df["Z"].to_numpy(float); u = df["TVT"].to_numpy(float) + z
        per[wi] = dict(df=df, Z=z, MD=df["MD"].to_numpy(float),
                       TVT=df["TVT"].to_numpy(float), X=df["X"].to_numpy(float),
                       Y=df["Y"].to_numpy(float), U=u,
                       known=np.isfinite(df["TVT_input"].to_numpy(float)))
        s = slice(None, None, sub)
        Xs.append(per[wi]["X"][s]); Ys.append(per[wi]["Y"][s]); Us.append(u[s])
        WID.append(np.full(len(Xs[-1]), wi))
    P = np.column_stack([np.concatenate(Xs), np.concatenate(Ys)])
    return P, np.concatenate(Us), np.concatenate(WID), per


def nb_u_raw(tree, U, WID, wi, w, k=K):
    q = np.column_stack([w["X"], w["Y"]])
    dist, idx = tree.query(q, k=k + 30)
    same = WID[idx] == wi
    d2 = np.where(same, np.inf, dist ** 2)
    uu = np.where(same, np.nan, U[idx])
    order = np.argsort(d2, axis=1)[:, :k]
    r = np.arange(len(q))[:, None]
    dd = d2[r, order]; u2 = uu[r, order]
    wgt = np.where(np.isfinite(u2), 1.0 / (dd + 625.0), 0.0)
    u2 = np.where(np.isfinite(u2), u2, 0.0)
    sw = wgt.sum(1)
    uhat = (wgt * u2).sum(1) / np.where(sw > 0, sw, 1.0)
    uhat[sw <= 0] = np.nan
    return uhat


def lateral_offset(w, uhat):
    """用横向已知段(|dZ/dMD|<0.05)标定 U 偏置 δ=median(U_true-uhat)。"""
    kn = w["known"]
    dz = np.gradient(w["Z"]); dm = np.gradient(w["MD"])
    horiz = np.abs(dz / np.where(dm == 0, np.nan, dm)) < 0.05
    mask = kn & horiz & np.isfinite(uhat)
    if mask.sum() < 20:
        mask = kn & np.isfinite(uhat)
        # 用末端 100 已知点
        ki = np.flatnonzero(mask)
        if len(ki) > 100:
            mask = np.zeros_like(mask); mask[ki[-100:]] = True
    if mask.sum() < 5:
        return 0.0
    return float(np.median(w["U"][mask] - uhat[mask]))


def rmse(c): return float(np.sqrt(np.mean(np.concatenate(c) ** 2)))


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    seeds = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    files = sorted(glob.glob(f"{RAW}/train/*__horizontal_well.csv"))
    t0 = time.time()
    P, U, WID, per = load_lib(files)
    tree = cKDTree(P)
    rng = np.random.RandomState(2024)
    sample = rng.choice(len(files), min(n, len(files)), replace=False)
    half = len(sample) // 2

    rows = []          # (is_B, err arrays...)
    per_well_pf, per_well_nb = [], []
    ec, enb, epf = [], [], []
    eb = {w: [] for w in (0.4, 0.5, 0.6, 0.7, 0.8)}
    for j, wi in enumerate(sample):
        w = per[wi]; kn = w["known"]; ev = ~kn
        if kn.sum() < 50 or ev.sum() < 50:
            continue
        tvt = w["TVT"]
        uhat = nb_u_raw(tree, U, WID, wi, w)
        off = lateral_offset(w, uhat)
        tvt_nb = (uhat + off) - w["Z"]
        pf = predict_well_pf_ensemble(
            w["df"][["MD", "X", "Y", "Z", "GR", "TVT_input"]].copy(),
            pd.read_csv(files[wi].replace("__horizontal_well.csv", "__typewell.csv")),
            n_seeds=seeds, n_particles=500)
        m = ev & np.isfinite(tvt_nb) & np.isfinite(pf)
        ec.append(tvt[ev] - tvt[kn][-1])
        enb.append(tvt[m] - tvt_nb[m])
        epf.append(tvt[m] - pf[m])
        per_well_pf.append(np.sqrt(np.mean((tvt[m] - pf[m]) ** 2)))
        per_well_nb.append(np.sqrt(np.mean((tvt[m] - tvt_nb[m]) ** 2)))
        for ww in eb:
            eb[ww].append(tvt[m] - (ww * pf[m] + (1 - ww) * tvt_nb[m]))
        if (j + 1) % 15 == 0:
            print(f"  [{j+1}/{len(sample)}] {time.time()-t0:.0f}s")

    print(f"\n井数 {len(epf)} | seeds={seeds} | 用时 {time.time()-t0:.0f}s")
    print(f"  carry            {rmse(ec):.3f}")
    print(f"  neighborU(offset){rmse(enb):.3f}")
    print(f"  PF               {rmse(epf):.3f}")
    for ww in sorted(eb):
        print(f"  blend PF*{ww:.1f}+nbU*{1-ww:.1f} {rmse(eb[ww]):.3f}")
    pf_w = np.array(per_well_pf); nb_w = np.array(per_well_nb)
    print(f"\n诊断 per-well RMSE: PF 中位 {np.median(pf_w):.2f} 最大 {pf_w.max():.2f} | nbU 中位 {np.median(nb_w):.2f} 最大 {nb_w.max():.2f}")
    print(f"  PF>15的井数 {int((pf_w>15).sum())} | nbU>15的井数 {int((nb_w>15).sum())}  (灾难井指标)")


if __name__ == "__main__":
    main()
