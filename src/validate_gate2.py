"""Build and validate Gate 2 with honest well-grouped out-of-fold predictions.

Examples:
    python src/validate_gate2.py --n-wells 30 --jobs 2 --train-stride 10
    python src/validate_gate2.py --n-wells 773 --jobs 4 --train-stride 5

The cache contains only inference-available features plus target/truth columns
kept outside the feature list.  Hyperparameters are selected on the A-tune half
of the deterministic 150-well benchmark; B-heldout is reported untouched.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from postprocess import blend_trajectories, project_u_values
from residual_gbm import (
    HW_INFERENCE_COLUMNS,
    assert_no_leakage,
    build_well_features,
    predict_pf_with_diagnostics,
    residual_to_tvt,
    train_group_oof,
)


ROOT = Path(__file__).resolve().parents[1]
TRAIN_DIR = ROOT / "data" / "raw" / "train"
PROCESSED_DIR = ROOT / "data" / "processed"
MODEL_DIR = ROOT / "models"
BENCHMARK_WELLS = 150
BENCHMARK_SEED = 2026


def _well_id(path: str | Path) -> str:
    return Path(path).name.replace("__horizontal_well.csv", "")


def _selected_paths(n_wells: int, sample_seed: int) -> list[str]:
    paths = sorted(glob.glob(str(TRAIN_DIR / "*__horizontal_well.csv")))
    if not paths:
        raise FileNotFoundError(f"no training wells found under {TRAIN_DIR}")
    if n_wells >= len(paths):
        return paths
    rng = np.random.default_rng(sample_seed)
    indices = rng.choice(len(paths), size=n_wells, replace=False)
    return [paths[index] for index in indices]


def _build_one(
    path: str,
    *,
    n_seeds: int,
    particles: int,
    likelihood_scale: float,
) -> pd.DataFrame:
    well = _well_id(path)
    hw = pd.read_csv(path)
    tw = pd.read_csv(path.replace("__horizontal_well.csv", "__typewell.csv"))
    model_input = hw.loc[:, HW_INFERENCE_COLUMNS].copy()
    pf = predict_pf_with_diagnostics(
        model_input,
        tw,
        n_seeds=n_seeds,
        likelihood_scale=likelihood_scale,
        n_particles=particles,
        reference_core=True,
    )
    return build_well_features(well, hw, tw, pf=pf, include_target=True)


def build_feature_cache(
    paths: list[str],
    *,
    cache_path: Path,
    jobs: int,
    n_seeds: int,
    particles: int,
    likelihood_scale: float,
    force: bool,
) -> pd.DataFrame:
    if cache_path.exists() and not force:
        print(f"loading cache: {cache_path}", flush=True)
        frame = pd.read_pickle(cache_path)
        print(
            f"cache rows={len(frame)} wells={frame['well'].nunique()} "
            f"columns={len(frame.columns)}",
            flush=True,
        )
        return frame

    started = time.time()
    # The desktop sandbox can deny loky's semaphore-limit probe.  Threads keep
    # the same well-level isolation without requiring process/semaphore access.
    parts = Parallel(n_jobs=jobs, prefer="threads", verbose=10)(
        delayed(_build_one)(
            path,
            n_seeds=n_seeds,
            particles=particles,
            likelihood_scale=likelihood_scale,
        )
        for path in paths
    )
    frame = pd.concat(parts, ignore_index=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    frame.to_pickle(cache_path)
    metadata = {
        "created_unix": time.time(),
        "elapsed_seconds": time.time() - started,
        "wells": int(frame["well"].nunique()),
        "rows": len(frame),
        "columns": list(frame.columns),
        "n_seeds": n_seeds,
        "particles": particles,
        "likelihood_scale": likelihood_scale,
        "source_paths": len(paths),
    }
    cache_path.with_suffix(".json").write_text(
        json.dumps(metadata, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    print(
        f"wrote cache: {cache_path} rows={len(frame)} "
        f"wells={frame['well'].nunique()} elapsed={time.time()-started:.1f}s",
        flush=True,
    )
    return frame


def _sse(truth: np.ndarray, prediction: np.ndarray) -> float:
    return float(np.sum((truth - prediction) ** 2))


def _rmse(truth: np.ndarray, prediction: np.ndarray) -> float:
    return float(np.sqrt(_sse(truth, prediction) / len(truth)))


def _project_frame(
    frame: pd.DataFrame,
    prediction: np.ndarray,
    *,
    degree: int,
    blend: float,
) -> np.ndarray:
    output = np.asarray(prediction, dtype=float).copy()
    for _, indices in frame.groupby("well", sort=False).groups.items():
        positions = np.asarray(indices, dtype=int)
        group = frame.loc[positions]
        output[positions] = project_u_values(
            group["md"],
            group["z"],
            output[positions],
            ps_md=float(group["ps_md"].iloc[0]),
            anchor_u=float(group["ps_u"].iloc[0]),
            degree=degree,
            blend=blend,
        )
    return output


def _benchmark_groups(frame: pd.DataFrame) -> tuple[set[str], set[str]]:
    all_paths = sorted(glob.glob(str(TRAIN_DIR / "*__horizontal_well.csv")))
    rng = np.random.default_rng(BENCHMARK_SEED)
    indices = rng.choice(
        len(all_paths),
        size=min(BENCHMARK_WELLS, len(all_paths)),
        replace=False,
    )
    selected = [_well_id(all_paths[index]) for index in indices]
    selected = [well for well in selected if well in set(frame["well"])]
    split = (len(selected) + 1) // 2
    return set(selected[:split]), set(selected[split:])


def _mask_for_wells(frame: pd.DataFrame, wells: set[str]) -> np.ndarray:
    return frame["well"].isin(wells).to_numpy()


def _best_grid_value(
    truth: np.ndarray,
    candidates: dict[Any, np.ndarray],
    tune_mask: np.ndarray,
) -> tuple[Any, dict[Any, float]]:
    scores = {
        key: _rmse(truth[tune_mask], prediction[tune_mask])
        for key, prediction in candidates.items()
    }
    best = min(scores, key=scores.get)
    return best, scores


def _report(
    label: str,
    truth: np.ndarray,
    prediction: np.ndarray,
    masks: dict[str, np.ndarray],
) -> None:
    values = [f"{name}={_rmse(truth[mask], prediction[mask]):.4f}" for name, mask in masks.items()]
    print(f"{label:<18} " + " | ".join(values), flush=True)


def _save_models(
    models: list[Any],
    feature_columns: list[str],
    fold_reports: list[dict[str, Any]],
    *,
    prefix: str,
) -> None:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    model_files = []
    for fold, model in enumerate(models):
        path = MODEL_DIR / f"{prefix}_fold{fold}.txt"
        model.booster_.save_model(str(path), num_iteration=model.best_iteration_)
        model_files.append(path.name)
    metadata = {
        "feature_columns": feature_columns,
        "fold_reports": fold_reports,
        "model_files": model_files,
    }
    (MODEL_DIR / f"{prefix}_metadata.json").write_text(
        json.dumps(metadata, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    print(f"saved {len(models)} boosters under {MODEL_DIR}", flush=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-wells", type=int, default=773)
    parser.add_argument("--sample-seed", type=int, default=2026)
    parser.add_argument("--particles", type=int, default=500)
    parser.add_argument("--seeds", type=int, default=8)
    parser.add_argument("--likelihood-scale", type=float, default=5.0)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--train-stride", type=int, default=5)
    parser.add_argument("--force-cache", action="store_true")
    parser.add_argument("--save-models", action="store_true")
    parser.add_argument("--model-prefix", default="gate2_lgb")
    parser.add_argument("--cache", type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    paths = _selected_paths(args.n_wells, args.sample_seed)
    cache_path = args.cache
    if cache_path is None:
        cache_path = PROCESSED_DIR / (
            f"gate2_features_w{len(paths)}_sample{args.sample_seed}_"
            f"p{args.particles}_s{args.seeds}.pkl"
        )
    print(
        json.dumps(
            {
                "wells": len(paths),
                "sample_seed": args.sample_seed,
                "particles": args.particles,
                "seeds": args.seeds,
                "jobs": args.jobs,
                "folds": args.folds,
                "train_stride": args.train_stride,
                "cache": str(cache_path),
            },
            sort_keys=True,
        ),
        flush=True,
    )
    frame = build_feature_cache(
        paths,
        cache_path=cache_path,
        jobs=args.jobs,
        n_seeds=args.seeds,
        particles=args.particles,
        likelihood_scale=args.likelihood_scale,
        force=args.force_cache,
    )
    if frame["well"].nunique() < args.folds:
        raise ValueError("not enough wells for requested GroupKFold")

    feature_columns = [
        column
        for column in frame.columns
        if column not in {"well", "row_index", "eval_order", "target", "truth"}
    ]
    assert_no_leakage(feature_columns)
    print(
        f"leakage audit OK: {len(feature_columns)} features; "
        f"forbidden columns absent",
        flush=True,
    )
    started = time.time()
    raw_oof, models, fold_reports, feature_columns = train_group_oof(
        frame,
        feature_columns=feature_columns,
        n_splits=args.folds,
        seed=args.sample_seed,
        train_stride=args.train_stride,
    )
    print(json.dumps(fold_reports, indent=2), flush=True)
    print(f"OOF training elapsed={time.time()-started:.1f}s", flush=True)

    truth = frame["truth"].to_numpy(dtype=float)
    carry = frame["baseline"].to_numpy(dtype=float)
    pf = frame["pf_tvt"].to_numpy(dtype=float)
    tune_wells, heldout_wells = _benchmark_groups(frame)
    tune_mask = _mask_for_wells(frame, tune_wells)
    heldout_mask = _mask_for_wells(frame, heldout_wells)
    masks = {
        "ALL": np.ones(len(frame), dtype=bool),
        "A-tune": tune_mask,
        "B-heldout": heldout_mask,
    }
    masks = {name: mask for name, mask in masks.items() if mask.any()}

    tau_candidates = {
        tau: residual_to_tvt(frame, raw_oof, tau=tau)
        for tau in (0.0, 40.0, 85.0, 120.0, 160.0)
    }
    tune_for_grid = tune_mask if tune_mask.any() else np.ones(len(frame), dtype=bool)
    best_tau, tau_scores = _best_grid_value(truth, tau_candidates, tune_for_grid)
    gbm = tau_candidates[best_tau]
    print(f"tau A-tune grid={tau_scores} selected={best_tau}", flush=True)

    projection_candidates: dict[tuple[int, float], np.ndarray] = {}
    for degree in (3, 4, 5):
        for projection_blend in (0.25, 0.50, 0.75, 1.00):
            projection_candidates[(degree, projection_blend)] = _project_frame(
                frame,
                pf,
                degree=degree,
                blend=projection_blend,
            )
    best_projection, projection_scores = _best_grid_value(
        truth,
        projection_candidates,
        tune_for_grid,
    )
    pf_projected = projection_candidates[best_projection]
    print(
        f"projection A-tune grid={projection_scores} selected={best_projection}",
        flush=True,
    )

    blend_candidates = {
        round(weight, 2): blend_trajectories(
            pf_projected,
            gbm,
            pf_weight=weight,
        )
        for weight in np.linspace(0.0, 1.0, 21)
    }
    best_pf_weight, blend_scores = _best_grid_value(
        truth,
        blend_candidates,
        tune_for_grid,
    )
    final = blend_candidates[best_pf_weight]
    print(
        f"blend A-tune grid={blend_scores} selected_pf_weight={best_pf_weight}",
        flush=True,
    )

    print("pooled RMSE (lower is better)", flush=True)
    _report("carry", truth, carry, masks)
    _report("PF", truth, pf, masks)
    _report("PF projected", truth, pf_projected, masks)
    _report("residual GBM", truth, gbm, masks)
    _report("Gate2 blend", truth, final, masks)

    summary = {
        "cache": str(cache_path),
        "wells": int(frame["well"].nunique()),
        "rows": len(frame),
        "feature_count": len(feature_columns),
        "best_tau": best_tau,
        "best_projection_degree": best_projection[0],
        "best_projection_blend": best_projection[1],
        "best_pf_weight": best_pf_weight,
        "metrics": {
            method: {
                name: _rmse(truth[mask], prediction[mask])
                for name, mask in masks.items()
            }
            for method, prediction in {
                "carry": carry,
                "pf": pf,
                "pf_projected": pf_projected,
                "residual_gbm": gbm,
                "gate2_blend": final,
            }.items()
        },
        "fold_reports": fold_reports,
        "feature_columns": feature_columns,
    }
    summary_path = cache_path.with_name(cache_path.stem + "_results.json")
    summary_path.write_text(
        json.dumps(summary, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    print(f"wrote results: {summary_path}", flush=True)

    if args.save_models:
        _save_models(
            models,
            feature_columns,
            fold_reports,
            prefix=args.model_prefix,
        )


if __name__ == "__main__":
    main()
