#!/usr/bin/env python3
"""Report the two valid full-OOF runs without pretending they satisfy K>=6 C1."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RUN_ROOT = ROOT / "docs/control_runs/2026-07-29/round5_best_of_n_dev593"
OUT_DIR = RUN_ROOT / "cloud_exact"
RUNS = (1, 6)
SPLIT_SEED = 20260729


def rmse(truth: np.ndarray, prediction: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(prediction - truth), dtype=np.float64)))


def main() -> None:
    base = None
    predictions = []
    for run in RUNS:
        path = RUN_ROOT / f"run{run}/kaggle_output_v1/control_oof_arnav.parquet"
        frame = pd.read_parquet(path).sort_values(["well", "row_id"]).reset_index(drop=True)
        frame["well"] = frame["well"].astype(str)
        if base is None:
            base = frame[["well", "row_id", "ytrue"]].copy()
        else:
            if not frame[["well", "row_id", "ytrue"]].equals(base):
                raise RuntimeError(f"run {run}: key/truth mismatch")
        predictions.append(frame["control_tvt"].to_numpy(np.float64))
    assert base is not None
    matrix = np.column_stack(predictions)
    truth = base["ytrue"].to_numpy(np.float64)
    wells = sorted(base["well"].unique())
    permuted = [str(value) for value in np.random.default_rng(SPLIT_SEED).permutation(wells)]
    half_a = set(permuted[: len(permuted) // 2])
    mask_a = base["well"].isin(half_a).to_numpy()
    mask_b = ~mask_a

    rows = []
    for index, run in enumerate(RUNS):
        prediction = matrix[:, index]
        rows.append(
            {
                "run": run,
                "rmse_half_a": rmse(truth[mask_a], prediction[mask_a]),
                "rmse_half_b": rmse(truth[mask_b], prediction[mask_b]),
                "rmse_full": rmse(truth, prediction),
            }
        )
    metrics = pd.DataFrame(rows)
    averaged = matrix.mean(axis=1)
    average_metrics = {
        "rmse_half_a": rmse(truth[mask_a], averaged[mask_a]),
        "rmse_half_b": rmse(truth[mask_b], averaged[mask_b]),
        "rmse_full": rmse(truth, averaged),
    }
    single_mean = float(metrics["rmse_full"].mean())
    single_best = float(metrics["rmse_full"].min())
    report = {
        "scope": "partial full-OOF result; only two valid runs because four new kernels lacked the competition input mount",
        "valid_runs": list(RUNS),
        "k": len(RUNS),
        "split_seed": SPLIT_SEED,
        "half_a_wells": len(half_a),
        "half_b_wells": len(wells) - len(half_a),
        "runs": rows,
        "c1": {
            "status": "NOT_ESTIMABLE",
            "reason": "K=2 does not satisfy the preregistered K>=6 correlation design",
        },
        "c2_partial": {
            "two_run_average": average_metrics,
            "single_rmse_mean": single_mean,
            "single_rmse_best_oracle": single_best,
            "delta_average_vs_single_mean": average_metrics["rmse_full"] - single_mean,
            "delta_average_vs_best_single": average_metrics["rmse_full"] - single_best,
        },
        "competition_submission": "none",
        "c_lockbox_access": "none",
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    metrics.to_csv(OUT_DIR / "round5_partial_k2_half_rmse.csv", index=False)
    (OUT_DIR / "round5_partial_k2_analysis.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(metrics.to_string(index=False))
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
