#!/usr/bin/env python3
"""Analyze exact Round-5 C1/C2 from six private dev593 OOF runs."""

from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm, pearsonr


ROOT = Path(__file__).resolve().parents[1]
RUN_ROOT = ROOT / "docs/control_runs/2026-07-29/round5_best_of_n_dev593"
OUT_DIR = RUN_ROOT / "cloud_exact"
SPLIT_SEED = 20260729
RUN_COUNT = 6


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


def fisher_interval(r: float, n: int) -> tuple[float, float]:
    if n <= 3 or not np.isfinite(r):
        return float("nan"), float("nan")
    clipped = float(np.clip(r, -0.999999999, 0.999999999))
    z = np.arctanh(clipped)
    half = norm.ppf(0.975) / np.sqrt(n - 3)
    return float(np.tanh(z - half)), float(np.tanh(z + half))


def run_path(run_number: int) -> Path:
    return RUN_ROOT / f"run{run_number}" / "kaggle_output_v1" / "control_oof_arnav.parquet"


def load_runs() -> tuple[pd.DataFrame, np.ndarray, list[dict[str, object]]]:
    base: pd.DataFrame | None = None
    predictions: list[np.ndarray] = []
    inputs: list[dict[str, object]] = []
    for run_number in range(1, RUN_COUNT + 1):
        path = run_path(run_number)
        if not path.exists():
            raise FileNotFoundError(path)
        frame = pd.read_parquet(path).sort_values(["well", "row_id"]).reset_index(drop=True)
        expected = {"well", "row_id", "ytrue", "control_tvt"}
        if set(frame.columns) != expected:
            raise RuntimeError(f"run {run_number}: unexpected columns {list(frame.columns)}")
        if frame.duplicated(["well", "row_id"]).any():
            raise RuntimeError(f"run {run_number}: duplicate row keys")
        if frame[["ytrue", "control_tvt"]].isna().any().any():
            raise RuntimeError(f"run {run_number}: NaN output")
        frame["well"] = frame["well"].astype(str)
        if frame["well"].nunique() != 593:
            raise RuntimeError(f"run {run_number}: expected 593 wells")
        if base is None:
            base = frame[["well", "row_id", "ytrue"]].copy()
        else:
            if not frame[["well", "row_id"]].equals(base[["well", "row_id"]]):
                raise RuntimeError(f"run {run_number}: row keys differ")
            if not np.array_equal(
                frame["ytrue"].to_numpy(np.float32),
                base["ytrue"].to_numpy(np.float32),
            ):
                raise RuntimeError(f"run {run_number}: truth bytes differ")
        predictions.append(frame["control_tvt"].to_numpy(np.float64))
        inputs.append(
            {
                "run": run_number,
                "path": str(path.relative_to(ROOT)),
                "sha256": sha256(path),
                "rows": int(len(frame)),
                "wells": int(frame["well"].nunique()),
            }
        )
    assert base is not None
    return base, np.column_stack(predictions), inputs


def main() -> None:
    base, predictions, inputs = load_runs()
    wells = sorted(base["well"].unique())
    rng = np.random.default_rng(SPLIT_SEED)
    permuted = [str(value) for value in rng.permutation(wells)]
    split_at = len(permuted) // 2
    half_a_wells = sorted(permuted[:split_at])
    half_b_wells = sorted(permuted[split_at:])
    if set(half_a_wells) & set(half_b_wells):
        raise RuntimeError("half-set overlap")
    if set(half_a_wells) | set(half_b_wells) != set(wells):
        raise RuntimeError("half-set coverage mismatch")

    well_values = base["well"].to_numpy()
    mask_a = np.isin(well_values, half_a_wells)
    mask_b = ~mask_a
    truth = base["ytrue"].to_numpy(np.float64)
    run_names = [f"run_{index:02d}" for index in range(1, RUN_COUNT + 1)]

    run_rows = []
    for index, name in enumerate(run_names):
        pred = predictions[:, index]
        run_rows.append(
            {
                "run": name,
                "rmse_half_a": rmse(truth[mask_a], pred[mask_a]),
                "rmse_half_b": rmse(truth[mask_b], pred[mask_b]),
                "rmse_full": rmse(truth, pred),
            }
        )
    run_metrics = pd.DataFrame(run_rows)
    corr_result = pearsonr(run_metrics["rmse_half_a"], run_metrics["rmse_half_b"])
    corr = float(corr_result.statistic)
    p_value = float(corr_result.pvalue)
    corr_low, corr_high = fisher_interval(corr, len(run_metrics))

    cumulative_rows = []
    combination_rows = []
    for k in range(2, RUN_COUNT + 1):
        cumulative = predictions[:, :k].mean(axis=1)
        cumulative_rows.append(
            {
                "k": k,
                "runs": "+".join(run_names[:k]),
                "rmse_half_a": rmse(truth[mask_a], cumulative[mask_a]),
                "rmse_half_b": rmse(truth[mask_b], cumulative[mask_b]),
                "rmse_full": rmse(truth, cumulative),
            }
        )
        for combo in itertools.combinations(range(RUN_COUNT), k):
            averaged = predictions[:, combo].mean(axis=1)
            combination_rows.append(
                {
                    "k": k,
                    "runs": "+".join(run_names[index] for index in combo),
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
    report = {
        "scope": (
            "six independent private Kaggle dev593 OOF runs of the full "
            "feature/PF/LightGBM/CatBoost/Ridge path; stopped before submission cells"
        ),
        "inputs": inputs,
        "rows": int(len(base)),
        "wells": int(base["well"].nunique()),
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
            "rmse_half_a_sample_sd": float(run_metrics["rmse_half_a"].std(ddof=1)),
            "rmse_half_b_sample_sd": float(run_metrics["rmse_half_b"].std(ddof=1)),
            "rmse_full_sample_sd": float(run_metrics["rmse_full"].std(ddof=1)),
            "pearson_r": corr,
            "pearson_two_sided_p": p_value,
            "fisher_95_ci": [corr_low, corr_high],
            "n_run_pairs": RUN_COUNT,
        },
        "c2": {
            "single_rmse_mean": single_mean,
            "single_rmse_best_oracle": single_best,
            "all_six_mean_prediction_rmse": ensemble_all,
            "delta_all_six_vs_single_mean": ensemble_all - single_mean,
            "delta_all_six_vs_best_single": ensemble_all - single_best,
            "positive_vs_single_mean": ensemble_all < single_mean,
            "strict_positive_vs_best_single": ensemble_all < single_best,
        },
        "c_lockbox_access": "none",
        "competition_submission": "none",
        "confidence_and_falsification": {
            "measurement": "high for saved cloud output bytes and fixed dev593 split",
            "transfer": "limited by six runs and OOF-to-hidden distribution shift",
            "falsified_by": (
                "additional independent full-path runs materially changing the sign or "
                "interval of half-set correlation, or hidden-safe evidence reversing "
                "the prediction-averaging direction"
            ),
        },
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    run_metrics.to_csv(OUT_DIR / "round5_exact_c1_half_rmse.csv", index=False)
    cumulative.to_csv(OUT_DIR / "round5_exact_c2_cumulative_means.csv", index=False)
    combinations.to_csv(OUT_DIR / "round5_exact_c2_all_combinations.csv", index=False)
    combination_summary.to_csv(OUT_DIR / "round5_exact_c2_combination_summary.csv", index=False)
    (OUT_DIR / "round5_exact_c1_c2_analysis.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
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
