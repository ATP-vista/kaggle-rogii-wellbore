"""预研实验 C：NCC 观测项是否有增量。
在扩展 PF 路径(reference_core=False)上，对比 ncc_beta=0 与 >0，同其余参数，pooled-RMSE。
先看扩展路径(ncc=0)相对 reference_core 的基线差异，再看 NCC 增量。
"""
import glob, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, "src")
from particle_filter import predict_well_pf_ensemble

RAW = "data/raw"


def pooled(files, sample, seeds, **params):
    errs = []
    for wi in sample:
        f = files[wi]
        hw = pd.read_csv(f).sort_values("MD").reset_index(drop=True)
        kn = np.isfinite(hw["TVT_input"].to_numpy(float))
        if kn.sum() < 50 or (~kn).sum() < 50:
            continue
        tw = pd.read_csv(f.replace("__horizontal_well.csv", "__typewell.csv"))
        pred = predict_well_pf_ensemble(
            hw[["MD", "X", "Y", "Z", "GR", "TVT_input"]].copy(), tw,
            n_seeds=seeds, **params)
        tvt = hw["TVT"].to_numpy(float); ev = ~kn
        m = ev & np.isfinite(pred)
        errs.append(tvt[m] - pred[m])
    return float(np.sqrt(np.mean(np.concatenate(errs) ** 2))), len(errs)


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    seeds = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    files = sorted(glob.glob(f"{RAW}/train/*__horizontal_well.csv"))
    rng = np.random.RandomState(2024)
    sample = rng.choice(len(files), min(n, len(files)), replace=False)
    t0 = time.time()

    configs = [
        ("reference_core", dict(reference_core=True, n_particles=500)),
        ("extended ncc=0", dict(reference_core=False, n_particles=500, ncc_beta=0.0, point_beta=1.0)),
        ("extended ncc=2", dict(reference_core=False, n_particles=500, ncc_beta=2.0, point_beta=1.0, ncc_interval=10)),
        ("extended ncc=5", dict(reference_core=False, n_particles=500, ncc_beta=5.0, point_beta=1.0, ncc_interval=10)),
        ("extended ncc=5 only", dict(reference_core=False, n_particles=500, ncc_beta=5.0, point_beta=0.0, ncc_interval=10)),
    ]
    for name, p in configs:
        r, k = pooled(files, sample, seeds, **p)
        print(f"  {name:22s} pooled {r:.3f}  (n={k}, {time.time()-t0:.0f}s)")


if __name__ == "__main__":
    main()
