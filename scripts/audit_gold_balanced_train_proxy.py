#!/usr/bin/env python3
"""Fast 773-well proxy for the V41 Gold balanced gate.

This reuses the exact three-cut aggregation and balanced thresholds, while the
candidate set is intentionally limited to deterministic polynomial U=TVT+Z
fits and a carry-forward default.  It is an estimate, not an exact replay of
the PF/surface candidate pool.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
TRAIN = ROOT / "data/raw/train"
OUT = ROOT / "docs/control_runs/2026-07-28/v41_runtime_cut_round2/gold_train_proxy"
CUTS = (0.50, 0.65, 0.75)


def robust_poly_predict(x: np.ndarray, y: np.ndarray, xout: np.ndarray, degree: int) -> np.ndarray:
    keep = np.isfinite(x) & np.isfinite(y)
    xk, yk = x[keep], y[keep]
    if len(xk) < degree + 12:
        return np.full(len(xout), np.nan)
    center = float(np.median(xk))
    scale = float(max(np.ptp(xk), 1.0))
    z = (xk - center) / scale
    zout = (xout - center) / scale
    fit_keep = np.ones(len(xk), dtype=bool)
    coef = np.polyfit(z, yk, degree)
    for _ in range(3):
        coef = np.polyfit(z[fit_keep], yk[fit_keep], degree)
        residual = yk - np.polyval(coef, z)
        med = float(np.median(residual[fit_keep]))
        mad = float(1.4826 * np.median(np.abs(residual[fit_keep] - med)))
        if mad <= 1e-9:
            break
        nxt = np.abs(residual - med) <= 3.5 * mad
        if nxt.sum() < degree + 12 or np.array_equal(nxt, fit_keep):
            break
        fit_keep = nxt
    return np.polyval(coef, zout)


def candidates(masked: pd.DataFrame) -> dict[str, np.ndarray]:
    tvt = masked["TVT_input"].to_numpy(float)
    md = masked["MD"].to_numpy(float)
    z = masked["Z"].to_numpy(float)
    known = np.flatnonzero(np.isfinite(tvt) & np.isfinite(md) & np.isfinite(z))
    out: dict[str, np.ndarray] = {}
    u = tvt + z
    for tail in (80, 160, 320, 640, 1_000_000):
        sel = known[-min(tail, len(known)):]
        tag = "all" if tail >= 1_000_000 else f"tail{tail}"
        for degree in (1, 2, 3):
            if len(sel) >= degree + 12:
                out[f"poly_u_deg{degree}_{tag}"] = robust_poly_predict(md[sel], u[sel], md, degree) - z
    last = float(tvt[known[-1]])
    out["carry_default"] = np.full(len(masked), last)
    return out


def audit_well(path: Path) -> dict:
    wid = path.name.removesuffix("__horizontal_well.csv")
    hw = pd.read_csv(path, usecols=["MD", "Z", "TVT", "TVT_input"])
    tvt_input = hw["TVT_input"].to_numpy(float)
    hidden = np.flatnonzero(~np.isfinite(tvt_input))
    if not len(hidden):
        return {"well": wid, "status": "skip_no_hidden"}
    first_hidden = int(hidden[0])
    known = np.flatnonzero(np.isfinite(tvt_input) & (np.arange(len(hw)) < first_hidden))
    if len(known) < 140:
        return {"well": wid, "status": "skip_short_prefix", "known_prefix": int(len(known))}
    score_map: dict[str, list[float]] = {}
    cut_rows = []
    for frac in CUTS:
        pos = max(50, min(int(round(len(known) * frac)), len(known) - 35))
        cutoff = int(known[pos - 1])
        hold = known[pos:]
        masked = hw.copy()
        masked.loc[masked.index > cutoff, "TVT_input"] = np.nan
        pool = candidates(masked)
        y = tvt_input[hold]
        local = []
        for name, pred in pool.items():
            err = float(np.sqrt(np.mean((pred[hold] - y) ** 2)))
            if np.isfinite(err):
                score_map.setdefault(name, []).append(err)
                local.append((err, name))
        local.sort()
        cut_rows.append({"best_name": local[0][1], "best_rmse": local[0][0], "default_rmse": dict((n, e) for e, n in local)["carry_default"]})
    aggregate = {name: float(np.median(vals) + 0.10 * np.std(vals)) for name, vals in score_map.items()}
    ordered = sorted((score, name) for name, score in aggregate.items() if name != "carry_default")
    best_score, best_name = ordered[0]
    second_score = ordered[1][0]
    default_score = aggregate["carry_default"]
    consistency = float(np.mean([r["best_rmse"] <= r["default_rmse"] - 0.25 for r in cut_rows]))
    gain = default_score - best_score
    margin = second_score - best_score
    triggered = bool(best_score <= 12.0 and gain >= 1.0 and consistency >= 0.80 and margin >= 0.10)
    return {"well": wid, "status": "ok", "known_prefix": int(len(known)), "best_name": best_name, "best_score": best_score, "second_score": second_score, "default_score": default_score, "gain": gain, "rank_margin": margin, "consistency": consistency, "balanced_trigger_proxy": triggered}


def main() -> None:
    rows = [audit_well(path) for path in sorted(TRAIN.glob("*__horizontal_well.csv"))]
    frame = pd.DataFrame(rows)
    ok = frame[frame["status"] == "ok"].copy()
    hit = int(ok["balanced_trigger_proxy"].sum())
    n = int(len(ok))
    p = hit / n if n else float("nan")
    z = 1.96
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    summary = {"total_train_wells": int(len(frame)), "eligible_wells": n, "balanced_trigger_proxy_wells": hit, "balanced_trigger_proxy_rate": p, "wilson_95_low": float(center - half), "wilson_95_high": float(center + half), "candidate_scope": "poly U fits plus carry default; exact balanced thresholds and three-cut aggregation", "exact_full_gold_replay": False}
    OUT.mkdir(parents=True, exist_ok=True)
    frame.to_csv(OUT / "gold_balanced_train_proxy_773.csv", index=False)
    (OUT / "gold_balanced_train_proxy_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
