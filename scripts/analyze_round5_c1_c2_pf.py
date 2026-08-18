#!/usr/bin/env python3
"""Analyze Round-5 C1/C2 from the local six-run PF-component replay.

The input is a zero-submission dev593 diagnostic produced by
``run_round5_c1_dev593_pf.py``.  This script keeps the requested split fixed,
reports the six paired half-set RMSE draws, and evaluates both cumulative and
all-combination prediction averages for K=2..6.

The result is deliberately labeled a PF-component proxy.  It is not a claim
about complete A1-noGold hidden-test predictions or public-LB behavior.
"""

from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm, pearsonr


ROOT = Path(__file__).resolve().parents[1]
INPUT = (
    ROOT
    / "docs/control_runs/2026-07-29/round5_best_of_n_dev593/local_pf"
    / "round5_c1_dev593_pf_predictions.parquet"
)
OUT_DIR = INPUT.parent
SPLIT_SEED = 20260729


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def id_sha(values: list[str]) -> str:
    return hashlib.sha256(("\n".join(values) + "\n").encode()).hexdigest()


def rmse(truth: np.ndarray, prediction: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(prediction - truth), dtype=np.float64)))


def fisher_interval(r: float, n: int, level: float = 0.95) -> tuple[float, float]:
    if n <= 3 or not np.isfinite(r):
        return float("nan"), float("nan")
    clipped = float(np.clip(r, -0.999999999, 0.999999999))
    z = np.arctanh(clipped)
    half = norm.ppf(0.5 + level / 2.0) / np.sqrt(n - 3)
    return float(np.tanh(z - half)), float(np.tanh(z + half))


def main() -> None:
    frame = pd.read_parquet(INPUT)
    run_columns = sorted(column for column in frame if column.startswith("run_"))
    if len(run_columns) < 6:
        raise RuntimeError(f"expected at least six run columns, found {run_columns}")
    if frame["well"].nunique() != 593:
        raise RuntimeError("analysis input is not exact dev593")
    if frame.duplicated(["well", "row_id"]).any():
        raise RuntimeError("analysis input contains duplicate row keys")
    if frame[["truth", *run_columns]].isna().any().any():
        raise RuntimeError("analysis input contains NaN")

    wells = sorted(frame["well"].astype(str).unique())
    rng = np.random.default_rng(SPLIT_SEED)
    permuted = [str(value) for value in rng.permutation(wells)]
    split_at = len(permuted) // 2
    half_a_wells = sorted(permuted[:split_at])
    half_b_wells = sorted(permuted[split_at:])
    if set(half_a_wells) & set(half_b_wells):
        raise RuntimeError("half-set overlap")
    if set(half_a_wells) | set(half_b_wells) != set(wells):
        raise RuntimeError("half-set coverage mismatch")

    well_values = frame["well"].astype(str).to_numpy()
    mask_a = np.isin(well_values, half_a_wells)
    mask_b = ~mask_a
    truth = frame["truth"].to_numpy(np.float64)
    predictions = frame[run_columns].to_numpy(np.float64)

    run_rows: list[dict[str, object]] = []
    for index, column in enumerate(run_columns):
        pred = predictions[:, index]
        run_rows.append(
            {
                "run": column,
                "rmse_half_a": rmse(truth[mask_a], pred[mask_a]),
                "rmse_half_b": rmse(truth[mask_b], pred[mask_b]),
                "rmse_full": rmse(truth, pred),
            }
        )
    run_metrics = pd.DataFrame(run_rows)
    corr_result = pearsonr(
        run_metrics["rmse_half_a"].to_numpy(),
        run_metrics["rmse_half_b"].to_numpy(),
    )
    corr = float(corr_result.statistic)
    p_value = float(corr_result.pvalue)
    corr_low, corr_high = fisher_interval(corr, len(run_metrics))

    cumulative_rows: list[dict[str, object]] = []
    combination_rows: list[dict[str, object]] = []
    for k in range(2, len(run_columns) + 1):
        cumulative = predictions[:, :k].mean(axis=1)
        cumulative_rows.append(
            {
                "k": k,
                "runs": "+".join(run_columns[:k]),
                "rmse_half_a": rmse(truth[mask_a], cumulative[mask_a]),
                "rmse_half_b": rmse(truth[mask_b], cumulative[mask_b]),
                "rmse_full": rmse(truth, cumulative),
            }
        )
        for combo in itertools.combinations(range(len(run_columns)), k):
            averaged = predictions[:, combo].mean(axis=1)
            combination_rows.append(
                {
                    "k": k,
                    "runs": "+".join(run_columns[index] for index in combo),
                    "rmse_half_a": rmse(truth[mask_a], averaged[mask_a]),
                    "rmse_half_b": rmse(truth[mask_b], averaged[mask_b]),
                    "rmse_full": rmse(truth, averaged),
                }
            )

    cumulative = pd.DataFrame(cumulative_rows)
    combinations = pd.DataFrame(combination_rows)
    combination_summary = (
        combinations.groupby("k", as_index=False)
        .agg(
            n_combinations=("rmse_full", "size"),
            rmse_full_mean=("rmse_full", "mean"),
            rmse_full_sd=("rmse_full", "std"),
            rmse_full_min=("rmse_full", "min"),
            rmse_full_max=("rmse_full", "max"),
            rmse_half_a_mean=("rmse_half_a", "mean"),
            rmse_half_b_mean=("rmse_half_b", "mean"),
        )
        .fillna({"rmse_full_sd": 0.0})
    )

    single_best = float(run_metrics["rmse_full"].min())
    single_mean = float(run_metrics["rmse_full"].mean())
    ensemble_all = float(cumulative.loc[cumulative["k"].idxmax(), "rmse_full"])
    strict_c2_positive = ensemble_all < single_best
    mean_c2_positive = ensemble_all < single_mean
    report = {
        "scope": (
            "local dev593 clean NumPy public U=TVT+Z PF-component proxy; "
            "not complete A1-noGold and not hidden-LB"
        ),
        "input": str(INPUT.relative_to(ROOT)),
        "input_sha256": sha256(INPUT),
        "rows": int(len(frame)),
        "wells": int(frame["well"].nunique()),
        "run_columns": run_columns,
        "split": {
            "seed": SPLIT_SEED,
            "rule": "sorted dev593 IDs, numpy default_rng permutation, first floor(593/2) to A",
            "half_a_wells": len(half_a_wells),
            "half_b_wells": len(half_b_wells),
            "half_a_rows": int(mask_a.sum()),
            "half_b_rows": int(mask_b.sum()),
            "half_a_well_ids_sha256": id_sha(half_a_wells),
            "half_b_well_ids_sha256": id_sha(half_b_wells),
        },
        "c1": {
            "rmse_half_a_sample_sd": float(
                run_metrics["rmse_half_a"].std(ddof=1)
            ),
            "rmse_half_b_sample_sd": float(
                run_metrics["rmse_half_b"].std(ddof=1)
            ),
            "rmse_full_sample_sd": float(run_metrics["rmse_full"].std(ddof=1)),
            "pearson_r": corr,
            "pearson_two_sided_p": p_value,
            "fisher_95_ci": [corr_low, corr_high],
            "n_run_pairs": len(run_metrics),
            "interpretation": (
                "positive suggests shared run quality across disjoint wells; "
                "near zero suggests composition/local effects; negative "
                "suggests run-level tradeoff. With only six pairs, use the "
                "reported wide interval and do not turn the sign into a "
                "deployment claim."
            ),
        },
        "c2": {
            "single_rmse_mean": single_mean,
            "single_rmse_best_oracle": single_best,
            "all_six_mean_prediction_rmse": ensemble_all,
            "delta_all_six_vs_single_mean": ensemble_all - single_mean,
            "delta_all_six_vs_best_single": ensemble_all - single_best,
            "positive_vs_single_mean": mean_c2_positive,
            "strict_positive_vs_best_single": strict_c2_positive,
            "c3_trigger_rule": (
                "trigger C3 only when all-six prediction mean beats the "
                "best individual run on this PF proxy"
            ),
            "c3_triggered": strict_c2_positive,
        },
        "c_lockbox_access": "none",
        "competition_submission": "none",
        "confidence_and_falsification": {
            "split_and_metrics": (
                "high confidence for the saved proxy bytes and fixed split"
            ),
            "transfer": (
                "low confidence for transfer to full A1-noGold/hidden LB"
            ),
            "falsified_by": (
                "six full-pipeline dev593 or hidden-safe paired predictions "
                "showing materially different half correlation or averaging "
                "direction"
            ),
        },
    }

    run_metrics.to_csv(OUT_DIR / "round5_c1_half_rmse.csv", index=False)
    cumulative.to_csv(OUT_DIR / "round5_c2_cumulative_means.csv", index=False)
    combinations.to_csv(OUT_DIR / "round5_c2_all_combinations.csv", index=False)
    combination_summary.to_csv(
        OUT_DIR / "round5_c2_combination_summary.csv", index=False
    )
    (OUT_DIR / "round5_c1_c2_analysis.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(run_metrics.to_string(index=False))
    print()
    print(cumulative.to_string(index=False))
    print()
    print(combination_summary.to_string(index=False))
    print()
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
