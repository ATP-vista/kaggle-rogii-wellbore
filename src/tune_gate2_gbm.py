"""Screen residual-GBM capacity profiles on an existing feature cache."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from postprocess import project_u_values
from residual_gbm import residual_to_tvt, train_group_oof
from validate_gate2 import _benchmark_groups


ROOT = Path(__file__).resolve().parents[1]

PROFILES: dict[str, dict[str, Any]] = {
    "balanced128": {
        "n_estimators": 3500,
        "learning_rate": 0.025,
        "num_leaves": 128,
        "min_child_samples": 50,
        "subsample": 0.80,
        "subsample_freq": 1,
        "colsample_bytree": 0.80,
        "reg_alpha": 0.10,
        "reg_lambda": 10.0,
    },
    "expressive255": {
        "n_estimators": 3000,
        "learning_rate": 0.030,
        "num_leaves": 255,
        "min_child_samples": 30,
        "subsample": 0.80,
        "subsample_freq": 1,
        "colsample_bytree": 0.80,
        "reg_alpha": 0.05,
        "reg_lambda": 3.0,
    },
    "regularized64": {
        "n_estimators": 5000,
        "learning_rate": 0.00934485794382918,
        "num_leaves": 64,
        "min_child_samples": 40,
        "subsample": 0.47437582748953966,
        "subsample_freq": 1,
        "colsample_bytree": 0.39283351290380497,
        "reg_alpha": 10.788188919840913,
        "reg_lambda": 95.75401894533888,
    },
}


def _project(frame: pd.DataFrame, prediction: np.ndarray) -> np.ndarray:
    output = prediction.copy()
    for _, indices in frame.groupby("well", sort=False).groups.items():
        positions = np.asarray(indices, dtype=int)
        group = frame.loc[positions]
        output[positions] = project_u_values(
            group["md"],
            group["z"],
            output[positions],
            ps_md=float(group["ps_md"].iloc[0]),
            anchor_u=float(group["ps_u"].iloc[0]),
            degree=3,
            blend=0.75,
        )
    return output


def _rmse(truth: np.ndarray, prediction: np.ndarray, mask: np.ndarray) -> float:
    return float(np.sqrt(np.mean((truth[mask] - prediction[mask]) ** 2)))


def _optimal_pf_weight(
    truth: np.ndarray,
    gbm: np.ndarray,
    pf: np.ndarray,
    mask: np.ndarray,
) -> float:
    difference = pf[mask] - gbm[mask]
    numerator = float(np.sum(difference * (truth[mask] - gbm[mask])))
    denominator = float(np.sum(difference**2))
    return float(np.clip(numerator / max(denominator, 1e-12), 0.0, 1.0))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache",
        type=Path,
        default=ROOT
        / "data"
        / "processed"
        / "gate2_features_w150_sample2026_p500_s8.pkl",
    )
    parser.add_argument("--profile", choices=sorted(PROFILES), required=True)
    parser.add_argument("--train-stride", type=int, default=5)
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--seed", type=int, default=2026)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    frame = pd.read_pickle(args.cache)
    raw_oof, _, folds, _ = train_group_oof(
        frame,
        n_splits=args.folds,
        seed=args.seed,
        train_stride=args.train_stride,
        lgbm_params=PROFILES[args.profile],
    )
    truth = frame["truth"].to_numpy(dtype=float)
    gbm = residual_to_tvt(frame, raw_oof, tau=85.0)
    pf = _project(frame, frame["pf_tvt"].to_numpy(dtype=float))
    tune_wells, heldout_wells = _benchmark_groups(frame)
    masks = {
        "ALL": np.ones(len(frame), dtype=bool),
        "A-tune": frame["well"].isin(tune_wells).to_numpy(),
        "B-heldout": frame["well"].isin(heldout_wells).to_numpy(),
    }
    tune_mask = masks["A-tune"] if masks["A-tune"].any() else masks["ALL"]
    weight = _optimal_pf_weight(truth, gbm, pf, tune_mask)
    blend = (1.0 - weight) * gbm + weight * pf
    metrics = {
        method: {
            label: _rmse(truth, prediction, mask)
            for label, mask in masks.items()
            if mask.any()
        }
        for method, prediction in {
            "gbm": gbm,
            "pf_projected": pf,
            "blend": blend,
        }.items()
    }
    result = {
        "profile": args.profile,
        "params": PROFILES[args.profile],
        "train_stride": args.train_stride,
        "selected_pf_weight_on_A": weight,
        "metrics": metrics,
        "folds": folds,
    }
    print(json.dumps(result, indent=2, sort_keys=True), flush=True)
    output = args.cache.with_name(args.cache.stem + f"_tune_{args.profile}.json")
    output.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
    print(f"wrote {output}", flush=True)


if __name__ == "__main__":
    main()
