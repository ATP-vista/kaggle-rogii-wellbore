"""Validate G3.2 bias-invariant offset-well features with fold-safe libraries.

For every GroupKFold split, the neighbor index is built only from that fold's
training wells.  Validation-well TVT therefore cannot enter either training or
validation features through the offset-well library.

Example:
    python src/validate_neighbors.py \
        --cache data/processed/gate2_features_w773_sample2026_p500_s8.pkl \
        --jobs 4
"""

from __future__ import annotations

import argparse
import glob
import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor, early_stopping, log_evaluation
from sklearn.model_selection import GroupKFold

from neighbors import (
    NEIGHBOR_FEATURE_COLUMNS,
    build_neighbor_index,
    compute_neighbor_features,
)
from residual_gbm import (
    assert_no_leakage,
    infer_feature_columns,
    residual_to_tvt,
    train_group_oof,
)


ROOT = Path(__file__).resolve().parents[1]
TRAIN_DIR = ROOT / "data" / "raw" / "train"
PROCESSED_DIR = ROOT / "data" / "processed"
MODEL_DIR = ROOT / "models"
DEFAULT_CACHE = PROCESSED_DIR / "gate2_features_w773_sample2026_p500_s8.pkl"
DEFAULT_BENCHMARK = (
    PROCESSED_DIR / "gate2_features_w773_sample2026_p500_s8_benchmark_oof.pkl"
)


def _well_id(path: str | Path) -> str:
    return Path(path).name.replace("__horizontal_well.csv", "")


def _rmse(truth: np.ndarray, prediction: np.ndarray) -> float:
    return float(np.sqrt(np.mean((truth - prediction) ** 2)))


def _base_params(seed: int, jobs: int) -> dict[str, Any]:
    return {
        "objective": "regression",
        "n_estimators": 2500,
        "learning_rate": 0.025,
        "num_leaves": 64,
        "min_child_samples": 100,
        "subsample": 0.80,
        "subsample_freq": 1,
        "colsample_bytree": 0.80,
        "reg_alpha": 0.10,
        "reg_lambda": 10.0,
        "max_bin": 255,
        "verbosity": -1,
        "n_jobs": jobs,
        "random_state": seed,
    }


def train_fold_safe_neighbor_oof(
    frame: pd.DataFrame,
    *,
    raw_paths: dict[str, str],
    n_splits: int,
    seed: int,
    train_stride: int,
    neighbor_stride: int,
    n_neighbors: int,
    local_points: int,
    smoothing_ft: float,
    dip_window: int,
    jobs: int,
) -> tuple[
    np.ndarray,
    pd.DataFrame,
    list[Any],
    list[dict[str, Any]],
    list[list[str]],
    list[str],
]:
    """Train neighbor-augmented OOF models without cross-fold neighbor leakage."""
    groups = frame["well"].astype(str).to_numpy()
    y = frame["target"].to_numpy(dtype=float)
    base_features = infer_feature_columns(frame)
    feature_columns = [*base_features, *NEIGHBOR_FEATURE_COLUMNS]
    assert_no_leakage(feature_columns)
    splitter = GroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    oof = np.full(len(frame), np.nan, dtype=float)
    oof_neighbors = pd.DataFrame(
        np.nan,
        index=frame.index,
        columns=NEIGHBOR_FEATURE_COLUMNS,
        dtype=np.float32,
    )
    models: list[Any] = []
    reports: list[dict[str, Any]] = []
    fold_library_wells: list[list[str]] = []

    for fold, (train_indices, valid_indices) in enumerate(
        splitter.split(frame, y, groups=groups)
    ):
        fold_started = time.time()
        train_wells = sorted(set(groups[train_indices]))
        valid_wells = sorted(set(groups[valid_indices]))
        overlap = set(train_wells) & set(valid_wells)
        if overlap:
            raise RuntimeError(f"GroupKFold leakage in fold {fold}: {sorted(overlap)[:3]}")
        missing_paths = [well for well in train_wells if well not in raw_paths]
        if missing_paths:
            raise FileNotFoundError(f"missing raw paths for wells: {missing_paths[:3]}")

        index = build_neighbor_index(
            [raw_paths[well] for well in train_wells],
            stride=neighbor_stride,
        )
        fold_rows = np.r_[train_indices, valid_indices]
        fold_frame = frame.iloc[fold_rows]
        neighbor_features = compute_neighbor_features(
            fold_frame,
            index,
            n_neighbors=n_neighbors,
            local_points=local_points,
            smoothing_ft=smoothing_ft,
            dip_window=dip_window,
        )
        oof_neighbors.loc[frame.index[valid_indices], :] = neighbor_features.loc[
            frame.index[valid_indices], :
        ]

        stride_mask = (
            frame.iloc[train_indices]["eval_order"].to_numpy(dtype=int) % train_stride == 0
        )
        fit_indices = train_indices[stride_mask]
        x_fit = pd.concat(
            [
                frame.iloc[fit_indices].loc[:, base_features],
                neighbor_features.loc[frame.index[fit_indices], :],
            ],
            axis=1,
        )
        x_valid = pd.concat(
            [
                frame.iloc[valid_indices].loc[:, base_features],
                neighbor_features.loc[frame.index[valid_indices], :],
            ],
            axis=1,
        )
        model_params = _base_params(seed + fold, jobs)
        model = LGBMRegressor(**model_params)
        model.fit(
            x_fit,
            y[fit_indices],
            eval_X=x_valid,
            eval_y=y[valid_indices],
            eval_metric="rmse",
            callbacks=[
                early_stopping(stopping_rounds=150, verbose=False),
                log_evaluation(period=0),
            ],
        )
        best_iteration = int(model.best_iteration_ or model.n_estimators)
        prediction = model.predict(x_valid, num_iteration=best_iteration)
        oof[valid_indices] = prediction
        report = {
            "fold": fold,
            "train_wells": len(train_wells),
            "valid_wells": len(valid_wells),
            "neighbor_library_wells": len(index.wells),
            "neighbor_library_points": len(index.global_xy),
            "fit_rows": len(fit_indices),
            "valid_rows": len(valid_indices),
            "best_iteration": best_iteration,
            "residual_rmse": _rmse(y[valid_indices], prediction),
            "well_overlap": 0,
            "elapsed_seconds": time.time() - fold_started,
        }
        print(json.dumps(report, sort_keys=True), flush=True)
        reports.append(report)
        models.append(model)
        fold_library_wells.append(train_wells)

    if not np.isfinite(oof).all():
        raise RuntimeError("neighbor OOF predictions contain non-finite values")
    if not np.isfinite(oof_neighbors.to_numpy(dtype=float)).all():
        raise RuntimeError("neighbor OOF feature rows contain non-finite values")
    return (
        oof,
        oof_neighbors,
        models,
        reports,
        fold_library_wells,
        feature_columns,
    )


def _aligned_benchmark(
    frame: pd.DataFrame,
    benchmark_path: Path,
) -> tuple[np.ndarray, pd.DataFrame]:
    benchmark = pd.read_pickle(benchmark_path)
    required = {"well", "row_index", "truth", "gbm_tvt", "split"}
    missing = required - set(benchmark)
    if missing:
        raise ValueError(f"benchmark cache missing columns: {sorted(missing)}")
    lookup = benchmark.set_index(["well", "row_index"])
    keys = pd.MultiIndex.from_frame(frame.loc[:, ["well", "row_index"]])
    present = keys.isin(lookup.index)
    positions = np.flatnonzero(present)
    aligned = lookup.reindex(keys[present]).reset_index()
    if aligned[["truth", "gbm_tvt"]].isna().any().any():
        raise RuntimeError("benchmark alignment produced missing values")
    truth = frame.iloc[positions]["truth"].to_numpy(dtype=float)
    if not np.allclose(truth, aligned["truth"].to_numpy(dtype=float), atol=1e-5):
        raise RuntimeError("benchmark truth does not align with feature cache")
    return positions, aligned


def _bootstrap_improvement(
    aligned: pd.DataFrame,
    neighbor_prediction: np.ndarray,
    *,
    repeats: int,
    seed: int,
) -> tuple[float, float]:
    table = aligned.loc[:, ["well", "truth", "gbm_tvt"]].copy()
    table["neighbor_tvt"] = neighbor_prediction
    rows = []
    for well, group in table.groupby("well", sort=False):
        truth = group["truth"].to_numpy(dtype=float)
        base = group["gbm_tvt"].to_numpy(dtype=float)
        neighbor = group["neighbor_tvt"].to_numpy(dtype=float)
        rows.append(
            (
                well,
                len(group),
                float(np.sum((truth - base) ** 2)),
                float(np.sum((truth - neighbor) ** 2)),
            )
        )
    stats = pd.DataFrame(rows, columns=["well", "points", "base_sse", "neighbor_sse"])
    rng = np.random.default_rng(seed)
    values = np.empty(repeats, dtype=float)
    for repeat in range(repeats):
        sample = rng.integers(0, len(stats), size=len(stats))
        chosen = stats.iloc[sample]
        points = float(chosen["points"].sum())
        base_rmse = np.sqrt(float(chosen["base_sse"].sum()) / points)
        neighbor_rmse = np.sqrt(float(chosen["neighbor_sse"].sum()) / points)
        values[repeat] = base_rmse - neighbor_rmse
    low, high = np.quantile(values, [0.025, 0.975])
    return float(low), float(high)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK)
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--train-stride", type=int, default=5)
    parser.add_argument("--neighbor-stride", type=int, default=5)
    parser.add_argument("--neighbors", type=int, default=8)
    parser.add_argument("--local-points", type=int, default=8)
    parser.add_argument("--smoothing-ft", type=float, default=25.0)
    parser.add_argument("--dip-window", type=int, default=21)
    parser.add_argument("--tau", type=float, default=85.0)
    parser.add_argument("--jobs", type=int, default=-1)
    parser.add_argument("--bootstrap", type=int, default=2000)
    parser.add_argument(
        "--retrain-baseline",
        action="store_true",
        help="Retrain the 76-feature baseline on this cache for an exact comparison.",
    )
    parser.add_argument("--save-models", action="store_true")
    parser.add_argument("--model-prefix", default="gate3_neighbors")
    parser.add_argument("--output", type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    started = time.time()
    frame = pd.read_pickle(args.cache)
    raw_paths = {
        _well_id(path): path
        for path in glob.glob(str(TRAIN_DIR / "*__horizontal_well.csv"))
    }
    print(
        json.dumps(
            {
                "cache": str(args.cache),
                "rows": len(frame),
                "wells": int(frame["well"].nunique()),
                "folds": args.folds,
                "train_stride": args.train_stride,
                "neighbor_stride": args.neighbor_stride,
                "neighbors": args.neighbors,
                "local_points": args.local_points,
                "smoothing_ft": args.smoothing_ft,
                "dip_window": args.dip_window,
                "tau": args.tau,
            },
            sort_keys=True,
        ),
        flush=True,
    )
    (
        raw_oof,
        oof_neighbors,
        models,
        fold_reports,
        fold_library_wells,
        feature_columns,
    ) = train_fold_safe_neighbor_oof(
        frame,
        raw_paths=raw_paths,
        n_splits=args.folds,
        seed=args.seed,
        train_stride=args.train_stride,
        neighbor_stride=args.neighbor_stride,
        n_neighbors=args.neighbors,
        local_points=args.local_points,
        smoothing_ft=args.smoothing_ft,
        dip_window=args.dip_window,
        jobs=args.jobs,
    )
    augmented_for_postprocess = frame.loc[:, ["baseline", "md_since"]].copy()
    neighbor_tvt = residual_to_tvt(
        augmented_for_postprocess,
        raw_oof,
        tau=args.tau,
    )
    positions, benchmark = _aligned_benchmark(frame, args.benchmark)
    benchmark_neighbor = neighbor_tvt[positions]
    benchmark_nb_direct = oof_neighbors.iloc[positions]["nb_tvt"].to_numpy(dtype=float)
    if args.retrain_baseline:
        print("training matched 76-feature baseline", flush=True)
        baseline_raw_oof, _, baseline_fold_reports, _ = train_group_oof(
            frame,
            n_splits=args.folds,
            seed=args.seed,
            train_stride=args.train_stride,
            lgbm_params={"n_jobs": args.jobs},
        )
        baseline_tvt = residual_to_tvt(
            augmented_for_postprocess,
            baseline_raw_oof,
            tau=args.tau,
        )
        benchmark_base = baseline_tvt[positions]
        baseline_source = "retrained_same_cache_same_folds"
    else:
        benchmark_base = benchmark["gbm_tvt"].to_numpy(dtype=float)
        baseline_fold_reports = None
        baseline_source = "benchmark_oof_cache"

    metrics: dict[str, dict[str, float]] = {}
    for split_name in ("ALL", "A-tune", "B-heldout"):
        mask = (
            np.ones(len(benchmark), dtype=bool)
            if split_name == "ALL"
            else benchmark["split"].eq(split_name).to_numpy()
        )
        if not mask.any():
            continue
        truth = benchmark.loc[mask, "truth"].to_numpy(dtype=float)
        base = benchmark_base[mask]
        neighbor = benchmark_neighbor[mask]
        direct = benchmark_nb_direct[mask]
        metrics[split_name] = {
            "points": int(mask.sum()),
            "gate2_gbm_rmse": _rmse(truth, base),
            "gate3_neighbor_gbm_rmse": _rmse(truth, neighbor),
            "improvement": _rmse(truth, base) - _rmse(truth, neighbor),
            "neighbor_direct_rmse": _rmse(truth, direct),
        }

    ci_low, ci_high = _bootstrap_improvement(
        benchmark.assign(gbm_tvt=benchmark_base),
        benchmark_neighbor,
        repeats=args.bootstrap,
        seed=args.seed,
    )
    print("pooled benchmark RMSE (positive improvement is better)", flush=True)
    for split, values in metrics.items():
        print(
            f"{split:<10} Gate2={values['gate2_gbm_rmse']:.4f} "
            f"Gate3.2={values['gate3_neighbor_gbm_rmse']:.4f} "
            f"improvement={values['improvement']:+.4f} "
            f"direct_nb={values['neighbor_direct_rmse']:.4f}",
            flush=True,
        )
    print(
        f"well-bootstrap 95% CI for ALL improvement=[{ci_low:+.4f}, {ci_high:+.4f}]",
        flush=True,
    )

    output = args.output
    if output is None:
        output = PROCESSED_DIR / (
            f"gate3_neighbors_w{frame['well'].nunique()}_"
            f"k{args.neighbors}_local{args.local_points}_results.json"
        )
    summary = {
        "cache": str(args.cache),
        "benchmark": str(args.benchmark),
        "rows": len(frame),
        "wells": int(frame["well"].nunique()),
        "feature_count": len(feature_columns),
        "neighbor_feature_columns": list(NEIGHBOR_FEATURE_COLUMNS),
        "fold_safe_neighbor_library": True,
        "baseline_source": baseline_source,
        "parameters": {
            "folds": args.folds,
            "seed": args.seed,
            "train_stride": args.train_stride,
            "neighbor_stride": args.neighbor_stride,
            "neighbors": args.neighbors,
            "local_points": args.local_points,
            "smoothing_ft": args.smoothing_ft,
            "dip_window": args.dip_window,
            "tau": args.tau,
        },
        "metrics": metrics,
        "bootstrap_all_improvement_95ci": [ci_low, ci_high],
        "fold_reports": fold_reports,
        "baseline_fold_reports": baseline_fold_reports,
        "elapsed_seconds": time.time() - started,
    }
    output.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    print(f"wrote results: {output}", flush=True)

    if args.save_models:
        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        model_files = []
        for fold, model in enumerate(models):
            path = MODEL_DIR / f"{args.model_prefix}_fold{fold}.txt"
            model.booster_.save_model(str(path), num_iteration=model.best_iteration_)
            model_files.append(path.name)
        metadata = {
            "feature_columns": feature_columns,
            "neighbor_feature_columns": list(NEIGHBOR_FEATURE_COLUMNS),
            "fold_library_wells": fold_library_wells,
            "model_files": model_files,
            "parameters": summary["parameters"],
        }
        (MODEL_DIR / f"{args.model_prefix}_metadata.json").write_text(
            json.dumps(metadata, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        print(f"saved {len(models)} fold-safe neighbor boosters", flush=True)


if __name__ == "__main__":
    main()
