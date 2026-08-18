"""Unified nine-item validation report for ROGII candidates.

The default path excludes the sealed C-lockbox wells.  This module does not
open the lockbox; opening requires the separately preregistered one-time
procedure and an immutable opening record.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LOCKBOX = ROOT / "data" / "processed" / "C_LOCKBOX_DO_NOT_PEEK.json"
CATASTROPHIC_RMSE_FT = 20.0
DEFAULT_MINIMUM_GAIN_FT = 0.15
DEFAULT_MAXIMUM_CONTROL_ERROR_CORRELATION = 0.85


def _rmse_from_sse(sse: float, rows: int) -> float:
    if rows <= 0:
        raise ValueError("RMSE requires at least one row")
    return float(np.sqrt(sse / rows))


def _rmse(truth: np.ndarray, prediction: np.ndarray) -> float:
    return _rmse_from_sse(float(np.sum((truth - prediction) ** 2)), len(truth))


def _load_lockbox_wells(path: Path | None) -> set[str]:
    if path is None:
        return set()
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("status") != "sealed":
        raise RuntimeError(f"expected sealed lockbox manifest: {path}")
    wells = {str(well) for well in manifest.get("well_ids", [])}
    if len(wells) != int(manifest.get("lockbox_wells", -1)):
        raise RuntimeError(f"lockbox well count mismatch: {path}")
    return wells


def _validate_frame(
    frame: pd.DataFrame,
    *,
    required_columns: list[str],
) -> None:
    missing = sorted(set(required_columns) - set(frame.columns))
    if missing:
        raise ValueError(f"candidate frame is missing columns: {missing}")
    if frame.empty:
        raise ValueError("candidate frame is empty")
    for column in required_columns:
        if column == "well":
            continue
        values = pd.to_numeric(frame[column], errors="coerce").to_numpy(dtype=float)
        if not np.isfinite(values).all():
            raise ValueError(f"column {column!r} contains non-finite values")


def _per_well_errors(
    frame: pd.DataFrame,
    *,
    truth_col: str,
    candidate_col: str,
    baseline_col: str,
) -> pd.DataFrame:
    rows = []
    for well, group in frame.groupby("well", sort=False):
        truth = group[truth_col].to_numpy(dtype=float)
        candidate = group[candidate_col].to_numpy(dtype=float)
        baseline = group[baseline_col].to_numpy(dtype=float)
        candidate_sse = float(np.sum((truth - candidate) ** 2))
        baseline_sse = float(np.sum((truth - baseline) ** 2))
        rows.append(
            {
                "well": str(well),
                "rows": len(group),
                "candidate_sse": candidate_sse,
                "baseline_sse": baseline_sse,
                "candidate_rmse": _rmse_from_sse(candidate_sse, len(group)),
                "baseline_rmse": _rmse_from_sse(baseline_sse, len(group)),
            }
        )
    return pd.DataFrame(rows)


def _bootstrap_improvement(
    per_well: pd.DataFrame,
    *,
    iterations: int,
    seed: int,
) -> dict[str, Any]:
    if iterations <= 0:
        raise ValueError("bootstrap iterations must be positive")
    rng = np.random.default_rng(seed)
    candidate_sse = per_well["candidate_sse"].to_numpy(dtype=float)
    baseline_sse = per_well["baseline_sse"].to_numpy(dtype=float)
    rows = per_well["rows"].to_numpy(dtype=int)
    improvements = np.empty(iterations, dtype=float)
    for iteration in range(iterations):
        sample = rng.integers(0, len(per_well), size=len(per_well))
        sampled_rows = int(np.sum(rows[sample]))
        candidate_rmse = _rmse_from_sse(
            float(np.sum(candidate_sse[sample])),
            sampled_rows,
        )
        baseline_rmse = _rmse_from_sse(
            float(np.sum(baseline_sse[sample])),
            sampled_rows,
        )
        improvements[iteration] = baseline_rmse - candidate_rmse
    return {
        "definition": "baseline pooled RMSE minus candidate pooled RMSE",
        "iterations": int(iterations),
        "seed": int(seed),
        "mean_ft": float(np.mean(improvements)),
        "ci95_ft": [
            float(np.quantile(improvements, 0.025)),
            float(np.quantile(improvements, 0.975)),
        ],
    }


def _tail_report(
    per_well: pd.DataFrame,
    *,
    catastrophic_threshold: float,
) -> dict[str, Any]:
    worst_count = max(1, int(math.ceil(0.10 * len(per_well))))
    sorted_wells = per_well.sort_values("candidate_sse", ascending=False)
    total_sse = float(sorted_wells["candidate_sse"].sum())
    worst_sse = float(sorted_wells.head(worst_count)["candidate_sse"].sum())
    candidate_catastrophic = int(
        (per_well["candidate_rmse"] >= catastrophic_threshold).sum()
    )
    baseline_catastrophic = int(
        (per_well["baseline_rmse"] >= catastrophic_threshold).sum()
    )
    return {
        "top_10_percent_wells": worst_count,
        "top_10_percent_sse_share": worst_sse / total_sse if total_sse > 0 else 0.0,
        "catastrophic_threshold_rmse_ft": float(catastrophic_threshold),
        "candidate_catastrophic_wells": candidate_catastrophic,
        "baseline_catastrophic_wells": baseline_catastrophic,
        "catastrophic_count_increased": candidate_catastrophic
        > baseline_catastrophic,
    }


def _error_correlation(
    truth: np.ndarray,
    candidate: np.ndarray,
    control: np.ndarray,
) -> float:
    candidate_error = truth - candidate
    control_error = truth - control
    if np.std(candidate_error) <= 1e-12 or np.std(control_error) <= 1e-12:
        return float("nan")
    return float(np.corrcoef(candidate_error, control_error)[0, 1])


def _cross_fitted_blend(
    frame: pd.DataFrame,
    *,
    truth_col: str,
    candidate_col: str,
    control_col: str,
    folds: int,
    seed: int,
) -> dict[str, Any]:
    wells = frame["well"].astype(str).to_numpy()
    unique_wells = np.unique(wells)
    if len(unique_wells) < 2:
        raise ValueError("cross-fitted blend requires at least two wells")
    folds = min(folds, len(unique_wells))
    splitter = GroupKFold(
        n_splits=folds,
        shuffle=True,
        random_state=seed,
    )
    truth = frame[truth_col].to_numpy(dtype=float)
    candidate = frame[candidate_col].to_numpy(dtype=float)
    control = frame[control_col].to_numpy(dtype=float)
    blended = np.full(len(frame), np.nan, dtype=float)
    fold_weights: list[float] = []
    for train_indices, valid_indices in splitter.split(frame, groups=wells):
        difference = candidate[train_indices] - control[train_indices]
        target = truth[train_indices] - control[train_indices]
        denominator = float(np.sum(difference**2))
        weight = (
            0.0
            if denominator <= 1e-12
            else float(np.clip(np.sum(difference * target) / denominator, 0.0, 1.0))
        )
        fold_weights.append(weight)
        blended[valid_indices] = (
            weight * candidate[valid_indices]
            + (1.0 - weight) * control[valid_indices]
        )
    if not np.isfinite(blended).all():
        raise RuntimeError("cross-fitted blend produced incomplete predictions")
    control_rmse = _rmse(truth, control)
    candidate_rmse = _rmse(truth, candidate)
    blend_rmse = _rmse(truth, blended)
    return {
        "definition": (
            "Non-negative scalar candidate/control weight fitted on other wells "
            "and applied to each held-out GroupKFold fold."
        ),
        "folds": int(folds),
        "seed": int(seed),
        "candidate_weight_by_fold": fold_weights,
        "control_rmse": control_rmse,
        "candidate_rmse": candidate_rmse,
        "cross_fitted_blend_rmse": blend_rmse,
        "gain_vs_best_component_ft": min(control_rmse, candidate_rmse) - blend_rmse,
    }


def report_candidate(
    frame: pd.DataFrame,
    *,
    candidate_name: str,
    candidate_col: str,
    baseline_col: str,
    truth_col: str = "truth",
    control_col: str | None = None,
    lockbox_path: Path | None = DEFAULT_LOCKBOX,
    bootstrap_iterations: int = 2_000,
    seed: int = 20260725,
    catastrophic_threshold: float = CATASTROPHIC_RMSE_FT,
    minimum_gain_ft: float = DEFAULT_MINIMUM_GAIN_FT,
    maximum_control_error_correlation: float = (
        DEFAULT_MAXIMUM_CONTROL_ERROR_CORRELATION
    ),
    runtime: dict[str, Any] | None = None,
    hyperparameter_sources: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Return the preregistered report without opening the C-lockbox."""

    required = ["well", truth_col, candidate_col, baseline_col]
    if control_col is not None:
        required.append(control_col)
    _validate_frame(frame, required_columns=required)
    working = frame.copy()
    working["well"] = working["well"].astype(str)
    lockbox_wells = _load_lockbox_wells(lockbox_path)
    lockbox_rows_present = int(working["well"].isin(lockbox_wells).sum())
    development = working.loc[~working["well"].isin(lockbox_wells)].copy()
    if development.empty:
        raise ValueError("no development rows remain after sealing C-lockbox")

    truth = development[truth_col].to_numpy(dtype=float)
    candidate = development[candidate_col].to_numpy(dtype=float)
    baseline = development[baseline_col].to_numpy(dtype=float)
    per_well = _per_well_errors(
        development,
        truth_col=truth_col,
        candidate_col=candidate_col,
        baseline_col=baseline_col,
    )
    candidate_rmse = _rmse(truth, candidate)
    baseline_rmse = _rmse(truth, baseline)
    improvement = baseline_rmse - candidate_rmse
    bootstrap = _bootstrap_improvement(
        per_well,
        iterations=bootstrap_iterations,
        seed=seed,
    )
    tail = _tail_report(
        per_well,
        catastrophic_threshold=catastrophic_threshold,
    )

    correlation: float | None = None
    blend: dict[str, Any] | None = None
    if control_col is not None:
        control = development[control_col].to_numpy(dtype=float)
        correlation_value = _error_correlation(truth, candidate, control)
        correlation = (
            correlation_value if np.isfinite(correlation_value) else None
        )
        blend = _cross_fitted_blend(
            development,
            truth_col=truth_col,
            candidate_col=candidate_col,
            control_col=control_col,
            folds=5,
            seed=seed,
        )

    runtime_report = {
        "runtime_seconds": None,
        "peak_memory_mb": None,
        "failed_wells": None,
        "fallback_count": None,
        "within_kaggle_9h": None,
    }
    if runtime:
        runtime_report.update(runtime)
    ci_lower = float(bootstrap["ci95_ft"][0])
    gates = {
        "minimum_gain_pass": improvement >= minimum_gain_ft,
        "bootstrap_ci_pass": ci_lower > 0.0,
        "catastrophic_count_pass": not tail["catastrophic_count_increased"],
        "control_correlation_pass": (
            None
            if control_col is None or correlation is None
            else correlation <= maximum_control_error_correlation
        ),
        "runtime_pass": runtime_report["within_kaggle_9h"],
    }
    required_gate_values = [value for value in gates.values() if value is not None]
    ready_for_lockbox = (
        control_col is not None
        and runtime_report["within_kaggle_9h"] is True
        and all(required_gate_values)
    )
    report: dict[str, Any] = {
        "source_label": "[自测]",
        "candidate": candidate_name,
        "scope": {
            "development_wells": int(per_well["well"].nunique()),
            "development_rows": int(len(development)),
            "sealed_lockbox_wells": len(lockbox_wells),
            "lockbox_rows_excluded": lockbox_rows_present,
        },
        "1_pooled_oof_rmse": {
            "candidate": candidate_rmse,
            "baseline": baseline_rmse,
            "improvement_ft": improvement,
            "all_773_wells": "SEALED / NA until the one-time C opening",
        },
        "2_well_bootstrap_95ci": bootstrap,
        "3_c_lockbox": {
            "status": "SEALED",
            "result": None,
            "ready_to_open": ready_for_lockbox,
        },
        "4_tail_concentration": {
            "top_10_percent_wells": tail["top_10_percent_wells"],
            "top_10_percent_sse_share": tail["top_10_percent_sse_share"],
        },
        "5_catastrophic_wells": {
            key: value
            for key, value in tail.items()
            if key not in {"top_10_percent_wells", "top_10_percent_sse_share"}
        },
        "6_control_error_correlation": {
            "control_column": control_col,
            "rho": correlation,
            "maximum_allowed": maximum_control_error_correlation,
        },
        "7_implementable_linear_blend": blend,
        "8_runtime_and_failures": runtime_report,
        "9_hyperparameter_sources": hyperparameter_sources or {},
        "retention_gates": {
            "minimum_gain_ft": minimum_gain_ft,
            **gates,
            "ready_for_one_time_lockbox": ready_for_lockbox,
        },
    }
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frame", type=Path)
    parser.add_argument("--candidate-name", required=True)
    parser.add_argument("--candidate-col", required=True)
    parser.add_argument("--baseline-col", required=True)
    parser.add_argument("--truth-col", default="truth")
    parser.add_argument("--control-col")
    parser.add_argument("--lockbox", type=Path, default=DEFAULT_LOCKBOX)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--bootstrap-iterations", type=int, default=2_000)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.frame.suffix == ".pkl":
        frame = pd.read_pickle(args.frame)
    elif args.frame.suffix == ".csv":
        frame = pd.read_csv(args.frame)
    else:
        raise ValueError("candidate frame must be .pkl or .csv")
    report = report_candidate(
        frame,
        candidate_name=args.candidate_name,
        candidate_col=args.candidate_col,
        baseline_col=args.baseline_col,
        truth_col=args.truth_col,
        control_col=args.control_col,
        lockbox_path=args.lockbox,
        bootstrap_iterations=args.bootstrap_iterations,
    )
    rendered = json.dumps(report, indent=2, sort_keys=True)
    print(rendered)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
        print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
