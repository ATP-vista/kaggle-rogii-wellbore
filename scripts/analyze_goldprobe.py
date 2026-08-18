#!/usr/bin/env python3
"""Score the GOLDPROBE runs and fit the gold overlay's alpha response curve.

Inputs (one directory per run, as pulled from Kaggle):
    goldprobe_scores.json          per-file RMSE against withheld truth
    goldprobe_predictions.parquet  id, well, tvt_true, base_anchor, <profile>...
    gold_prefix_moves_<profile>.csv per-well alpha / max_move_clip / status

What it answers
---------------
1. Paired profile comparison.  Every profile in a run shares one base prediction,
   so `aggressive - balanced` is a within-run paired contrast; the CI comes from a
   well-level bootstrap, because rows inside a well are strongly dependent.

2. The alpha response curve.  For a well where profile P fired with weight
   `alpha_P` and no clip bound, the applied move is `alpha_P * ramp * diff`, so
   `ramp * diff = move_P / alpha_P` recovers the profile-independent candidate
   displacement.  Re-applying it at any weight gives RMSE(alpha) directly, and the
   pooled minimum says whether `balanced`'s 0.36 cap is under- or over-shooting.

Usage:
    python scripts/analyze_goldprobe.py <run_dir> [<run_dir> ...]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PROFILES = ("conservative", "balanced", "aggressive")
ALPHA_GRID = np.round(np.arange(0.0, 1.501, 0.02), 3)
BOOTSTRAP = 4000
RNG_SEED = 20260729


def rmse(err: np.ndarray) -> float:
    return float(np.sqrt(np.nanmean(err ** 2)))


SUBMISSION_FILES = {
    "base_anchor": "submission_self_verified_anchor.csv",
    "conservative": "submission_gold_prefix_conservative.csv",
    "balanced": "submission_gold_prefix_balanced.csv",
    "aggressive": "submission_gold_prefix_aggressive.csv",
    "final_submission": "submission.csv",
}


def build_predictions(run_dir: Path) -> pd.DataFrame:
    """Assemble the prediction frame from the run's raw CSVs.

    The in-notebook epilogue only runs if the whole notebook reaches the end; the
    model-package stage downstream of gold aborts on a shadow sample_submission,
    so we rebuild the same frame here from the artifacts gold itself wrote.
    """
    preds = pd.read_parquet(run_dir / "goldprobe_truth.parquet")
    preds["id"] = preds["id"].astype(str)
    preds["well"] = preds["id"].str.rsplit("_", n=1).str[0]
    for name, filename in SUBMISSION_FILES.items():
        path = run_dir / filename
        if not path.exists():
            continue
        sub = pd.read_csv(path)[["id", "tvt"]]
        sub["id"] = sub["id"].astype(str)
        merged = preds[["id"]].merge(sub, on="id", how="left")
        if len(merged) != len(preds):
            raise RuntimeError(f"{filename}: merge changed row count")
        preds[name] = merged["tvt"].to_numpy(float)
    return preds


def load_run(run_dir: Path) -> dict:
    parquet = run_dir / "goldprobe_predictions.parquet"
    preds = pd.read_parquet(parquet) if parquet.exists() else build_predictions(run_dir)
    if "well" not in preds.columns:
        preds["well"] = preds["id"].astype(str).str.rsplit("_", n=1).str[0]
    scores_path = run_dir / "goldprobe_scores.json"
    scores = json.loads(scores_path.read_text()) if scores_path.exists() else {}
    moves = {}
    for profile in PROFILES:
        path = run_dir / f"gold_prefix_moves_{profile}.csv"
        if path.exists():
            moves[profile] = pd.read_csv(path)
    return {"dir": run_dir, "preds": preds, "scores": scores, "moves": moves}


def recover_displacement(run: dict) -> pd.DataFrame:
    """Recover ramp*diff per row from whichever profile gives the cleanest read.

    Prefer the profile with the largest alpha for a well (best signal-to-rounding),
    and skip wells where the clip bound could have bound the move.
    """
    preds = run["preds"]
    base = preds["base_anchor"].to_numpy(float)
    out = pd.DataFrame({"id": preds["id"], "well": preds["well"]})
    out["displacement"] = np.nan
    out["source_profile"] = ""
    out["max_move"] = np.inf

    for profile in PROFILES:
        if profile not in preds.columns or profile not in run["moves"]:
            continue
        mv = run["moves"][profile]
        if "alpha" not in mv.columns:
            continue
        info = mv.set_index("well")
        moved = preds[profile].to_numpy(float) - base
        for well, idx in preds.groupby("well").groups.items():
            if well not in info.index:
                continue
            row = info.loc[well]
            alpha = float(np.atleast_1d(row.get("alpha", 0.0))[0])
            clip = float(np.atleast_1d(row.get("max_move_clip", np.inf))[0])
            if not np.isfinite(alpha) or alpha <= 0:
                continue
            pos = preds.index.get_indexer(idx)
            seg = moved[pos]
            if np.nanmax(np.abs(seg)) >= clip - 1e-9:
                continue  # clip bound may bind; displacement not identified
            prior = out.loc[idx, "displacement"]
            prior_alpha = out.loc[idx, "max_move"]
            if prior.notna().all() and float(np.atleast_1d(prior_alpha)[0]) >= alpha:
                continue
            out.loc[idx, "displacement"] = seg / alpha
            out.loc[idx, "source_profile"] = profile
            out.loc[idx, "max_move"] = clip
    return out


def alpha_curve(run: dict, disp: pd.DataFrame) -> pd.DataFrame:
    preds = run["preds"]
    base = preds["base_anchor"].to_numpy(float)
    truth = preds["tvt_true"].to_numpy(float)
    d = disp["displacement"].to_numpy(float)
    clip = disp["max_move"].to_numpy(float)
    usable = np.isfinite(d) & np.isfinite(base) & np.isfinite(truth)
    d = np.where(usable, d, 0.0)
    clip = np.where(np.isfinite(clip), clip, np.inf)
    rows = []
    for a in ALPHA_GRID:
        move = np.clip(a * d, -clip, clip)
        rows.append({"alpha_multiplier": float(a), "rmse": rmse(base + move - truth)})
    return pd.DataFrame(rows)


def bootstrap_delta(preds: pd.DataFrame, a: str, b: str, rng: np.random.Generator) -> dict:
    """Well-level bootstrap of RMSE(a) - RMSE(b); negative means `a` is better."""
    truth = preds["tvt_true"].to_numpy(float)
    ea = (preds[a].to_numpy(float) - truth) ** 2
    eb = (preds[b].to_numpy(float) - truth) ** 2
    wells = preds["well"].to_numpy()
    uniq = np.unique(wells)
    idx_by_well = {w: np.flatnonzero(wells == w) for w in uniq}
    point = np.sqrt(np.nanmean(ea)) - np.sqrt(np.nanmean(eb))
    draws = np.empty(BOOTSTRAP)
    for i in range(BOOTSTRAP):
        pick = rng.choice(uniq, size=len(uniq), replace=True)
        sel = np.concatenate([idx_by_well[w] for w in pick])
        draws[i] = np.sqrt(np.nanmean(ea[sel])) - np.sqrt(np.nanmean(eb[sel]))
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {
        "contrast": f"{a} - {b}",
        "delta_rmse": float(point),
        "ci95_low": float(lo),
        "ci95_high": float(hi),
        "p_better": float(np.mean(draws < 0)),
    }


def analyze(run_dir: Path) -> dict:
    run = load_run(run_dir)
    preds = run["preds"]
    truth = preds["tvt_true"].to_numpy(float)
    rng = np.random.default_rng(RNG_SEED)

    result: dict = {"run": run_dir.name, "wells": int(preds["well"].nunique()), "rows": int(len(preds))}
    result["rmse"] = {
        col: rmse(preds[col].to_numpy(float) - truth)
        for col in ["base_anchor", *PROFILES, "final_submission"]
        if col in preds.columns
    }
    result["contrasts"] = [
        bootstrap_delta(preds, a, b, rng)
        for a, b in [("balanced", "base_anchor"), ("aggressive", "balanced"),
                     ("conservative", "balanced"), ("aggressive", "base_anchor")]
        if a in preds.columns and b in preds.columns
    ]

    disp = recover_displacement(run)
    identified = int(disp["displacement"].notna().sum())
    result["displacement_rows_identified"] = identified
    result["displacement_wells_identified"] = int(
        disp.loc[disp["displacement"].notna(), "well"].nunique()
    )
    if identified:
        curve = alpha_curve(run, disp)
        best = curve.loc[curve["rmse"].idxmin()]
        result["alpha_curve"] = {
            "best_multiplier": float(best["alpha_multiplier"]),
            "best_rmse": float(best["rmse"]),
            "rmse_at_1x": float(curve.loc[curve["alpha_multiplier"] == 1.0, "rmse"].iloc[0]),
            "rmse_at_0x": float(curve.loc[curve["alpha_multiplier"] == 0.0, "rmse"].iloc[0]),
        }
        curve.to_csv(run_dir / "goldprobe_alpha_curve.csv", index=False)
    return result


def main() -> None:
    dirs = [Path(a) for a in sys.argv[1:]]
    if not dirs:
        raise SystemExit("usage: analyze_goldprobe.py <run_dir> [<run_dir> ...]")
    results = [analyze(d) for d in dirs]
    print(json.dumps(results, indent=2, sort_keys=True))
    out = dirs[0].parent / "goldprobe_analysis.json"
    out.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
