#!/usr/bin/env python3
"""Measure no-gold run-to-run RMSE-to-truth dispersion on the 3 duplicate train wells."""

from __future__ import annotations

import json
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import chi2


ROOT = Path(__file__).resolve().parents[1]
TRAIN = ROOT / "data/raw/train"
ABLATION = ROOT / "docs/control_runs/2026-07-28/v41_runtime_cut_ablation/ablate-gold"
OUT = ROOT / "docs/control_runs/2026-07-28/v41_runtime_cut_round2/r8_truth_repeats"


def score(path: Path) -> tuple[dict, pd.DataFrame]:
    sub = pd.read_csv(path)
    sub["well"] = sub["id"].astype(str).str.rsplit("_", n=1).str[0]
    sub["row"] = sub["id"].astype(str).str.rsplit("_", n=1).str[1].astype(int)
    details = []
    sse = 0.0
    n = 0
    for wid, group in sub.groupby("well", sort=True):
        truth = pd.read_csv(TRAIN / f"{wid}__horizontal_well.csv", usecols=["TVT"])
        y = truth.loc[group["row"].to_numpy(), "TVT"].to_numpy(float)
        pred = group["tvt"].to_numpy(float)
        err = pred - y
        sse += float(err @ err)
        n += len(err)
        details.append({"well": wid, "rows": int(len(err)), "rmse_to_truth": float(np.sqrt(np.mean(err * err)))})
    return {"run": path.parent.name, "path": str(path.relative_to(ROOT)), "rows": n, "pooled_rmse_to_truth": float(np.sqrt(sse / n))}, pd.DataFrame(details)


def main() -> None:
    paths = sorted(ABLATION.glob("kaggle_output_v*/submission.csv"))
    if len(paths) < 2:
        raise RuntimeError("need at least two completed no-gold outputs")
    runs = []
    well_frames = []
    predictions = {}
    for path in paths:
        run, wells = score(path)
        runs.append(run)
        wells["run"] = run["run"]
        well_frames.append(wells)
        predictions[run["run"]] = pd.read_csv(path)["tvt"].to_numpy(float)
    values = np.array([r["pooled_rmse_to_truth"] for r in runs], dtype=float)
    pairwise = []
    for a, b in combinations(range(len(runs)), 2):
        pairwise.append({"run_a": runs[a]["run"], "run_b": runs[b]["run"], "abs_rmse_to_truth_difference": float(abs(values[a] - values[b])), "prediction_rmse_between_runs": float(np.sqrt(np.mean((predictions[runs[a]["run"]] - predictions[runs[b]["run"]]) ** 2)))})
    sample_sd = float(np.std(values, ddof=1))
    df = len(values) - 1
    sigma_ci = [float(np.sqrt(df * sample_sd * sample_sd / chi2.ppf(0.975, df))), float(np.sqrt(df * sample_sd * sample_sd / chi2.ppf(0.025, df)))] if df > 0 and sample_sd > 0 else [0.0, 0.0]
    summary = {"runs": runs, "n_runs": len(runs), "three_duplicate_train_wells": sorted(pd.concat(well_frames)["well"].unique().tolist()), "pooled_rmse_to_truth_mean": float(values.mean()), "pooled_rmse_to_truth_sample_sd": sample_sd, "sample_sd_chi_square_95_interval": sigma_ci, "rmse_to_truth_range": [float(values.min()), float(values.max())], "range_width": float(values.max() - values.min()), "median_pairwise_abs_rmse_difference": float(np.median([x["abs_rmse_to_truth_difference"] for x in pairwise])), "max_pairwise_abs_rmse_difference": float(max(x["abs_rmse_to_truth_difference"] for x in pairwise)), "pairwise": pairwise, "comparison_target_0_042": 0.042, "all_outputs_same_code_and_image": True, "scope_limit": "only 3 train wells that duplicate the public sample; not a 773-well distribution"}
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(runs).to_csv(OUT / "r8_run_rmse_to_truth.csv", index=False)
    pd.concat(well_frames, ignore_index=True).to_csv(OUT / "r8_per_well_rmse_to_truth.csv", index=False)
    pd.DataFrame(pairwise).to_csv(OUT / "r8_pairwise_differences.csv", index=False)
    (OUT / "r8_truth_repeat_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
