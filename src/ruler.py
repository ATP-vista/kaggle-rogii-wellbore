"""Compute the per-well oracle ladder on the hidden TVT suffix.

The ladder is diagnostic only.  Every model is fitted to the true evaluation
suffix of each well, so these numbers are oracle ceilings and must never be
reported as deployable validation scores.

Examples:
    .venv/bin/python src/ruler.py
    .venv/bin/python src/ruler.py --max-wells 20 --output-prefix /tmp/ruler_smoke
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TRAIN_DIR = ROOT / "data" / "raw" / "train"
DEFAULT_OUTPUT_PREFIX = ROOT / "data" / "processed" / "oracle_ruler_w773"
MODEL_NAMES = ("flat", "constant", "line", "smooth")


def _pooled_rmse(sse: float, rows: int) -> float:
    if rows <= 0:
        raise ValueError("pooled RMSE requires at least one row")
    return float(np.sqrt(sse / rows))


def _normalized_md(md: np.ndarray) -> np.ndarray:
    span = float(md[-1] - md[0])
    if not np.isfinite(span) or span <= 0.0:
        return np.zeros(len(md), dtype=float)
    return 2.0 * (md - md[0]) / span - 1.0


def _polynomial_prediction(
    x: np.ndarray,
    target: np.ndarray,
    degree: int,
) -> np.ndarray:
    design = np.polynomial.polynomial.polyvander(x, degree)
    coefficients = np.linalg.lstsq(design, target, rcond=None)[0]
    return design @ coefficients


def _robust_polynomial_prediction(
    x: np.ndarray,
    target: np.ndarray,
    *,
    degree: int = 6,
    huber_delta: float = 1.345,
    max_iterations: int = 25,
    tolerance: float = 1e-9,
) -> np.ndarray:
    """Fit a Huber IRLS polynomial and return fitted values."""

    design = np.polynomial.polynomial.polyvander(x, degree)
    coefficients = np.linalg.lstsq(design, target, rcond=None)[0]
    for _ in range(max_iterations):
        residual = target - design @ coefficients
        centered = residual - np.median(residual)
        scale = 1.4826 * float(np.median(np.abs(centered)))
        if not np.isfinite(scale) or scale <= 1e-12:
            break
        cutoff = huber_delta * scale
        weights = np.ones(len(residual), dtype=float)
        outside = np.abs(residual) > cutoff
        weights[outside] = cutoff / np.abs(residual[outside])
        sqrt_weights = np.sqrt(weights)
        updated = np.linalg.lstsq(
            design * sqrt_weights[:, None],
            target * sqrt_weights,
            rcond=None,
        )[0]
        if float(np.max(np.abs(updated - coefficients))) <= tolerance:
            coefficients = updated
            break
        coefficients = updated
    return design @ coefficients


def oracle_predictions(
    md: np.ndarray,
    truth: np.ndarray,
    carry: float,
    *,
    huber_delta: float = 1.345,
) -> dict[str, np.ndarray]:
    """Return the four oracle trajectories for one evaluation suffix."""

    md = np.asarray(md, dtype=float)
    truth = np.asarray(truth, dtype=float)
    if len(md) != len(truth) or len(truth) == 0:
        raise ValueError("md and truth must be non-empty arrays of equal length")
    if not np.isfinite(md).all() or not np.isfinite(truth).all():
        raise ValueError("md and truth must be finite")
    x = _normalized_md(md)
    residual = truth - float(carry)
    return {
        "flat": np.full(len(truth), float(carry)),
        "constant": np.full(len(truth), float(carry) + float(np.mean(residual))),
        "line": float(carry) + _polynomial_prediction(x, residual, degree=1),
        "smooth": float(carry)
        + _robust_polynomial_prediction(
            x,
            residual,
            degree=6,
            huber_delta=huber_delta,
        ),
    }


def _evaluate_well(
    path: Path,
    *,
    huber_delta: float,
) -> dict[str, float | int | str]:
    frame = pd.read_csv(path, usecols=["MD", "TVT", "TVT_input"])
    md = pd.to_numeric(frame["MD"], errors="coerce").to_numpy(dtype=float)
    truth = pd.to_numeric(frame["TVT"], errors="coerce").to_numpy(dtype=float)
    visible = pd.to_numeric(frame["TVT_input"], errors="coerce").to_numpy(dtype=float)
    evaluation_mask = np.isnan(visible) & np.isfinite(md) & np.isfinite(truth)
    if not evaluation_mask.any():
        raise ValueError(f"{path.name}: no finite hidden TVT suffix")
    first_evaluation = int(np.flatnonzero(evaluation_mask)[0])
    if np.isfinite(visible[first_evaluation:]).any():
        raise ValueError(f"{path.name}: TVT_input is not a contiguous visible prefix")
    known_indices = np.flatnonzero(np.isfinite(visible[:first_evaluation]))
    if len(known_indices) == 0:
        raise ValueError(f"{path.name}: hidden suffix has no visible TVT anchor")
    carry = float(visible[known_indices[-1]])
    eval_md = md[evaluation_mask]
    eval_truth = truth[evaluation_mask]
    predictions = oracle_predictions(
        eval_md,
        eval_truth,
        carry,
        huber_delta=huber_delta,
    )
    row: dict[str, float | int | str] = {
        "well": path.name.replace("__horizontal_well.csv", ""),
        "rows": int(len(eval_truth)),
        "first_evaluation_row": first_evaluation,
        "carry_tvt": carry,
    }
    for name, prediction in predictions.items():
        error = eval_truth - prediction
        row[f"{name}_sse"] = float(np.sum(error**2))
        row[f"{name}_rmse"] = _pooled_rmse(float(np.sum(error**2)), len(error))
    return row


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-dir", type=Path, default=DEFAULT_TRAIN_DIR)
    parser.add_argument("--output-prefix", type=Path, default=DEFAULT_OUTPUT_PREFIX)
    parser.add_argument("--max-wells", type=int)
    parser.add_argument("--huber-delta", type=float, default=1.345)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    paths = sorted(args.train_dir.glob("*__horizontal_well.csv"))
    if args.max_wells is not None:
        if args.max_wells <= 0:
            raise ValueError("--max-wells must be positive")
        paths = paths[: args.max_wells]
    if not paths:
        raise FileNotFoundError(f"no horizontal-well CSV files under {args.train_dir}")

    rows = [
        _evaluate_well(path, huber_delta=args.huber_delta)
        for path in paths
    ]
    per_well = pd.DataFrame(rows)
    total_rows = int(per_well["rows"].sum())
    summary: dict[str, object] = {
        "source_label": "[自测]",
        "interpretation": (
            "Per-well truth-fitted oracle ceilings; not deployable validation scores."
        ),
        "wells": int(len(per_well)),
        "rows": total_rows,
        "evaluation_mask": "TVT_input is NaN and MD/TVT are finite",
        "smooth_definition": {
            "basis": "degree-6 polynomial over MD normalized to [-1,1]",
            "fit": "Huber IRLS",
            "huber_delta": float(args.huber_delta),
        },
        "pooled_rmse": {
            name: _pooled_rmse(
                float(per_well[f"{name}_sse"].sum()),
                total_rows,
            )
            for name in MODEL_NAMES
        },
    }
    args.output_prefix.parent.mkdir(parents=True, exist_ok=True)
    per_well_path = args.output_prefix.with_name(
        args.output_prefix.name + "_per_well.csv"
    )
    summary_path = args.output_prefix.with_name(
        args.output_prefix.name + "_summary.json"
    )
    per_well.to_csv(per_well_path, index=False)
    summary_path.write_text(
        json.dumps(summary, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2, sort_keys=True), flush=True)
    print(f"wrote {per_well_path}", flush=True)
    print(f"wrote {summary_path}", flush=True)


if __name__ == "__main__":
    main()
