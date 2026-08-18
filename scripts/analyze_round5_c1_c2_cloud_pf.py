#!/usr/bin/env python3
"""Analyze six private natural-RNG R8 PF-component runs on dev593."""

from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm, pearsonr


ROOT = Path(__file__).resolve().parents[1]
RUN_ROOT = (
    ROOT
    / "docs/control_runs/2026-07-29/round5_best_of_n_dev593/private_pf_replays"
)
OUT_DIR = RUN_ROOT / "cloud_analysis"
RUN_NUMBERS = (2, 3, 4, 5, 6, 7)
RUN_COUNT = len(RUN_NUMBERS)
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


def fisher_interval(r: float, n: int) -> list[float]:
    if n <= 3 or not np.isfinite(r):
        return [float("nan"), float("nan")]
    clipped = float(np.clip(r, -0.999999999, 0.999999999))
    z = np.arctanh(clipped)
    half = norm.ppf(0.975) / np.sqrt(n - 3)
    return [float(np.tanh(z - half)), float(np.tanh(z + half))]


def load_runs() -> tuple[pd.DataFrame, dict[str, np.ndarray], list[dict[str, object]]]:
    base: pd.DataFrame | None = None
    ancc_runs: list[np.ndarray] = []
    z_runs: list[np.ndarray] = []
    inputs: list[dict[str, object]] = []
    for run_number in RUN_NUMBERS:
        path = (
            RUN_ROOT
            / f"run{run_number}/kaggle_output_v1/round5_c1_pf_predictions.parquet"
        )
        if not path.exists():
            raise FileNotFoundError(path)
        frame = pd.read_parquet(path).sort_values(["well", "row_id"]).reset_index(drop=True)
        frame["well"] = frame["well"].astype(str)
        required = {
            "well", "row_id", "truth", "pf_ancc", "pf_z", "last_known_tvt", "md_since"
        }
        if set(frame.columns) != required:
            raise RuntimeError(f"run {run_number}: unexpected columns {list(frame.columns)}")
        if frame["well"].nunique() != 593 or frame.duplicated(["well", "row_id"]).any():
            raise RuntimeError(f"run {run_number}: invalid dev593 row keys")
        if frame.drop(columns=["well"]).isna().any().any():
            raise RuntimeError(f"run {run_number}: NaN output")
        if base is None:
            base = frame[["well", "row_id", "truth", "last_known_tvt", "md_since"]].copy()
        else:
            if not frame[["well", "row_id"]].equals(base[["well", "row_id"]]):
                raise RuntimeError(f"run {run_number}: row keys differ")
            for column in ("truth", "last_known_tvt", "md_since"):
                if not np.array_equal(
                    frame[column].to_numpy(np.float32),
                    base[column].to_numpy(np.float32),
                ):
                    raise RuntimeError(f"run {run_number}: stable column {column} differs")
        ancc_runs.append(frame["pf_ancc"].to_numpy(np.float64))
        z_runs.append(frame["pf_z"].to_numpy(np.float64))
        summary_path = path.with_name("round5_c1_pf_summary.json")
        inputs.append(
            {
                "run": run_number,
                "path": str(path.relative_to(ROOT)),
                "sha256": sha256(path),
                "summary": json.loads(summary_path.read_text()),
            }
        )
    assert base is not None
    return base, {"pf_ancc": np.column_stack(ancc_runs), "pf_z": np.column_stack(z_runs)}, inputs


def analyze_component(
    name: str,
    truth: np.ndarray,
    predictions: np.ndarray,
    mask_a: np.ndarray,
    mask_b: np.ndarray,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, object]]:
    run_names = [f"run_{index:02d}" for index in RUN_NUMBERS]
    run_rows = []
    for index, run_name in enumerate(run_names):
        pred = predictions[:, index]
        run_rows.append(
            {
                "run": run_name,
                "rmse_half_a": rmse(truth[mask_a], pred[mask_a]),
                "rmse_half_b": rmse(truth[mask_b], pred[mask_b]),
                "rmse_full": rmse(truth, pred),
            }
        )
    run_metrics = pd.DataFrame(run_rows)
    corr_result = pearsonr(run_metrics["rmse_half_a"], run_metrics["rmse_half_b"])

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
    combo_summary = (
        combinations.groupby("k", as_index=False)
        .agg(
            n_combinations=("rmse_full", "size"),
            rmse_full_mean=("rmse_full", "mean"),
            rmse_full_sd=("rmse_full", "std"),
            rmse_full_min=("rmse_full", "min"),
            rmse_full_max=("rmse_full", "max"),
        )
        .fillna({"rmse_full_sd": 0.0})
    )
    single_best = float(run_metrics["rmse_full"].min())
    single_mean = float(run_metrics["rmse_full"].mean())
    all_six = float(cumulative.loc[cumulative["k"].idxmax(), "rmse_full"])
    corr = float(corr_result.statistic)
    summary = {
        "component": name,
        "c1": {
            "rmse_half_a_sample_sd": float(run_metrics["rmse_half_a"].std(ddof=1)),
            "rmse_half_b_sample_sd": float(run_metrics["rmse_half_b"].std(ddof=1)),
            "rmse_full_sample_sd": float(run_metrics["rmse_full"].std(ddof=1)),
            "pearson_r": corr,
            "pearson_two_sided_p": float(corr_result.pvalue),
            "fisher_95_ci": fisher_interval(corr, RUN_COUNT),
            "n_run_pairs": RUN_COUNT,
        },
        "c2": {
            "single_rmse_mean": single_mean,
            "single_rmse_best_oracle": single_best,
            "all_six_mean_prediction_rmse": all_six,
            "delta_all_six_vs_single_mean": all_six - single_mean,
            "delta_all_six_vs_best_single": all_six - single_best,
            "positive_vs_single_mean": all_six < single_mean,
            "strict_positive_vs_best_single": all_six < single_best,
        },
    }
    return run_metrics, cumulative, combinations, combo_summary, summary


def main() -> None:
    base, components, inputs = load_runs()
    wells = sorted(base["well"].unique())
    rng = np.random.default_rng(SPLIT_SEED)
    permuted = [str(value) for value in rng.permutation(wells)]
    split_at = len(permuted) // 2
    half_a_wells = sorted(permuted[:split_at])
    half_b_wells = sorted(permuted[split_at:])
    if set(half_a_wells) & set(half_b_wells):
        raise RuntimeError("half-set overlap")
    well_values = base["well"].to_numpy()
    mask_a = np.isin(well_values, half_a_wells)
    mask_b = ~mask_a
    truth = base["truth"].to_numpy(np.float64)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    component_summaries = {}
    for name, predictions in components.items():
        run_metrics, cumulative, combinations, combo_summary, summary = analyze_component(
            name, truth, predictions, mask_a, mask_b
        )
        run_metrics.to_csv(OUT_DIR / f"{name}_c1_half_rmse.csv", index=False)
        cumulative.to_csv(OUT_DIR / f"{name}_c2_cumulative_means.csv", index=False)
        combinations.to_csv(OUT_DIR / f"{name}_c2_all_combinations.csv", index=False)
        combo_summary.to_csv(OUT_DIR / f"{name}_c2_combination_summary.csv", index=False)
        component_summaries[name] = summary
        print(f"===== {name} RUNS =====")
        print(run_metrics.to_string(index=False))
        print(f"===== {name} CUMULATIVE =====")
        print(cumulative.to_string(index=False))

    report = {
        "scope": (
            "six independent private Kaggle executions of the exact unseeded R8 "
            "run_pf_ancc/run_pf_z core on dev593; PF component only, not full-path C1"
        ),
        "inputs": inputs,
        "rows": int(len(base)),
        "wells": int(base["well"].nunique()),
        "split": {
            "seed": SPLIT_SEED,
            "half_a_wells": len(half_a_wells),
            "half_b_wells": len(half_b_wells),
            "half_a_rows": int(mask_a.sum()),
            "half_b_rows": int(mask_b.sum()),
            "half_a_well_ids_sha256": id_sha(half_a_wells),
            "half_b_well_ids_sha256": id_sha(half_b_wells),
        },
        "components": component_summaries,
        "c_lockbox_access": "none",
        "competition_submission": "none",
        "confidence_and_falsification": {
            "measurement": "high for saved PF cloud bytes and fixed split",
            "transfer": (
                "limited because deterministic and learned full-path layers are absent"
            ),
            "falsified_by": (
                "six valid full-path dev593 OOF runs giving materially different "
                "half-set correlation or averaging direction"
            ),
        },
    }
    (OUT_DIR / "round5_cloud_pf_c1_c2_analysis.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
