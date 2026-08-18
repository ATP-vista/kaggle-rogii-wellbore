"""Compare Gate3, bounded global-U, and arnav base+d on exact dev593 rows."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.model_selection import GroupKFold


ROOT = Path(__file__).resolve().parents[1]
DEV_MANIFEST = ROOT / "data" / "processed" / "C_DEVELOPMENT_WELLS_593.json"
LOCKBOX_MANIFEST = ROOT / "data" / "processed" / "C_LOCKBOX_DO_NOT_PEEK.json"
EXPECTED_DEV_SHA256 = (
    "e7c6ed048b7f9e14f854c01bf978b8e7aee2bbc0673fbad448ac5e5d7d6463d0"
)
EXPECTED_LOCKBOX_SHA256 = (
    "3e7d5e6b218178f7fd40d16e517ac220467f099cfc60b64f8e44696b2bacb2c5"
)
COMPONENTS = ("gate3", "track_b_global_u", "arnav_base_d_proxy")


def _sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _well_ids_sha256(wells: list[str]) -> str:
    return hashlib.sha256(("\n".join(wells) + "\n").encode()).hexdigest()


def _load_boundary() -> tuple[set[str], set[str]]:
    development = json.loads(DEV_MANIFEST.read_text(encoding="utf-8"))
    lockbox = json.loads(LOCKBOX_MANIFEST.read_text(encoding="utf-8"))
    dev = [str(well) for well in development["well_ids"]]
    sealed = [str(well) for well in lockbox["well_ids"]]
    if (
        development.get("status") != "development_only"
        or lockbox.get("status") != "sealed"
        or len(dev) != 593
        or len(set(dev)) != 593
        or len(set(sealed)) != 180
        or set(dev) & set(sealed)
        or _well_ids_sha256(dev) != EXPECTED_DEV_SHA256
        or _well_ids_sha256(sealed) != EXPECTED_LOCKBOX_SHA256
    ):
        raise RuntimeError("authoritative dev593/C-lockbox boundary failed")
    return set(dev), set(sealed)


def _assert_component(
    frame: pd.DataFrame,
    *,
    prediction: str,
    dev_wells: set[str],
    lockbox_wells: set[str],
) -> None:
    actual = set(frame["well"].astype(str))
    if actual != dev_wells:
        raise RuntimeError(
            f"{prediction} well membership mismatch: "
            f"missing={len(dev_wells - actual)} extra={len(actual - dev_wells)}"
        )
    if actual & lockbox_wells:
        raise RuntimeError(f"{prediction} contains sealed C-lockbox wells")
    if frame.duplicated(["well", "row_id"]).any():
        raise RuntimeError(f"{prediction} contains duplicate row keys")
    if frame[["truth", prediction]].isna().any().any():
        raise RuntimeError(f"{prediction} contains NaN")


def _rmse(truth: np.ndarray, prediction: np.ndarray) -> float:
    return float(np.sqrt(np.mean((truth - prediction) ** 2)))


def _error_correlation(
    truth: np.ndarray, left: np.ndarray, right: np.ndarray
) -> float:
    return float(np.corrcoef(truth - left, truth - right)[0, 1])


def _simplex_weights(predictions: np.ndarray, truth: np.ndarray) -> np.ndarray:
    x = np.asarray(predictions, dtype=np.float64)
    y = np.asarray(truth, dtype=np.float64)
    gram = x.T @ x / len(x)
    target = x.T @ y / len(x)

    def objective(weights: np.ndarray) -> float:
        return float(weights @ gram @ weights - 2.0 * target @ weights)

    def gradient(weights: np.ndarray) -> np.ndarray:
        return 2.0 * gram @ weights - 2.0 * target

    result = minimize(
        objective,
        np.full(x.shape[1], 1.0 / x.shape[1]),
        jac=gradient,
        method="SLSQP",
        bounds=[(0.0, 1.0)] * x.shape[1],
        constraints={
            "type": "eq",
            "fun": lambda weights: float(weights.sum() - 1.0),
            "jac": lambda weights: np.ones_like(weights),
        },
        options={"ftol": 1e-12, "maxiter": 500},
    )
    if not result.success:
        raise RuntimeError(f"simplex blend fit failed: {result.message}")
    weights = np.clip(np.asarray(result.x, dtype=float), 0.0, 1.0)
    weights /= weights.sum()
    if abs(float(weights.sum()) - 1.0) > 1e-10:
        raise RuntimeError("simplex weights do not sum to one")
    return weights


def _cross_fitted_blend(
    frame: pd.DataFrame,
    *,
    seed: int,
) -> tuple[np.ndarray, list[dict[str, Any]]]:
    truth = frame["truth"].to_numpy(dtype=float)
    matrix = frame.loc[:, COMPONENTS].to_numpy(dtype=float)
    groups = frame["well"].astype(str).to_numpy()
    splitter = GroupKFold(n_splits=5, shuffle=True, random_state=seed)
    prediction = np.full(len(frame), np.nan, dtype=float)
    reports: list[dict[str, Any]] = []
    for fold, (train_indices, valid_indices) in enumerate(
        splitter.split(matrix, truth, groups=groups)
    ):
        weights = _simplex_weights(matrix[train_indices], truth[train_indices])
        prediction[valid_indices] = matrix[valid_indices] @ weights
        train_wells = set(groups[train_indices])
        valid_wells = set(groups[valid_indices])
        if train_wells & valid_wells:
            raise RuntimeError(f"blend GroupKFold well leakage in fold {fold}")
        fold_report = {
            "fold": fold,
            "train_wells": len(train_wells),
            "valid_wells": len(valid_wells),
            "train_rows": len(train_indices),
            "valid_rows": len(valid_indices),
            "weights": {
                component: float(weight)
                for component, weight in zip(COMPONENTS, weights, strict=True)
            },
            "weight_sum": float(weights.sum()),
            "validation_rmse": {
                component: _rmse(
                    truth[valid_indices],
                    matrix[valid_indices, position],
                )
                for position, component in enumerate(COMPONENTS)
            },
            "blend_rmse": _rmse(
                truth[valid_indices], prediction[valid_indices]
            ),
        }
        print(json.dumps(fold_report, sort_keys=True), flush=True)
        reports.append(fold_report)
    if not np.isfinite(prediction).all():
        raise RuntimeError("cross-fitted blend has non-finite rows")
    return prediction, reports


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--gate3",
        type=Path,
        default=ROOT
        / "data"
        / "processed"
        / "track_b_decision_20260725_gate3_rows.parquet",
    )
    parser.add_argument(
        "--global-u",
        type=Path,
        default=ROOT
        / "data"
        / "processed"
        / "track_b_decision_20260725_global_u_rows.parquet",
    )
    parser.add_argument(
        "--arnav",
        type=Path,
        default=ROOT
        / "docs"
        / "control_audit"
        / "2026-07-25"
        / "track_b_decision_arnav_base_d_proxy_dev593.parquet",
    )
    parser.add_argument(
        "--rows",
        type=Path,
        default=ROOT
        / "data"
        / "processed"
        / "track_b_decision_20260725_aligned_rows.parquet",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=ROOT
        / "data"
        / "processed"
        / "track_b_decision_20260725_report.json",
    )
    parser.add_argument(
        "--checksums",
        type=Path,
        default=ROOT
        / "data"
        / "processed"
        / "track_b_decision_20260725_sha256.json",
    )
    parser.add_argument("--seed", type=int, default=2026072501)
    parser.add_argument("--retention-threshold", type=float, default=0.15)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    for output in (args.rows, args.report, args.checksums):
        if output.exists():
            raise FileExistsError(f"refusing to overwrite: {output}")
        output.parent.mkdir(parents=True, exist_ok=True)
    dev_wells, lockbox_wells = _load_boundary()

    gate3 = pd.read_parquet(args.gate3).rename(columns={"gate3": "gate3"})
    global_u = pd.read_parquet(args.global_u).rename(
        columns={"global_u": "track_b_global_u"}
    )
    arnav = pd.read_parquet(args.arnav).rename(
        columns={"ytrue": "truth", "control_tvt": "arnav_base_d_proxy"}
    )
    _assert_component(
        gate3,
        prediction="gate3",
        dev_wells=dev_wells,
        lockbox_wells=lockbox_wells,
    )
    _assert_component(
        global_u,
        prediction="track_b_global_u",
        dev_wells=dev_wells,
        lockbox_wells=lockbox_wells,
    )
    _assert_component(
        arnav,
        prediction="arnav_base_d_proxy",
        dev_wells=dev_wells,
        lockbox_wells=lockbox_wells,
    )

    merged = gate3.merge(
        global_u,
        on=["well", "row_id"],
        how="inner",
        validate="one_to_one",
        suffixes=("_gate3", "_global"),
    ).merge(
        arnav,
        on=["well", "row_id"],
        how="inner",
        validate="one_to_one",
    )
    expected_rows = len(gate3)
    if len(merged) != expected_rows or len(global_u) != expected_rows or len(arnav) != expected_rows:
        raise RuntimeError(
            f"same-row alignment failed: gate3={len(gate3)} "
            f"global_u={len(global_u)} arnav={len(arnav)} merged={len(merged)}"
        )
    truth_columns = ["truth_gate3", "truth_global", "truth"]
    truth_matrix = merged.loc[:, truth_columns].to_numpy(dtype=float)
    max_truth_delta = float(
        np.max(np.abs(truth_matrix - truth_matrix[:, [0]]), initial=0.0)
    )
    if max_truth_delta > 1e-4:
        raise RuntimeError(f"truth mismatch across components: {max_truth_delta}")
    merged = merged.drop(columns=truth_columns[1:]).rename(
        columns={"truth_gate3": "truth"}
    )
    if set(merged["well"].astype(str)) != dev_wells:
        raise RuntimeError("aligned frame is not exact dev593")

    truth = merged["truth"].to_numpy(dtype=float)
    metrics = {
        component: _rmse(truth, merged[component].to_numpy(dtype=float))
        for component in COMPONENTS
    }
    correlations: dict[str, float] = {}
    for left_index, left in enumerate(COMPONENTS):
        for right in COMPONENTS[left_index + 1 :]:
            correlations[f"{left}__{right}"] = _error_correlation(
                truth,
                merged[left].to_numpy(dtype=float),
                merged[right].to_numpy(dtype=float),
            )

    blend, fold_reports = _cross_fitted_blend(merged, seed=args.seed)
    merged["cross_fitted_blend"] = blend.astype(np.float32)
    blend_rmse = _rmse(truth, blend)
    gain_vs_gate3 = metrics["gate3"] - blend_rmse
    retain = gain_vs_gate3 >= args.retention_threshold
    decision = (
        "KEEP Track B under the preregistered development gate"
        if retain
        else "DO NOT KEEP Track B; no tuning rescue is permitted"
    )
    merged.to_parquet(args.rows, index=False, compression="zstd")
    report = {
        "source_labels": {
            "all_local_metrics": "[自测]",
            "arnav_notebook_background": "[公开]",
            "arnav_base_d_local_rows": "[自测][代理]",
        },
        "scope": {
            "development_wells": int(merged["well"].nunique()),
            "development_rows": int(len(merged)),
            "development_well_ids_sha256": EXPECTED_DEV_SHA256,
            "sealed_lockbox_wells": len(lockbox_wells),
            "lockbox_wells_loaded_or_scored": 0,
            "same_row_alignment": True,
            "max_abs_truth_delta": max_truth_delta,
            "duplicate_keys": int(merged.duplicated(["well", "row_id"]).sum()),
            "nan_counts": {
                column: int(merged[column].isna().sum())
                for column in ("truth", *COMPONENTS, "cross_fitted_blend")
            },
        },
        "components": {
            "gate3": "[自测] G3.2 retrained as strict 5-fold dev593 OOF",
            "track_b_global_u": (
                "[自测] fixed bounded noncausal global-U parameters"
            ),
            "arnav_base_d_proxy": (
                "[自测][代理] base+d Ridge/PF branch immediately after "
                "apply_pp; not the final public submission stack"
            ),
        },
        "public_background": {
            "source_label": "[公开]",
            "notebook": "arnavsalkade/rogii-public-6-451-base",
            "note": (
                "Public-notebook identity only. No public leaderboard number "
                "is used as a local component metric or retention criterion."
            ),
        },
        "pooled_rmse": metrics,
        "error_correlations_rho": correlations,
        "cross_fitted_blend": {
            "definition": (
                "5-fold well-GroupKFold; each fold fits one global nonnegative "
                "three-component weight vector summing to one on other wells "
                "and applies it unchanged to validation wells"
            ),
            "seed": args.seed,
            "folds": fold_reports,
            "pooled_rmse": blend_rmse,
            "gain_vs_gate3_ft": gain_vs_gate3,
        },
        "preregistered_decision": {
            "retention_threshold_ft": args.retention_threshold,
            "retain_track_b": retain,
            "decision": decision,
            "tuning_rescue_permitted": False,
        },
        "major_judgment": {
            "confidence": "high for this preregistered local dev593 decision",
            "counterevidence": (
                "This judgment would be wrong if the authoritative dev593 "
                "manifest/hash or row alignment fails, if Gate3 is not strict "
                "OOF, if blend weights use validation labels, or if the "
                "preregistered retention threshold is not 0.15 ft. Hidden-test "
                "generalization remains untested because C stays sealed."
            ),
        },
        "safety": {
            "third_party_pickle_loaded": False,
            "project_feature_artifact": (
                "dev593-only Parquet rebuilt from raw files before G3.2 OOF"
            ),
            "c_lockbox_status": "SEALED / NA",
        },
        "artifacts": {
            "aligned_rows": str(args.rows),
            "gate3_rows": str(args.gate3),
            "global_u_rows": str(args.global_u),
            "arnav_base_d_proxy_rows": str(args.arnav),
        },
    }
    args.report.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    checksum_paths = [
        Path(__file__),
        ROOT / "src" / "build_track_b_decision_gate3_dev593.py",
        args.gate3,
        args.global_u,
        args.arnav,
        args.rows,
        args.report,
    ]
    checksums = {
        str(path.resolve().relative_to(ROOT)): _sha256_file(path)
        for path in checksum_paths
    }
    args.checksums.write_text(
        json.dumps(checksums, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True), flush=True)
    print(json.dumps({"sha256": checksums}, indent=2, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
