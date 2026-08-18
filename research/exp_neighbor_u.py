"""预研实验 A：邻井结构面先验。
假说：U=TVT+Z 是 (X,Y) 的光滑函数 → 邻井 U 可预测/约束目标井评测区。
严格留一井法(target 自身点从邻居中剔除)；用 target 已知段标定每井 U 偏置。
指标 pooled-RMSE，对比 carry。
"""
import glob, sys, time
import numpy as np, pandas as pd
from scipy.spatial import cKDTree

RAW = "data/raw"
SUB = 5          # 邻居库下采样步长
K = 40           # IDW 近邻点数(剔除同井后)


def load_all(files, sub=SUB):
    Xs, Ys, Us, WID = [], [], [], []
    per_well = {}
    for wi, f in enumerate(files):
        df = pd.read_csv(f, usecols=["X", "Y", "Z", "TVT", "TVT_input"])
        df = df.sort_values("MD") if "MD" in df.columns else df
        x = df["X"].to_numpy(float); y = df["Y"].to_numpy(float)
        z = df["Z"].to_numpy(float); tvt = df["TVT"].to_numpy(float)
        u = tvt + z
        per_well[wi] = dict(X=x, Y=y, Z=z, TVT=tvt, U=u,
                            known=np.isfinite(df["TVT_input"].to_numpy(float)))
        s = slice(None, None, sub)
        Xs.append(x[s]); Ys.append(y[s]); Us.append(u[s])
        WID.append(np.full(len(x[s]), wi))
    P = np.column_stack([np.concatenate(Xs), np.concatenate(Ys)])
    U = np.concatenate(Us); WID = np.concatenate(WID)
    return P, U, WID, per_well


def predict_well(tree, U, WID, wi, w, k=K):
    """对 well wi 的所有行用邻井 IDW 预测 U（剔除同井），返回 Û(每行)。"""
    q = np.column_stack([w["X"], w["Y"]])
    dist, idx = tree.query(q, k=k + 30)          # 多取些以便剔除同井
    same = WID[idx] == wi
    Uidx = U[idx]
    Uidx = np.where(same, np.nan, Uidx)
    d2 = dist ** 2
    d2 = np.where(same, np.inf, d2)
    # 取每行前 k 个有效(非同井)近邻
    order = np.argsort(d2, axis=1)[:, :k]
    rows = np.arange(len(q))[:, None]
    dd = d2[rows, order]; uu = Uidx[rows, order]
    wgt = 1.0 / (dd + 25.0 ** 2)                 # IDW，25ft 平滑
    wgt = np.where(np.isfinite(uu), wgt, 0.0)
    uu = np.where(np.isfinite(uu), uu, 0.0)
    sw = wgt.sum(1)
    uhat = (wgt * uu).sum(1) / np.where(sw > 0, sw, 1.0)
    uhat[sw <= 0] = np.nan
    return uhat


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    files = sorted(glob.glob(f"{RAW}/train/*__horizontal_well.csv"))
    t0 = time.time()
    P, U, WID, per_well = load_all(files)
    tree = cKDTree(P)
    print(f"邻居库点数 {len(P)} | 建树 {time.time()-t0:.1f}s")
    rng = np.random.RandomState(2024)
    sample = rng.choice(len(files), min(n, len(files)), replace=False)

    e_carry, e_nb, e_nb_raw = [], [], []
    for wi in sample:
        w = per_well[wi]
        kn = w["known"]; ev = ~kn
        if kn.sum() < 50 or ev.sum() < 50:
            continue
        uhat = predict_well(tree, U, WID, wi, w)
        # 用已知段标定每井偏置
        off = np.nanmean(w["U"][kn] - uhat[kn])
        tvt_true = w["TVT"]
        # 邻井(标定后) → TVT = (Û+off) - Z
        tvt_nb = (uhat + off) - w["Z"]
        tvt_nb_raw = uhat - w["Z"]
        m = ev & np.isfinite(tvt_nb)
        e_carry.append(tvt_true[ev] - w["TVT"][kn][-1])
        e_nb.append(tvt_true[m] - tvt_nb[m])
        e_nb_raw.append(tvt_true[m] - tvt_nb_raw[m])
    R = lambda c: float(np.sqrt(np.mean(np.concatenate(c) ** 2)))
    print(f"井数 {len(e_nb)} | 用时 {time.time()-t0:.0f}s")
    print(f"  carry-forward           pooled {R(e_carry):.3f}")
    print(f"  邻井U(未标定)            pooled {R(e_nb_raw):.3f}")
    print(f"  邻井U(已知段标定偏置)    pooled {R(e_nb):.3f}")


if __name__ == "__main__":
    main()
