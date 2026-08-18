"""Reproducible pooled-RMSE validation for the particle-filter model.

Examples:
    python src/validate_pf.py 20 --particles 300 --seeds 1
    python src/validate_pf.py 150 --particles 600 --seeds 4 --ncc-beta 0.5

The sampled wells are deterministically split into A (tuning) and B (held-out)
halves.  Metrics labeled "pooled" are computed from total SSE / total point
count, matching the competition metric; they are not averages of per-well
RMSEs.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import time
from dataclasses import dataclass

import numpy as np
import pandas as pd

from particle_filter import predict_well_pf_ensemble


RAW = os.path.join(os.path.dirname(__file__), "..", "data", "raw")
INFERENCE_COLUMNS = ["MD", "X", "Y", "Z", "GR", "TVT_input"]


@dataclass
class WellResult:
    well: str
    group: str
    points: int
    carry_sse: float
    pf_sse: float
    carry_rmse: float
    pf_rmse: float
    failed: bool


def _metrics(results: list[WellResult]) -> dict[str, float | int]:
    points = sum(result.points for result in results)
    carry_sse = sum(result.carry_sse for result in results)
    pf_sse = sum(result.pf_sse for result in results)
    return {
        "wells": len(results),
        "points": points,
        "carry_pooled": float(np.sqrt(carry_sse / points)) if points else np.nan,
        "pf_pooled": float(np.sqrt(pf_sse / points)) if points else np.nan,
        "carry_well_mean": float(np.mean([r.carry_rmse for r in results])) if results else np.nan,
        "pf_well_mean": float(np.mean([r.pf_rmse for r in results])) if results else np.nan,
        "win_rate": float(np.mean([r.pf_rmse < r.carry_rmse for r in results])) if results else np.nan,
        "failures": sum(result.failed for result in results),
    }


def _print_metrics(label: str, results: list[WellResult]) -> None:
    metric = _metrics(results)
    improvement = metric["carry_pooled"] - metric["pf_pooled"]
    print(
        f"{label}: wells={metric['wells']} points={metric['points']} failures={metric['failures']}\n"
        f"  carry pooled={metric['carry_pooled']:.4f} | well-mean={metric['carry_well_mean']:.4f}\n"
        f"  PF    pooled={metric['pf_pooled']:.4f} | well-mean={metric['pf_well_mean']:.4f}\n"
        f"  pooled improvement={improvement:+.4f} ft | per-well win rate={metric['win_rate']:.1%}"
    )


def evaluate(
    files: list[str],
    *,
    sample_seed: int,
    n_seeds: int,
    params: dict[str, object],
    progress_every: int = 10,
) -> list[WellResult]:
    results: list[WellResult] = []
    split = (len(files) + 1) // 2
    for position, path in enumerate(files):
        well = os.path.basename(path).replace("__horizontal_well.csv", "")
        group = "A-tune" if position < split else "B-heldout"
        failed = False
        truth = None
        evaluate_mask = None
        known = None
        try:
            hw = pd.read_csv(path).sort_values("MD", kind="stable").reset_index(drop=True)
            tw = pd.read_csv(path.replace("__horizontal_well.csv", "__typewell.csv"))
            known = np.isfinite(hw["TVT_input"].to_numpy(dtype=float))
            evaluate_mask = ~known
            if known.sum() < 50 or evaluate_mask.sum() < 50:
                continue
            truth = hw["TVT"].to_numpy(dtype=float)
            if not np.isfinite(truth[evaluate_mask]).all():
                continue

            carry = np.full(evaluate_mask.sum(), truth[known][-1], dtype=float)
            ensemble_params = dict(params)
            likelihood_scale = float(ensemble_params.pop("likelihood_scale", 5.0))
            hold_weight = float(ensemble_params.pop("hold_weight", 0.15))
            prediction = predict_well_pf_ensemble(
                hw.loc[:, INFERENCE_COLUMNS].copy(),
                tw,
                n_seeds=n_seeds,
                likelihood_scale=likelihood_scale,
                hold_weight=hold_weight,
                **ensemble_params,
            )
            pf = prediction[evaluate_mask]
            if not np.isfinite(pf).all():
                raise ValueError("PF returned non-finite predictions")
        except Exception as error:
            failed = True
            print(f"!! {well}: PF failed, carry fallback ({type(error).__name__}: {error})")
            if truth is None or evaluate_mask is None or known is None:
                continue
            carry = np.full(evaluate_mask.sum(), truth[known][-1], dtype=float)
            pf = carry.copy()

        carry_error = truth[evaluate_mask] - carry
        pf_error = truth[evaluate_mask] - pf
        carry_sse = float(np.sum(carry_error**2))
        pf_sse = float(np.sum(pf_error**2))
        points = int(evaluate_mask.sum())
        results.append(
            WellResult(
                well=well,
                group=group,
                points=points,
                carry_sse=carry_sse,
                pf_sse=pf_sse,
                carry_rmse=float(np.sqrt(carry_sse / points)),
                pf_rmse=float(np.sqrt(pf_sse / points)),
                failed=failed,
            )
        )
        if progress_every and len(results) % progress_every == 0:
            elapsed = time.time() - evaluate.started_at
            partial = _metrics(results)
            print(
                f"[{len(results):3d}/{len(files)}] {elapsed:7.1f}s | "
                f"carry={partial['carry_pooled']:.3f} PF={partial['pf_pooled']:.3f}"
            )
    return results


evaluate.started_at = 0.0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("n_wells", nargs="?", type=int, default=150)
    parser.add_argument("--sample-seed", type=int, default=42)
    parser.add_argument("--particles", type=int, default=600)
    parser.add_argument("--seeds", type=int, default=8)
    parser.add_argument("--sigma-t0", type=float, default=4.5)
    parser.add_argument("--sigma-v0", type=float, default=0.010)
    parser.add_argument("--sigma-t", type=float, default=0.005)
    parser.add_argument("--sigma-v", type=float, default=0.002)
    parser.add_argument("--rho", type=float, default=0.998)
    parser.add_argument("--sigma-obs", type=float)
    parser.add_argument("--point-beta", type=float, default=0.50)
    parser.add_argument("--ncc-beta", type=float, default=0.0)
    parser.add_argument("--ncc-interval", type=int, default=20)
    parser.add_argument("--ncc-half-window", type=int, default=250)
    parser.add_argument("--ncc-samples", type=int, default=11)
    parser.add_argument("--ncc-slope-spread", type=float, default=0.015)
    parser.add_argument("--ncc-slope-count", type=int, default=3)
    parser.add_argument("--likelihood-scale", type=float, default=5.0)
    parser.add_argument("--hold-weight", type=float, default=0.0)
    parser.add_argument("--direct-tvt-state", action="store_true")
    parser.add_argument(
        "--extended-core",
        action="store_true",
        help="Use experimental calibration/self-template/NCC core instead of the public reference core.",
    )
    parser.add_argument("--no-self", action="store_true")
    parser.add_argument(
        "--params-json",
        help="Additional/overriding predict_well_pf kwargs as a JSON object.",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    all_files = sorted(glob.glob(os.path.join(RAW, "train", "*__horizontal_well.csv")))
    rng = np.random.default_rng(args.sample_seed)
    selected_indices = rng.choice(
        len(all_files), size=min(args.n_wells, len(all_files)), replace=False
    )
    selected = [all_files[index] for index in selected_indices]
    params: dict[str, object] = {
        "n_particles": args.particles,
        "sigma_t0": args.sigma_t0,
        "sigma_v0": args.sigma_v0,
        "sigma_t": args.sigma_t,
        "sigma_v": args.sigma_v,
        "rho": args.rho,
        "sigma_obs": args.sigma_obs,
        "point_beta": args.point_beta,
        "ncc_beta": args.ncc_beta,
        "ncc_interval": args.ncc_interval,
        "ncc_half_window": args.ncc_half_window,
        "ncc_samples": args.ncc_samples,
        "ncc_slope_spread": args.ncc_slope_spread,
        "ncc_slope_count": args.ncc_slope_count,
        "use_self": not args.no_self,
        "likelihood_scale": args.likelihood_scale,
        "hold_weight": args.hold_weight,
        "use_structural_state": not args.direct_tvt_state,
        "reference_core": not args.extended_core,
    }
    if args.params_json:
        extra = json.loads(args.params_json)
        if not isinstance(extra, dict):
            raise ValueError("--params-json must decode to an object")
        params.update(extra)

    print(
        f"sample_seed={args.sample_seed} wells={len(selected)} "
        f"split={(len(selected) + 1) // 2}/{len(selected) // 2} seeds={args.seeds}"
    )
    print("params =", json.dumps(params, sort_keys=True))
    evaluate.started_at = time.time()
    results = evaluate(
        selected,
        sample_seed=args.sample_seed,
        n_seeds=args.seeds,
        params=params,
    )
    elapsed = time.time() - evaluate.started_at
    print(f"elapsed={elapsed:.1f}s ({elapsed / max(len(results), 1):.2f}s/well)")
    _print_metrics("ALL", results)
    _print_metrics("A-tune", [result for result in results if result.group == "A-tune"])
    _print_metrics("B-heldout", [result for result in results if result.group == "B-heldout"])


if __name__ == "__main__":
    main()
