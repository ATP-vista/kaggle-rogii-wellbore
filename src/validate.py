"""本地验证台：在训练井上把 PS 后段当作评测区，比较不同方法的 RMSE。
用法: python src/validate.py [n_wells] [seed]
"""
import sys, glob, os, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from gr_align import predict_well

RAW = os.path.join(os.path.dirname(__file__), "..", "data", "raw")


def rmse(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return float(np.sqrt(np.mean((a - b) ** 2)))


def eval_methods(files, **align_kw):
    per_carry, per_align = [], []
    for f in files:
        hw = pd.read_csv(f)
        tw = pd.read_csv(f.replace("__horizontal_well.csv", "__typewell.csv"))
        hw = hw.sort_values("MD").reset_index(drop=True)
        known = hw["TVT_input"].notna().to_numpy()
        if known.sum() < 50 or (~known).sum() < 50:
            continue
        y = hw["TVT"].to_numpy(float)              # 真值（训练集有）
        m = ~known                                 # 评测区
        # carry-forward
        carry = y.copy(); carry[m] = y[known][-1]
        per_carry.append(rmse(y[m], carry[m]))
        # GR 对齐
        pred = predict_well(hw[["MD", "X", "Y", "Z", "GR", "TVT_input"]].copy(), tw, **align_kw)
        per_align.append(rmse(y[m], pred[m]))
    return np.array(per_carry), np.array(per_align)


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 42
    files = sorted(glob.glob(f"{RAW}/train/*__horizontal_well.csv"))
    rng = np.random.RandomState(seed)
    sample = [files[i] for i in rng.choice(len(files), min(n, len(files)), replace=False)]
    t0 = time.time()
    c, a = eval_methods(sample)
    dt = time.time() - t0
    print(f"井数 {len(c)} | 用时 {dt:.1f}s ({dt/max(len(c),1):.2f}s/井)")
    print(f"  carry-forward : 均值 {c.mean():7.3f} | 中位 {np.median(c):7.3f}")
    print(f"  GR 对齐(DP)   : 均值 {a.mean():7.3f} | 中位 {np.median(a):7.3f}")
    win = (a < c).mean()
    print(f"  对齐优于carry的井占比: {win:.1%} | 平均每井改善 {(c-a).mean():+.3f} ft")
