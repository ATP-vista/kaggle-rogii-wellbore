"""Fit the preregistered two-way control/Track-B blend on dev593 only."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold


ROOT = Path(__file__).resolve().parents[1]
DEV_MANIFEST = ROOT / "data" / "processed" / "C_DEVELOPMENT_WELLS_593.json"
DEFAULT_INPUT = (
    ROOT
    / "data"
    / "processed"
    / "track_b_decision_20260725_g32base82_final_aligned_rows.parquet"
)
EXPECTED_DEV_SHA = (
    "e7c6ed048b7f9e14f854c01bf978b8e7aee2bbc0673fbad448ac5e5d7d6463d0"
)
def _sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _well_sha(wells: list[str]) -> str:
    return hashlib.sha256(("\n".join(wells) + "\n").encode()).hexdigest()


def _rmse(truth: np.ndarray, prediction: np.ndarray) -> float:
    return float(np.sqrt(np.mean((truth - prediction) ** 2)))


def _fit_track_b_weight(
    truth: np.ndarray,
    control: np.ndarray,
    track_b: np.ndarray,
) -> float:
    """Return w in (1-w)*control + w*TrackB, clipped to [0, 1]."""
    direction = np.asarray(track_b, dtype=np.float64) - np.asarray(
        control, dtype=np.float64
    )
    target = np.asarray(truth, dtype=np.float64) - np.asarray(
        control, dtype=np.float64
    )
    denominator = float(direction @ direction)
    if denominator <= 1e-12:
        return 0.0
    return float(np.clip(float(direction @ target) / denominator, 0.0, 1.0))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument(
        "--rows",
        type=Path,
        default=ROOT
        / "data"
        / "processed"
        / "control_track_b_pair_dev593_strict_crossfit_rows.parquet",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=ROOT
        / "data"
        / "processed"
        / "control_track_b_pair_dev593_strict_report.json",
    )
    parser.add_argument("--seed", type=int, default=2026072501)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    for output in (args.rows, args.report):
        if output.exists():
            raise FileExistsError(f"refusing to overwrite: {output}")
        output.parent.mkdir(parents=True, exist_ok=True)

    dev = json.loads(DEV_MANIFEST.read_text(encoding="utf-8"))
    dev_wells = [str(well) for well in dev["well_ids"]]
    if (
        dev.get("status") != "development_only"
        or len(dev_wells) != 593
        or len(set(dev_wells)) != 593
        or _well_sha(dev_wells) != EXPECTED_DEV_SHA
    ):
        raise RuntimeError("authoritative dev593 boundary failed")

    columns = [
        "well",
        "row_id",
        "truth",
        "arnav_base_d_proxy",
        "track_b_global_u",
    ]
    frame = pd.read_parquet(args.input, columns=columns)
    actual_wells = set(frame["well"].astype(str))
    if actual_wells != set(dev_wells):
        raise RuntimeError("input is not exact dev593")
    if frame.duplicated(["well", "row_id"]).any():
        raise RuntimeError("duplicate dev593 row keys")
    if frame.isna().any().any():
        raise RuntimeError("non-finite values in pair input")

    truth = frame["truth"].to_numpy(dtype=np.float64)
    control = frame["arnav_base_d_proxy"].to_numpy(dtype=np.float64)
    track_b = frame["track_b_global_u"].to_numpy(dtype=np.float64)
    groups = frame["well"].astype(str).to_numpy()
    splitter = GroupKFold(n_splits=5, shuffle=True, random_state=args.seed)
    crossfit = np.full(len(frame), np.nan, dtype=np.float64)
    fold_reports: list[dict[str, object]] = []
    fold_weights: list[float] = []
    for fold, (train_indices, valid_indices) in enumerate(
        splitter.split(frame, truth, groups=groups)
    ):
        train_wells = set(groups[train_indices])
        valid_wells = set(groups[valid_indices])
        if train_wells & valid_wells:
            raise RuntimeError(f"well leakage in fold {fold}")
        weight = _fit_track_b_weight(
            truth[train_indices],
            control[train_indices],
            track_b[train_indices],
        )
        fold_weights.append(weight)
        crossfit[valid_indices] = (
            (1.0 - weight) * control[valid_indices]
            + weight * track_b[valid_indices]
        )
        fold_reports.append(
            {
                "fold": fold,
                "train_wells": len(train_wells),
                "valid_wells": len(valid_wells),
                "train_rows": len(train_indices),
                "valid_rows": len(valid_indices),
                "control_weight": 1.0 - weight,
                "track_b_weight": weight,
                "weight_sum": 1.0,
                "valid_control_rmse": _rmse(
                    truth[valid_indices], control[valid_indices]
                ),
                "valid_track_b_rmse": _rmse(
                    truth[valid_indices], track_b[valid_indices]
                ),
                "valid_blend_rmse": _rmse(
                    truth[valid_indices], crossfit[valid_indices]
                ),
            }
        )
    if not np.isfinite(crossfit).all():
        raise RuntimeError("cross-fitted pair prediction is non-finite")

    # Deployment convention: one bounded global constant with the coefficient
    # attached to the explicitly named candidate (Track B), matching the
    # project's existing ``pf_weight`` convention.  The arithmetic mean of the
    # five independently fitted training-fold weights is frozen; no LB or
    # lockbox feedback enters this constant.
    deployment_track_b_weight = float(np.mean(fold_weights))
    deployment_control_weight = 1.0 - deployment_track_b_weight
    fixed_prediction = (
        deployment_control_weight * control
        + deployment_track_b_weight * track_b
    )
    row_output = frame.copy()
    row_output["cross_fitted_pair"] = crossfit.astype(np.float32)
    row_output.to_parquet(args.rows, index=False, compression="zstd")

    report = {
        "source_labels": {
            "local_metrics": "[自测]",
            "control_rows": "[自测][代理]",
        },
        "scope": {
            "development_wells": int(frame["well"].nunique()),
            "development_rows": int(len(frame)),
            "development_well_ids_sha256": EXPECTED_DEV_SHA,
            "lockbox_manifest_opened_or_parsed": False,
            "lockbox_wells_or_rows_loaded_scored": 0,
            "duplicate_keys": 0,
            "nan_counts": {
                column: int(frame[column].isna().sum())
                for column in columns
            },
        },
        "formula": (
            "blend = (1 - TRACK_B_WEIGHT) * control "
            "+ TRACK_B_WEIGHT * track_b"
        ),
        "weight_convention": {
            "project_reference": (
                "src/postprocess.py blend_trajectories: the explicitly named "
                "candidate coefficient is clipped to [0,1]"
            ),
            "fit": (
                "closed-form least-squares two-component simplex weight on "
                "each GroupKFold training partition, clipped to [0,1]"
            ),
            "deployment_rule": (
                "arithmetic mean of the five training-fold Track-B weights; "
                "fixed before any notebook/LB result"
            ),
        },
        "parameters": {
            "folds": 5,
            "groupkfold_seed": args.seed,
            "track_b_parameters": "unchanged fixed Track-B global-U parameters",
        },
        "folds": fold_reports,
        "deployment": {
            "TRACK_B_WEIGHT": deployment_track_b_weight,
            "CONTROL_WEIGHT": deployment_control_weight,
            "weight_sum": (
                deployment_track_b_weight + deployment_control_weight
            ),
        },
        "metrics": {
            "control_pooled_rmse": _rmse(truth, control),
            "track_b_pooled_rmse": _rmse(truth, track_b),
            "cross_fitted_pair_pooled_rmse": _rmse(truth, crossfit),
            "cross_fitted_gain_vs_control_ft": (
                _rmse(truth, control) - _rmse(truth, crossfit)
            ),
            "fixed_deployment_weight_dev593_rmse_diagnostic_only": _rmse(
                truth, fixed_prediction
            ),
            "error_correlation_rho": float(
                np.corrcoef(truth - control, truth - track_b)[0, 1]
            ),
        },
        "sources": {
            "input": str(args.input),
            "input_sha256": _sha256(args.input),
            "development_manifest": str(DEV_MANIFEST),
            "development_manifest_sha256": _sha256(DEV_MANIFEST),
            "script": str(Path(__file__).resolve()),
            "script_sha256": _sha256(Path(__file__).resolve()),
            "rows": str(args.rows),
            "rows_sha256": _sha256(args.rows),
        },
        "safety": {
            "third_party_pickle_loaded": False,
            "leaderboard_used_for_fit": False,
            "track_b_retuned": False,
            "c_lockbox_status": (
                "NOT OPENED OR PARSED; 0 raw wells, predictions, truths, or "
                "rows loaded/scored"
            ),
        },
    }
    args.report.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True), flush=True)
    print(f"wrote {args.rows}")
    print(f"wrote {args.report}")


if __name__ == "__main__":
    main()
