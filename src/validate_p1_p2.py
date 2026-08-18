"""Run incremental P1 neighbor features and P2 spatially blocked CV.

The same fold contract is used for every variant: validation wells are absent
from both model fitting and the truth-bearing neighbor library. In spatial
mode, complete K-means blocks of well centers are held out together.
"""

from __future__ import annotations

import argparse
import glob
import json
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor, early_stopping, log_evaluation
from sklearn.model_selection import GroupKFold

from neighbors import (
    NEIGHBOR_FEATURE_GROUPS,
    build_neighbor_index,
    compute_neighbor_features,
)
from residual_gbm import assert_no_leakage, infer_feature_columns, residual_to_tvt
from spatial_cv import fold_distance_summary, make_spatial_folds


ROOT = Path(__file__).resolve().parents[1]
TRAIN_DIR = ROOT / "data" / "raw" / "train"
PROCESSED_DIR = ROOT / "data" / "processed"
DEFAULT_CACHE = PROCESSED_DIR / "gate2_features_w150_sample2026_p500_s8.pkl"
DEFAULT_BENCHMARK = (
    PROCESSED_DIR / "gate2_features_w773_sample2026_p500_s8_benchmark_oof.pkl"
)
GROUP_ORDER = (
    "base",
    "density",
    "multiscale",
    "direction",
    "gr_consistency",
    "divergence",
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


def _feature_columns_for_groups(groups: Sequence[str]) -> list[str]:
    unknown = set(groups) - set(NEIGHBOR_FEATURE_GROUPS)
    if unknown:
        raise ValueError(f"unknown neighbor feature groups: {sorted(unknown)}")
    return [
        column
        for group in groups
        for column in NEIGHBOR_FEATURE_GROUPS[group]
    ]


def _variant_definitions(
    mode: str,
    selected_groups: Sequence[str],
) -> dict[str, tuple[str, ...]]:
    if mode == "calibration":
        return {
            "gate2": (),
            "g3_base": ("base",),
        }
    if mode == "screening":
        variants: dict[str, tuple[str, ...]] = {
            "gate2": (),
            "g3_base": ("base",),
        }
        for group in GROUP_ORDER[1:]:
            variants[f"p1_{group}"] = ("base", group)
        variants["p1_all"] = GROUP_ORDER
        return variants
    groups = tuple(dict.fromkeys(("base", *selected_groups)))
    return {
        "gate2": (),
        "g3_base": ("base",),
        "p1_selected": groups,
    }


def _random_splits(
    frame: pd.DataFrame,
    *,
    n_splits: int,
    seed: int,
) -> list[tuple[np.ndarray, np.ndarray]]:
    groups = frame["well"].astype(str).to_numpy()
    y = frame["target"].to_numpy(dtype=float)
    splitter = GroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    return list(splitter.split(frame, y, groups=groups))


def train_variant_oof(
    frame: pd.DataFrame,
    *,
    raw_paths: Mapping[str, str],
    splits: Sequence[tuple[np.ndarray, np.ndarray]],
    variants: Mapping[str, Sequence[str]],
    seed: int,
    train_stride: int,
    neighbor_stride: int,
    n_neighbors: int,
    local_points: int,
    smoothing_ft: float,
    dip_window: int,
    jobs: int,
) -> tuple[dict[str, np.ndarray], dict[str, list[dict[str, Any]]]]:
    """Fit all variants on identical folds and return row-aligned OOF residuals."""
    groups = frame["well"].astype(str).to_numpy()
    y = frame["target"].to_numpy(dtype=float)
    base_features = infer_feature_columns(frame)
    variant_features: dict[str, list[str]] = {}
    required_neighbor_groups = tuple(
        group
        for group in GROUP_ORDER
        if any(group in feature_groups for feature_groups in variants.values())
    )
    for name, feature_groups in variants.items():
        columns = [*base_features, *_feature_columns_for_groups(feature_groups)]
        assert_no_leakage(columns)
        variant_features[name] = columns

    oof = {
        name: np.full(len(frame), np.nan, dtype=float)
        for name in variants
    }
    reports: dict[str, list[dict[str, Any]]] = {
        name: [] for name in variants
    }

    for fold, (train_indices, valid_indices) in enumerate(splits):
        fold_started = time.time()
        train_wells = sorted(set(groups[train_indices]))
        valid_wells = sorted(set(groups[valid_indices]))
        overlap = set(train_wells) & set(valid_wells)
        if overlap:
            raise RuntimeError(f"well leakage in fold {fold}: {sorted(overlap)[:3]}")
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
            feature_groups=required_neighbor_groups,
        )
        stride_mask = (
            frame.iloc[train_indices]["eval_order"].to_numpy(dtype=int)
            % train_stride
            == 0
        )
        fit_indices = train_indices[stride_mask]

        for name, feature_groups in variants.items():
            neighbor_columns = _feature_columns_for_groups(feature_groups)
            x_fit_parts = [frame.iloc[fit_indices].loc[:, base_features]]
            x_valid_parts = [frame.iloc[valid_indices].loc[:, base_features]]
            if neighbor_columns:
                x_fit_parts.append(
                    neighbor_features.loc[frame.index[fit_indices], neighbor_columns]
                )
                x_valid_parts.append(
                    neighbor_features.loc[frame.index[valid_indices], neighbor_columns]
                )
            x_fit = pd.concat(x_fit_parts, axis=1)
            x_valid = pd.concat(x_valid_parts, axis=1)
            expected = variant_features[name]
            if list(x_fit.columns) != expected or list(x_valid.columns) != expected:
                raise RuntimeError(f"feature order mismatch for variant {name}")

            model = LGBMRegressor(**_base_params(seed + fold, jobs))
            variant_started = time.time()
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
            oof[name][valid_indices] = prediction
            report = {
                "fold": fold,
                "variant": name,
                "feature_count": len(expected),
                "train_wells": len(train_wells),
                "valid_wells": len(valid_wells),
                "neighbor_library_wells": len(index.wells),
                "fit_rows": len(fit_indices),
                "valid_rows": len(valid_indices),
                "best_iteration": best_iteration,
                "residual_rmse": _rmse(y[valid_indices], prediction),
                "well_overlap": 0,
                "variant_elapsed_seconds": time.time() - variant_started,
            }
            print(json.dumps(report, sort_keys=True), flush=True)
            reports[name].append(report)

        print(
            json.dumps(
                {
                    "fold": fold,
                    "fold_elapsed_seconds": time.time() - fold_started,
                    "neighbor_feature_count": len(neighbor_features.columns),
                },
                sort_keys=True,
            ),
            flush=True,
        )

    for name, prediction in oof.items():
        if not np.isfinite(prediction).all():
            raise RuntimeError(f"OOF prediction contains non-finite values: {name}")
    return oof, reports


def _benchmark_split_labels(
    frame: pd.DataFrame,
    benchmark_path: Path,
) -> np.ndarray:
    benchmark = pd.read_pickle(benchmark_path)
    required = {"well", "row_index", "split"}
    missing = required - set(benchmark)
    if missing:
        raise ValueError(f"benchmark cache missing columns: {sorted(missing)}")
    lookup = benchmark.set_index(["well", "row_index"])["split"]
    keys = pd.MultiIndex.from_frame(frame.loc[:, ["well", "row_index"]])
    return lookup.reindex(keys).fillna("").to_numpy(dtype=str)


def _bootstrap_improvement(
    frame: pd.DataFrame,
    baseline: np.ndarray,
    candidate: np.ndarray,
    *,
    mask: np.ndarray,
    repeats: int,
    seed: int,
) -> tuple[float, float]:
    table = frame.loc[mask, ["well", "truth"]].copy()
    truth = table["truth"].to_numpy(dtype=float)
    table["base_sse"] = (truth - baseline[mask]) ** 2
    table["candidate_sse"] = (truth - candidate[mask]) ** 2
    stats = table.groupby("well", sort=False).agg(
        points=("truth", "size"),
        base_sse=("base_sse", "sum"),
        candidate_sse=("candidate_sse", "sum"),
    )
    rng = np.random.default_rng(seed)
    values = np.empty(repeats, dtype=float)
    for repeat in range(repeats):
        sample = rng.integers(0, len(stats), size=len(stats))
        chosen = stats.iloc[sample]
        points = float(chosen["points"].sum())
        base_rmse = np.sqrt(float(chosen["base_sse"].sum()) / points)
        candidate_rmse = np.sqrt(float(chosen["candidate_sse"].sum()) / points)
        values[repeat] = base_rmse - candidate_rmse
    low, high = np.quantile(values, [0.025, 0.975])
    return float(low), float(high)


def _variant_metrics(
    frame: pd.DataFrame,
    predictions: Mapping[str, np.ndarray],
    *,
    benchmark_labels: np.ndarray,
    bootstrap: int,
    seed: int,
) -> tuple[
    dict[str, dict[str, dict[str, float | int]]],
    dict[str, dict[str, list[float]]],
    pd.DataFrame,
]:
    truth = frame["truth"].to_numpy(dtype=float)
    masks = {
        "ALL": np.ones(len(frame), dtype=bool),
        "A-tune": benchmark_labels == "A-tune",
        "B-heldout": benchmark_labels == "B-heldout",
    }
    masks = {name: mask for name, mask in masks.items() if mask.any()}
    metrics: dict[str, dict[str, dict[str, float | int]]] = {}
    for variant, prediction in predictions.items():
        metrics[variant] = {}
        for split, mask in masks.items():
            metrics[variant][split] = {
                "points": int(mask.sum()),
                "wells": int(frame.loc[mask, "well"].nunique()),
                "rmse": _rmse(truth[mask], prediction[mask]),
            }

    reference = predictions["g3_base"]
    bootstrap_ci: dict[str, dict[str, list[float]]] = {}
    for variant, prediction in predictions.items():
        if variant == "g3_base":
            continue
        bootstrap_ci[variant] = {}
        for split, mask in masks.items():
            low, high = _bootstrap_improvement(
                frame,
                reference,
                prediction,
                mask=mask,
                repeats=bootstrap,
                seed=seed,
            )
            bootstrap_ci[variant][split] = [low, high]

    per_well_rows: list[dict[str, Any]] = []
    for well, indices in frame.groupby("well", sort=False).indices.items():
        positions = np.asarray(indices, dtype=int)
        row: dict[str, Any] = {
            "well": well,
            "points": len(positions),
        }
        well_truth = truth[positions]
        for variant, prediction in predictions.items():
            row[f"{variant}_rmse"] = _rmse(well_truth, prediction[positions])
        per_well_rows.append(row)
    return metrics, bootstrap_ci, pd.DataFrame(per_well_rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK)
    parser.add_argument(
        "--split-mode",
        choices=("random", "spatial"),
        default="random",
    )
    parser.add_argument(
        "--variant-mode",
        choices=("screening", "selected", "calibration"),
        default="screening",
    )
    parser.add_argument(
        "--selected-groups",
        default="density,multiscale,direction,gr_consistency,divergence",
    )
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument(
        "--spatial-blocks",
        type=int,
        default=100,
        help="K-means blocks assigned whole to folds; ignored in random mode.",
    )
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
    selected_groups = tuple(
        group.strip()
        for group in args.selected_groups.split(",")
        if group.strip()
    )
    variants = _variant_definitions(args.variant_mode, selected_groups)
    spatial_centers = None
    if args.split_mode == "spatial":
        splits, spatial_centers = make_spatial_folds(
            frame,
            raw_paths=raw_paths,
            n_splits=args.folds,
            n_blocks=args.spatial_blocks,
            seed=args.seed,
        )
        spatial_report = fold_distance_summary(spatial_centers)
    else:
        splits = _random_splits(frame, n_splits=args.folds, seed=args.seed)
        spatial_report = None

    config = {
        "cache": str(args.cache),
        "rows": len(frame),
        "wells": int(frame["well"].nunique()),
        "split_mode": args.split_mode,
        "variant_mode": args.variant_mode,
        "variants": {name: list(groups) for name, groups in variants.items()},
        "folds": args.folds,
        "spatial_blocks": args.spatial_blocks if args.split_mode == "spatial" else None,
        "seed": args.seed,
        "train_stride": args.train_stride,
        "neighbor_stride": args.neighbor_stride,
        "neighbors": args.neighbors,
        "local_points": args.local_points,
        "smoothing_ft": args.smoothing_ft,
        "dip_window": args.dip_window,
        "tau": args.tau,
    }
    print(json.dumps(config, sort_keys=True), flush=True)
    raw_oof, fold_reports = train_variant_oof(
        frame,
        raw_paths=raw_paths,
        splits=splits,
        variants=variants,
        seed=args.seed,
        train_stride=args.train_stride,
        neighbor_stride=args.neighbor_stride,
        n_neighbors=args.neighbors,
        local_points=args.local_points,
        smoothing_ft=args.smoothing_ft,
        dip_window=args.dip_window,
        jobs=args.jobs,
    )
    postprocess_frame = frame.loc[:, ["baseline", "md_since"]]
    predictions = {
        name: residual_to_tvt(postprocess_frame, residual, tau=args.tau)
        for name, residual in raw_oof.items()
    }
    benchmark_labels = _benchmark_split_labels(frame, args.benchmark)
    metrics, bootstrap_ci, per_well = _variant_metrics(
        frame,
        predictions,
        benchmark_labels=benchmark_labels,
        bootstrap=args.bootstrap,
        seed=args.seed,
    )

    print("pooled TVT RMSE", flush=True)
    for variant, split_metrics in metrics.items():
        values = " | ".join(
            f"{split}={current['rmse']:.4f}"
            for split, current in split_metrics.items()
        )
        print(f"{variant:<20} {values}", flush=True)
    print("well-bootstrap 95% CI vs g3_base (positive is better)", flush=True)
    for variant, split_ci in bootstrap_ci.items():
        values = " | ".join(
            f"{split}=[{ci[0]:+.4f},{ci[1]:+.4f}]"
            for split, ci in split_ci.items()
        )
        print(f"{variant:<20} {values}", flush=True)

    output = args.output
    if output is None:
        output = PROCESSED_DIR / (
            f"p1p2_{args.split_mode}_{args.variant_mode}_"
            f"w{frame['well'].nunique()}_results.json"
        )
    summary = {
        **config,
        "benchmark": str(args.benchmark),
        "metrics": metrics,
        "bootstrap_95ci_vs_g3_base": bootstrap_ci,
        "fold_reports": fold_reports,
        "spatial_fold_report": spatial_report,
        "elapsed_seconds": time.time() - started,
    }
    output.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    per_well_path = output.with_name(output.stem + "_per_well.csv")
    per_well.to_csv(per_well_path, index=False)
    if spatial_centers is not None:
        center_path = output.with_name(output.stem + "_spatial_folds.csv")
        spatial_centers.to_csv(center_path, index=False)
        print(f"wrote spatial folds: {center_path}", flush=True)
    print(f"wrote results: {output}", flush=True)
    print(f"wrote per-well metrics: {per_well_path}", flush=True)


if __name__ == "__main__":
    main()
