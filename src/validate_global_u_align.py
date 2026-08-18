"""Development-only validation for bounded global U-space alignment.

Every selected well is checked against ``C_LOCKBOX_DO_NOT_PEEK.json`` before
truth is loaded.  The script never computes, prints, or persists a lockbox
metric.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from global_u_align import predict_well_global_u
from gr_align import predict_well as predict_old_align
from particle_filter import predict_well_pf_ensemble


ROOT = Path(__file__).resolve().parents[1]
RAW_TRAIN = ROOT / "data" / "raw" / "train"
LOCKBOX_PATH = ROOT / "data" / "processed" / "C_LOCKBOX_DO_NOT_PEEK.json"
INFERENCE_COLUMNS = ["MD", "X", "Y", "Z", "GR", "TVT_input"]


@dataclass(frozen=True)
class WellMetrics:
    well: str
    points: int
    carry_sse: float
    old_align_sse: float
    pf_sse: float
    global_u_sse: float
    mode_distance: float
    mode_weight: float
    best_path_cost: float
    second_path_cost: float
    fallback_used: bool


def load_lockbox(path: Path = LOCKBOX_PATH) -> set[str]:
    payload = json.loads(path.read_text())
    if payload.get("status") != "sealed":
        raise RuntimeError("C-lockbox is not sealed; development validation aborted")
    wells = payload.get("well_ids")
    if not isinstance(wells, list) or len(wells) != 180:
        raise RuntimeError("unexpected C-lockbox manifest")
    return {str(well) for well in wells}


def select_development_files(
    n_wells: int,
    sample_seed: int,
    *,
    lockbox: set[str] | None = None,
) -> list[str]:
    lockbox = load_lockbox() if lockbox is None else lockbox
    files = sorted(glob.glob(str(RAW_TRAIN / "*__horizontal_well.csv")))
    development = [
        path
        for path in files
        if os.path.basename(path).split("__", maxsplit=1)[0] not in lockbox
    ]
    if len(development) != 593:
        raise RuntimeError(
            f"expected 593 development wells after lockbox exclusion, got {len(development)}"
        )
    rng = np.random.default_rng(int(sample_seed))
    indices = rng.choice(
        len(development), size=min(int(n_wells), len(development)), replace=False
    )
    selected = [development[int(index)] for index in indices]
    selected_wells = {
        os.path.basename(path).split("__", maxsplit=1)[0] for path in selected
    }
    overlap = selected_wells & lockbox
    if overlap:
        raise RuntimeError(f"lockbox overlap detected before truth load: {sorted(overlap)}")
    return selected


def pooled(results: list[WellMetrics], field: str) -> float:
    points = sum(result.points for result in results)
    sse = sum(float(getattr(result, field)) for result in results)
    return float(np.sqrt(sse / points)) if points else np.nan


def evaluate(
    files: list[str],
    *,
    pf_particles: int,
    pf_seeds: int,
    global_params: dict[str, object] | None = None,
) -> list[WellMetrics]:
    lockbox = load_lockbox()
    results: list[WellMetrics] = []
    for position, path in enumerate(files, start=1):
        well = os.path.basename(path).split("__", maxsplit=1)[0]
        if well in lockbox:
            raise RuntimeError(f"refusing to load lockbox well: {well}")
        hw = pd.read_csv(path).sort_values("MD", kind="stable").reset_index(drop=True)
        tw = pd.read_csv(path.replace("__horizontal_well.csv", "__typewell.csv"))
        known = np.isfinite(hw["TVT_input"].to_numpy(dtype=float))
        mask = ~known & (np.arange(len(hw)) > int(np.flatnonzero(known)[-1]))
        truth = hw["TVT"].to_numpy(dtype=float)
        if known.sum() < 50 or mask.sum() < 50 or not np.isfinite(truth[mask]).all():
            continue
        model_input = hw.loc[:, INFERENCE_COLUMNS].copy()
        carry = np.full(mask.sum(), hw.loc[known, "TVT_input"].iloc[-1], dtype=float)
        old_align = predict_old_align(
            model_input.copy(),
            tw,
            half_span=60.0,
            grid_res=0.5,
        )[mask]
        pf = predict_well_pf_ensemble(
            model_input.copy(),
            tw,
            n_seeds=pf_seeds,
            n_particles=pf_particles,
            reference_core=True,
        )[mask]
        global_result = predict_well_global_u(
            model_input.copy(),
            tw,
            **(global_params or {}),
        )
        global_prediction = global_result.posterior_mean[mask]
        if not all(
            np.isfinite(values).all()
            for values in (carry, old_align, pf, global_prediction)
        ):
            raise RuntimeError(f"non-finite prediction for development well {well}")
        errors = {
            "carry_sse": truth[mask] - carry,
            "old_align_sse": truth[mask] - old_align,
            "pf_sse": truth[mask] - pf,
            "global_u_sse": truth[mask] - global_prediction,
        }
        results.append(
            WellMetrics(
                well=well,
                points=int(mask.sum()),
                **{
                    name: float(np.sum(error**2))
                    for name, error in errors.items()
                },
                mode_distance=global_result.mode_distance,
                mode_weight=global_result.mode_weight,
                best_path_cost=global_result.best_path_cost,
                second_path_cost=global_result.second_path_cost,
                fallback_used=global_result.fallback_used,
            )
        )
        current = pooled(results, "global_u_sse")
        print(
            f"[development {len(results):02d}/{len(files):02d}] "
            f"{well} points={int(mask.sum())} global_u_pooled={current:.4f}",
            flush=True,
        )
    return results


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("n_wells", nargs="?", type=int, default=8)
    parser.add_argument("--sample-seed", type=int, default=20260725)
    parser.add_argument("--pf-particles", type=int, default=300)
    parser.add_argument("--pf-seeds", type=int, default=4)
    parser.add_argument("--point-beta", type=float, default=0.10)
    parser.add_argument("--acceleration-sigma", type=float, default=0.010)
    parser.add_argument("--posterior-temperature", type=float, default=0.20)
    parser.add_argument("--output-json")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    files = select_development_files(args.n_wells, args.sample_seed)
    wells = [os.path.basename(path).split("__", maxsplit=1)[0] for path in files]
    print(
        "C-lockbox status=sealed; selected development wells only: "
        + ",".join(wells),
        flush=True,
    )
    started = time.time()
    results = evaluate(
        files,
        pf_particles=args.pf_particles,
        pf_seeds=args.pf_seeds,
        global_params={
            "point_beta": args.point_beta,
            "acceleration_sigma": args.acceleration_sigma,
            "posterior_temperature": args.posterior_temperature,
        },
    )
    elapsed = time.time() - started
    metrics = {
        "source_label": "[自测]",
        "scope": "development-only; C-lockbox excluded before truth load",
        "sample_seed": args.sample_seed,
        "global_params": {
            "point_beta": args.point_beta,
            "acceleration_sigma": args.acceleration_sigma,
            "posterior_temperature": args.posterior_temperature,
        },
        "wells": len(results),
        "points": sum(result.points for result in results),
        "carry_pooled_rmse": pooled(results, "carry_sse"),
        "old_align_pooled_rmse": pooled(results, "old_align_sse"),
        "pf_pooled_rmse": pooled(results, "pf_sse"),
        "global_u_pooled_rmse": pooled(results, "global_u_sse"),
        "global_u_fallbacks": sum(result.fallback_used for result in results),
        "elapsed_seconds": elapsed,
        "per_well": [asdict(result) for result in results],
    }
    print(json.dumps(metrics, indent=2, sort_keys=True))
    if args.output_json:
        output = Path(args.output_json)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(metrics, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
