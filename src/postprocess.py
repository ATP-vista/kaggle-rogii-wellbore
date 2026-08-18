"""Gate 2 trajectory post-processing.

The projection operates on the structural coordinate ``U = TVT + Z``.  It
fits a robust low-order polynomial against normalized measured depth and then
blends the smooth projection with the original trajectory.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd


def robust_polynomial_values(
    x: Sequence[float],
    y: Sequence[float],
    *,
    degree: int = 5,
    iterations: int = 4,
    cauchy_scale: float = 2.0,
) -> np.ndarray:
    """Return iteratively reweighted polynomial fitted values."""
    x_array = np.asarray(x, dtype=float)
    y_array = np.asarray(y, dtype=float)
    valid = np.isfinite(x_array) & np.isfinite(y_array)
    result = y_array.copy()
    degree = int(degree)
    if degree < 0 or valid.sum() < degree + 2:
        return result

    xv = x_array[valid]
    yv = y_array[valid]
    try:
        coefficients = np.polyfit(xv, yv, degree)
        for _ in range(max(int(iterations), 0)):
            residual = yv - np.polyval(coefficients, xv)
            centered = residual - np.median(residual)
            scale = 1.4826 * np.median(np.abs(centered)) + 1e-6
            weights = 1.0 / (
                1.0 + (residual / max(float(cauchy_scale) * scale, 1e-6)) ** 2
            )
            coefficients = np.polyfit(xv, yv, degree, w=weights)
        result[valid] = np.polyval(coefficients, xv)
    except (ValueError, TypeError, FloatingPointError, np.linalg.LinAlgError):
        return y_array.copy()
    return result


def project_u_values(
    md: Sequence[float],
    z: Sequence[float],
    tvt_prediction: Sequence[float],
    *,
    ps_md: float,
    anchor_u: float,
    degree: int = 5,
    blend: float = 0.75,
) -> np.ndarray:
    """Project one hidden trajectory in U-space and preserve row order."""
    md_array = np.asarray(md, dtype=float)
    z_array = np.asarray(z, dtype=float)
    tvt_array = np.asarray(tvt_prediction, dtype=float)
    if not (len(md_array) == len(z_array) == len(tvt_array)):
        raise ValueError("md, z, and tvt_prediction lengths differ")
    if len(tvt_array) == 0:
        return tvt_array.copy()
    if not (
        np.isfinite(md_array).all()
        and np.isfinite(z_array).all()
        and np.isfinite(tvt_array).all()
    ):
        return tvt_array.copy()

    order = np.argsort(md_array, kind="stable")
    inverse = np.empty_like(order)
    inverse[order] = np.arange(len(order))
    md_sorted = md_array[order]
    z_sorted = z_array[order]
    tvt_sorted = tvt_array[order]
    span = max(float(md_sorted[-1] - ps_md), 1e-6)
    normalized_md = (md_sorted - float(ps_md)) / span
    u_delta = tvt_sorted + z_sorted - float(anchor_u)
    fitted_delta = robust_polynomial_values(
        normalized_md,
        u_delta,
        degree=degree,
    )
    projected = float(anchor_u) + fitted_delta - z_sorted
    weight = float(np.clip(blend, 0.0, 1.0))
    output = (1.0 - weight) * tvt_sorted + weight * projected
    if not np.isfinite(output).all():
        output = tvt_sorted
    return output[inverse]


def project_u_trajectory(
    hw: pd.DataFrame,
    tvt_prediction: Sequence[float],
    *,
    degree: int = 5,
    blend: float = 0.75,
) -> np.ndarray:
    """Apply U projection to the hidden interval of a full well prediction."""
    required = {"MD", "Z", "TVT_input"}
    missing = sorted(required - set(hw.columns))
    if missing:
        raise ValueError(f"horizontal well missing columns: {missing}")
    prediction = np.asarray(tvt_prediction, dtype=float)
    if len(prediction) != len(hw):
        raise ValueError("prediction length does not match horizontal well")

    order = np.argsort(pd.to_numeric(hw["MD"], errors="coerce"), kind="stable")
    inverse = np.empty_like(order)
    inverse[order] = np.arange(len(order))
    sorted_hw = hw.iloc[order].reset_index(drop=True)
    sorted_prediction = prediction[order].copy()
    tvt_input = pd.to_numeric(sorted_hw["TVT_input"], errors="coerce").to_numpy(
        dtype=float
    )
    known = np.isfinite(tvt_input)
    if not known.any():
        return prediction.copy()
    ps_index = int(np.flatnonzero(known)[-1])
    hidden = np.flatnonzero(~known & (np.arange(len(sorted_hw)) > ps_index))
    if len(hidden) == 0:
        return prediction.copy()

    md = pd.to_numeric(sorted_hw["MD"], errors="coerce").to_numpy(dtype=float)
    z = pd.to_numeric(sorted_hw["Z"], errors="coerce").to_numpy(dtype=float)
    sorted_prediction[hidden] = project_u_values(
        md[hidden],
        z[hidden],
        sorted_prediction[hidden],
        ps_md=float(md[ps_index]),
        anchor_u=float(tvt_input[ps_index] + z[ps_index]),
        degree=degree,
        blend=blend,
    )
    sorted_prediction[known] = tvt_input[known]
    return sorted_prediction[inverse]


def blend_trajectories(
    pf_prediction: Sequence[float],
    residual_gbm_prediction: Sequence[float],
    *,
    pf_weight: float,
) -> np.ndarray:
    pf = np.asarray(pf_prediction, dtype=float)
    gbm = np.asarray(residual_gbm_prediction, dtype=float)
    if len(pf) != len(gbm):
        raise ValueError("trajectory lengths differ")
    weight = float(np.clip(pf_weight, 0.0, 1.0))
    return weight * pf + (1.0 - weight) * gbm


__all__ = [
    "blend_trajectories",
    "project_u_trajectory",
    "project_u_values",
    "robust_polynomial_values",
]
