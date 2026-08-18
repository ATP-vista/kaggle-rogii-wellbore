"""Compare PF seed counts on the fixed 150-well Gate 2 benchmark.

The largest requested seed count is run once per well.  Smaller ensembles reuse
the exact prefix of those trajectories, so the comparison changes only the
number of seeds.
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
from joblib import Parallel, delayed

from particle_filter import predict_well_pf
from postprocess import project_u_trajectory
from residual_gbm import HW_INFERENCE_COLUMNS, TW_INFERENCE_COLUMNS


ROOT = Path(__file__).resolve().parents[1]
TRAIN_DIR = ROOT / "data" / "raw" / "train"
PROCESSED_DIR = ROOT / "data" / "processed"


def _ensemble(
    predictions: np.ndarray,
    log_likelihoods: np.ndarray,
    count: int,
    likelihood_scale: float,
) -> np.ndarray:
    paths = predictions[:count]
    logs = log_likelihoods[:count]
    scaled = (logs - np.max(logs)) / max(float(likelihood_scale), 1e-6)
    weights = np.exp(np.clip(scaled, -700.0, 0.0))
    if not np.isfinite(weights).all() or weights.sum() <= 0:
        weights = np.ones(count, dtype=float)
    weights /= weights.sum()
    return np.average(paths, axis=0, weights=weights)


def _evaluate_one(
    position: int,
    path: str,
    *,
    seed_counts: tuple[int, ...],
    particles: int,
    likelihood_scale: float,
    projection_degree: int,
    projection_blend: float,
) -> dict[str, Any]:
    well = Path(path).name.replace("__horizontal_well.csv", "")
    hw = pd.read_csv(path)
    tw = pd.read_csv(path.replace("__horizontal_well.csv", "__typewell.csv"))
    model_input = hw.loc[:, HW_INFERENCE_COLUMNS].copy()
    typewell_input = tw.loc[:, TW_INFERENCE_COLUMNS].copy()
    paths = []
    log_likelihoods = []
    for seed in range(max(seed_counts)):
        prediction, log_likelihood = predict_well_pf(
            model_input,
            typewell_input,
            seed=seed,
            n_particles=particles,
            reference_core=True,
            _return_log_likelihood=True,
        )
        paths.append(prediction)
        log_likelihoods.append(log_likelihood)
    path_array = np.stack(paths)
    log_array = np.asarray(log_likelihoods, dtype=float)

    known = np.isfinite(hw["TVT_input"].to_numpy(dtype=float))
    hidden = ~known
    truth = hw["TVT"].to_numpy(dtype=float)[hidden]
    result: dict[str, Any] = {
        "well": well,
        "group": "A-tune" if position < 75 else "B-heldout",
        "points": int(hidden.sum()),
    }
    for count in seed_counts:
        prediction = _ensemble(path_array, log_array, count, likelihood_scale)
        projected = project_u_trajectory(
            model_input,
            prediction,
            degree=projection_degree,
            blend=projection_blend,
        )
        error = truth - prediction[hidden]
        projected_error = truth - projected[hidden]
        result[f"pf_sse_{count}"] = float(np.sum(error**2))
        result[f"projected_sse_{count}"] = float(np.sum(projected_error**2))
    return result


def _pooled(rows: list[dict[str, Any]], key: str) -> float:
    points = sum(int(row["points"]) for row in rows)
    return float(np.sqrt(sum(float(row[key]) for row in rows) / points))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed-counts", type=int, nargs="+", default=[8, 32])
    parser.add_argument("--particles", type=int, default=500)
    parser.add_argument("--likelihood-scale", type=float, default=5.0)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--sample-seed", type=int, default=2026)
    parser.add_argument("--n-wells", type=int, default=150)
    parser.add_argument("--projection-degree", type=int, default=3)
    parser.add_argument("--projection-blend", type=float, default=0.75)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    seed_counts = tuple(sorted(set(args.seed_counts)))
    if not seed_counts or seed_counts[0] < 1:
        raise ValueError("seed counts must be positive")
    all_paths = sorted(glob.glob(str(TRAIN_DIR / "*__horizontal_well.csv")))
    rng = np.random.default_rng(args.sample_seed)
    indices = rng.choice(
        len(all_paths),
        size=min(args.n_wells, len(all_paths)),
        replace=False,
    )
    paths = [all_paths[index] for index in indices]
    print(
        json.dumps(
            {
                "wells": len(paths),
                "sample_seed": args.sample_seed,
                "seed_counts": seed_counts,
                "particles": args.particles,
                "jobs": args.jobs,
                "projection_degree": args.projection_degree,
                "projection_blend": args.projection_blend,
            },
            sort_keys=True,
        ),
        flush=True,
    )
    started = time.time()
    rows = Parallel(n_jobs=args.jobs, prefer="threads", verbose=10)(
        delayed(_evaluate_one)(
            position,
            path,
            seed_counts=seed_counts,
            particles=args.particles,
            likelihood_scale=args.likelihood_scale,
            projection_degree=args.projection_degree,
            projection_blend=args.projection_blend,
        )
        for position, path in enumerate(paths)
    )
    groups = {
        "ALL": rows,
        "A-tune": [row for row in rows if row["group"] == "A-tune"],
        "B-heldout": [row for row in rows if row["group"] == "B-heldout"],
    }
    groups = {group: group_rows for group, group_rows in groups.items() if group_rows}
    metrics: dict[str, dict[str, float]] = {}
    for count in seed_counts:
        metrics[f"pf_{count}"] = {
            group: _pooled(group_rows, f"pf_sse_{count}")
            for group, group_rows in groups.items()
        }
        metrics[f"projected_{count}"] = {
            group: _pooled(group_rows, f"projected_sse_{count}")
            for group, group_rows in groups.items()
        }
    elapsed = time.time() - started
    print(json.dumps(metrics, indent=2, sort_keys=True), flush=True)
    print(f"elapsed={elapsed:.1f}s", flush=True)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    stem = (
        f"gate2_seed_sweep_w{len(paths)}_sample{args.sample_seed}_"
        f"p{args.particles}_s{'-'.join(map(str, seed_counts))}"
    )
    pd.DataFrame(rows).to_pickle(PROCESSED_DIR / f"{stem}.pkl")
    (PROCESSED_DIR / f"{stem}.json").write_text(
        json.dumps(
            {
                "elapsed_seconds": elapsed,
                "metrics": metrics,
                "parameters": {
                    "wells": len(paths),
                    "sample_seed": args.sample_seed,
                    "seed_counts": seed_counts,
                    "particles": args.particles,
                    "projection_degree": args.projection_degree,
                    "projection_blend": args.projection_blend,
                    "likelihood_scale": args.likelihood_scale,
                },
            },
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    print(f"wrote {PROCESSED_DIR / (stem + '.json')}", flush=True)


if __name__ == "__main__":
    main()
