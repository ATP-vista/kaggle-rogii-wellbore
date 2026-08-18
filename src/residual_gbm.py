"""Leakage-safe residual LightGBM branch for Gate 2.

The model predicts ``TVT - last_known_TVT`` only for the hidden interval.  All
features are built from columns available during competition inference:

* horizontal well: MD, X, Y, Z, GR, TVT_input
* typewell: TVT, GR
* particle-filter predictions and likelihood diagnostics computed from those
  same inputs

Training and validation must be split by well.  ``train_group_oof`` enforces
that contract and returns honest out-of-fold predictions for every row.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np
import pandas as pd

from particle_filter import predict_well_pf

try:
    from neighbors import NEIGHBOR_FEATURE_COLUMNS
except ModuleNotFoundError:
    # ``notebooks/build_notebook.py gate2`` inlines this module without the
    # optional G3.2 neighbor module.  Keep the leakage audit self-contained.
    NEIGHBOR_FEATURE_COLUMNS = (
        "nb_tvt",
        "nb_delta",
        "nb_pf_diff",
        "nb_dip",
        "nb_dU_min",
        "nb_dU_max",
    )


HW_INFERENCE_COLUMNS = ("MD", "X", "Y", "Z", "GR", "TVT_input")
TW_INFERENCE_COLUMNS = ("TVT", "GR")
NON_FEATURE_COLUMNS = {
    "well",
    "row_index",
    "eval_order",
    "target",
    "truth",
}
FORBIDDEN_TRAIN_COLUMNS = {
    "TVT",
    "ANCC",
    "ASTNU",
    "ASTNL",
    "EGFDU",
    "EGFDL",
    "BUDA",
    "Geology",
}


@dataclass
class PFDiagnostics:
    """PF ensemble output plus trajectory-level confidence diagnostics."""

    prediction: np.ndarray
    point_std: np.ndarray
    log_likelihoods: np.ndarray
    best_loglik_per_step: float
    mean_loglik_per_step: float
    spread_loglik_per_step: float
    normalized_entropy: float
    effective_seeds: float


def _finite_series(values: Sequence[float], fallback: float = 0.0) -> np.ndarray:
    series = pd.Series(np.asarray(values, dtype=float))
    finite = series.replace([np.inf, -np.inf], np.nan)
    if finite.notna().any():
        finite = finite.interpolate(limit_direction="both")
        fill = float(finite.median())
    else:
        fill = float(fallback)
    return finite.fillna(fill).to_numpy(dtype=float)


def _safe_step_derivative(values: np.ndarray, md: np.ndarray) -> np.ndarray:
    values = np.asarray(values, dtype=float)
    md = np.asarray(md, dtype=float)
    result = np.zeros(len(values), dtype=float)
    if len(values) < 2:
        return result
    delta_md = np.diff(md)
    delta_value = np.diff(values)
    valid = np.isfinite(delta_md) & np.isfinite(delta_value) & (delta_md > 1e-9)
    result[1:] = np.divide(
        delta_value,
        delta_md,
        out=np.zeros_like(delta_value, dtype=float),
        where=valid,
    )
    result[0] = result[1]
    return result


def _tail_slope(
    md: np.ndarray,
    values: np.ndarray,
    known: np.ndarray,
    tail_points: int = 30,
) -> float:
    indices = np.flatnonzero(known)
    if len(indices) < 3:
        return 0.0
    indices = indices[-min(len(indices), int(tail_points) + 1) :]
    dmd = np.diff(md[indices])
    dv = np.diff(values[indices])
    valid = np.isfinite(dmd) & np.isfinite(dv) & (dmd > 1e-9)
    if valid.sum() == 0:
        return 0.0
    return float(np.median(dv[valid] / dmd[valid]))


def predict_pf_with_diagnostics(
    hw: pd.DataFrame,
    tw: pd.DataFrame,
    *,
    n_seeds: int = 8,
    likelihood_scale: float = 5.0,
    hold_weight: float = 0.0,
    **pf_params: Any,
) -> PFDiagnostics:
    """Reproduce the PF likelihood ensemble and expose confidence features."""
    if n_seeds < 1:
        raise ValueError("n_seeds must be at least 1")
    predictions: list[np.ndarray] = []
    log_likelihoods: list[float] = []
    for seed in range(int(n_seeds)):
        prediction, log_likelihood = predict_well_pf(
            hw.loc[:, HW_INFERENCE_COLUMNS].copy(),
            tw.loc[:, TW_INFERENCE_COLUMNS].copy(),
            seed=seed,
            _return_log_likelihood=True,
            **pf_params,
        )
        predictions.append(np.asarray(prediction, dtype=float))
        log_likelihoods.append(float(log_likelihood))

    stack = np.stack(predictions)
    log_likelihoods_array = np.asarray(log_likelihoods, dtype=float)
    finite_logs = np.where(np.isfinite(log_likelihoods_array), log_likelihoods_array, -1e300)
    scaled = (finite_logs - np.max(finite_logs)) / max(float(likelihood_scale), 1e-6)
    weights = np.exp(np.clip(scaled, -700.0, 0.0))
    if not np.isfinite(weights).all() or weights.sum() <= 0:
        weights = np.ones(len(weights), dtype=float)
    weights /= weights.sum()

    ensemble = np.average(stack, axis=0, weights=weights)
    centered = stack - ensemble[None, :]
    point_std = np.sqrt(np.average(centered**2, axis=0, weights=weights))

    tvt_input = hw["TVT_input"].to_numpy(dtype=float)
    known = np.isfinite(tvt_input)
    ps_index = int(np.flatnonzero(known)[-1]) if known.any() else -1
    eval_steps = int(np.sum(~known & (np.arange(len(hw)) > ps_index)))
    eval_steps = max(eval_steps, 1)
    if known.any():
        carry = float(tvt_input[known][-1])
        unknown = ~known
        hold_weight = float(np.clip(hold_weight, 0.0, 1.0))
        ensemble[unknown] = (
            (1.0 - hold_weight) * ensemble[unknown] + hold_weight * carry
        )

    entropy = -float(np.sum(weights * np.log(np.maximum(weights, 1e-300))))
    normalized_entropy = entropy / np.log(len(weights)) if len(weights) > 1 else 1.0
    effective_seeds = float(1.0 / np.sum(weights**2))
    return PFDiagnostics(
        prediction=ensemble,
        point_std=point_std,
        log_likelihoods=log_likelihoods_array,
        best_loglik_per_step=float(np.max(finite_logs) / eval_steps),
        mean_loglik_per_step=float(np.sum(weights * finite_logs) / eval_steps),
        spread_loglik_per_step=float(np.std(finite_logs) / eval_steps),
        normalized_entropy=float(normalized_entropy),
        effective_seeds=effective_seeds,
    )


def _clean_typewell(tw: pd.DataFrame) -> pd.DataFrame:
    missing = [column for column in TW_INFERENCE_COLUMNS if column not in tw]
    if missing:
        raise ValueError(f"typewell missing inference columns: {missing}")
    clean = tw.loc[:, TW_INFERENCE_COLUMNS].copy()
    for column in TW_INFERENCE_COLUMNS:
        clean[column] = pd.to_numeric(clean[column], errors="coerce")
    clean = clean.replace([np.inf, -np.inf], np.nan).dropna()
    clean = clean.groupby("TVT", as_index=False, sort=True)["GR"].mean()
    if len(clean) < 3:
        raise ValueError("typewell has fewer than 3 finite TVT/GR rows")
    return clean


def build_well_features(
    well: str,
    hw: pd.DataFrame,
    tw: pd.DataFrame,
    *,
    pf: PFDiagnostics,
    include_target: bool,
) -> pd.DataFrame:
    """Build hidden-interval features for one well in original row identity."""
    missing = [column for column in HW_INFERENCE_COLUMNS if column not in hw]
    if missing:
        raise ValueError(f"horizontal well missing inference columns: {missing}")
    if len(pf.prediction) != len(hw) or len(pf.point_std) != len(hw):
        raise ValueError("PF diagnostics length does not match horizontal well")

    original_rows = np.arange(len(hw), dtype=int)
    order = np.argsort(pd.to_numeric(hw["MD"], errors="coerce"), kind="stable")
    sorted_hw = hw.iloc[order].reset_index(drop=True)
    sorted_rows = original_rows[order]
    pf_prediction = np.asarray(pf.prediction, dtype=float)[order]
    pf_point_std = np.asarray(pf.point_std, dtype=float)[order]

    md = _finite_series(sorted_hw["MD"])
    x = _finite_series(sorted_hw["X"])
    y = _finite_series(sorted_hw["Y"])
    z = _finite_series(sorted_hw["Z"])
    gr = _finite_series(sorted_hw["GR"])
    tvt_input = pd.to_numeric(sorted_hw["TVT_input"], errors="coerce").to_numpy(dtype=float)
    known = np.isfinite(tvt_input)
    if known.sum() < 3:
        raise ValueError("well has fewer than 3 known TVT_input rows")
    ps_index = int(np.flatnonzero(known)[-1])
    eval_indices = np.flatnonzero(~known & (np.arange(len(sorted_hw)) > ps_index))
    if len(eval_indices) == 0:
        raise ValueError("well has no hidden rows after the last known TVT_input")

    clean_tw = _clean_typewell(tw)
    tw_tvt = clean_tw["TVT"].to_numpy(dtype=float)
    tw_gr = clean_tw["GR"].to_numpy(dtype=float)

    baseline = float(tvt_input[ps_index])
    ps_md = float(md[ps_index])
    ps_x = float(x[ps_index])
    ps_y = float(y[ps_index])
    ps_z = float(z[ps_index])
    ps_u = baseline + ps_z
    eval_md = md[eval_indices]
    md_since = np.maximum(eval_md - ps_md, 0.0)
    eval_span = max(float(eval_md[-1] - ps_md), 1.0)
    md_fraction = md_since / eval_span

    gr_series = pd.Series(gr)
    gr_dmd = _safe_step_derivative(gr, md)
    gr_dmd2 = _safe_step_derivative(gr_dmd, md)
    dx_dmd = _safe_step_derivative(x, md)
    dy_dmd = _safe_step_derivative(y, md)
    dz_dmd = _safe_step_derivative(z, md)

    known_u = tvt_input + z
    tail_du_dmd = _tail_slope(md, known_u, known)
    tail_dtvt_dmd = _tail_slope(md, tvt_input, known)
    known_tvt = tvt_input[known]
    known_gr = gr[known]
    known_z = z[known]

    n_eval = len(eval_indices)

    def scalar(value: float) -> np.ndarray:
        return np.full(n_eval, float(value), dtype=np.float32)

    data: dict[str, Any] = {
        "well": well,
        "row_index": sorted_rows[eval_indices],
        "eval_order": np.arange(n_eval, dtype=np.int32),
        "baseline": scalar(baseline),
        "last_known_tvt": scalar(baseline),
        "ps_md": scalar(ps_md),
        "ps_u": scalar(ps_u),
        "md": eval_md.astype(np.float32),
        "md_since": md_since.astype(np.float32),
        "md_fraction": md_fraction.astype(np.float32),
        "md_fraction2": (md_fraction**2).astype(np.float32),
        "sqrt_md_fraction": np.sqrt(md_fraction).astype(np.float32),
        "x": x[eval_indices].astype(np.float32),
        "y": y[eval_indices].astype(np.float32),
        "z": z[eval_indices].astype(np.float32),
        "dx_ps": (x[eval_indices] - ps_x).astype(np.float32),
        "dy_ps": (y[eval_indices] - ps_y).astype(np.float32),
        "dz_ps": (z[eval_indices] - ps_z).astype(np.float32),
        "dxy_ps": np.hypot(x[eval_indices] - ps_x, y[eval_indices] - ps_y).astype(
            np.float32
        ),
        "dx_dmd": dx_dmd[eval_indices].astype(np.float32),
        "dy_dmd": dy_dmd[eval_indices].astype(np.float32),
        "dz_dmd": dz_dmd[eval_indices].astype(np.float32),
        "gr": gr[eval_indices].astype(np.float32),
        "gr_dmd": gr_dmd[eval_indices].astype(np.float32),
        "gr_dmd2": gr_dmd2[eval_indices].astype(np.float32),
        "tail_du_dmd": scalar(tail_du_dmd),
        "tail_dtvt_dmd": scalar(tail_dtvt_dmd),
        "known_rows": scalar(int(known.sum())),
        "eval_rows": scalar(n_eval),
        "known_tvt_range": scalar(float(np.ptp(known_tvt))),
        "known_tvt_std": scalar(float(np.std(known_tvt))),
        "known_gr_mean": scalar(float(np.mean(known_gr))),
        "known_gr_std": scalar(float(np.std(known_gr))),
        "known_z_range": scalar(float(np.ptp(known_z))),
        "pf_tvt": pf_prediction[eval_indices].astype(np.float32),
        "pf_delta": (pf_prediction[eval_indices] - baseline).astype(np.float32),
        "pf_u_delta": (
            pf_prediction[eval_indices] + z[eval_indices] - ps_u
        ).astype(np.float32),
        "pf_seed_std": pf_point_std[eval_indices].astype(np.float32),
        "pf_best_loglik_step": scalar(pf.best_loglik_per_step),
        "pf_mean_loglik_step": scalar(pf.mean_loglik_per_step),
        "pf_spread_loglik_step": scalar(pf.spread_loglik_per_step),
        "pf_seed_entropy": scalar(pf.normalized_entropy),
        "pf_effective_seeds": scalar(pf.effective_seeds),
        "tw_tvt_min": scalar(float(tw_tvt[0])),
        "tw_tvt_max": scalar(float(tw_tvt[-1])),
        "tw_tvt_span": scalar(float(np.ptp(tw_tvt))),
        "tw_gr_mean": scalar(float(np.mean(tw_gr))),
        "tw_gr_std": scalar(float(np.std(tw_gr))),
        "tw_gr_min": scalar(float(np.min(tw_gr))),
        "tw_gr_max": scalar(float(np.max(tw_gr))),
        "tw_gr_range": scalar(float(np.ptp(tw_gr))),
    }

    for window in (5, 21, 51, 101):
        rolling = gr_series.rolling(window, center=True, min_periods=1)
        data[f"gr_mean_{window}"] = rolling.mean().to_numpy(dtype=float)[
            eval_indices
        ].astype(np.float32)
        data[f"gr_std_{window}"] = (
            rolling.std().fillna(0.0).to_numpy(dtype=float)[eval_indices].astype(np.float32)
        )
        data[f"gr_min_{window}"] = rolling.min().to_numpy(dtype=float)[
            eval_indices
        ].astype(np.float32)
        data[f"gr_max_{window}"] = rolling.max().to_numpy(dtype=float)[
            eval_indices
        ].astype(np.float32)
        if window in (21, 101):
            data[f"gr_q25_{window}"] = rolling.quantile(0.25).to_numpy(dtype=float)[
                eval_indices
            ].astype(np.float32)
            data[f"gr_q75_{window}"] = rolling.quantile(0.75).to_numpy(dtype=float)[
                eval_indices
            ].astype(np.float32)

    expected_at_pf = np.interp(pf_prediction[eval_indices], tw_tvt, tw_gr)
    expected_at_carry = float(np.interp(baseline, tw_tvt, tw_gr))
    data["gr_minus_tw_pf"] = (gr[eval_indices] - expected_at_pf).astype(np.float32)
    data["gr_minus_tw_carry"] = (gr[eval_indices] - expected_at_carry).astype(
        np.float32
    )
    for offset in (-20.0, -10.0, -5.0, 5.0, 10.0, 20.0):
        expected = np.interp(pf_prediction[eval_indices] + offset, tw_tvt, tw_gr)
        suffix = f"m{abs(int(offset))}" if offset < 0 else f"p{int(offset)}"
        data[f"gr_minus_tw_pf_{suffix}"] = (gr[eval_indices] - expected).astype(
            np.float32
        )

    frame = pd.DataFrame(data)
    if include_target:
        if "TVT" not in sorted_hw:
            raise ValueError("training well is missing TVT truth")
        truth = pd.to_numeric(sorted_hw["TVT"], errors="coerce").to_numpy(dtype=float)[
            eval_indices
        ]
        if not np.isfinite(truth).all():
            raise ValueError("training target contains non-finite hidden TVT")
        frame["truth"] = truth.astype(np.float32)
        frame["target"] = (truth - baseline).astype(np.float32)

    feature_columns = infer_feature_columns(frame)
    assert_no_leakage(feature_columns)
    frame[feature_columns] = frame[feature_columns].replace([np.inf, -np.inf], np.nan)
    return frame


def infer_feature_columns(frame: pd.DataFrame) -> list[str]:
    return [column for column in frame.columns if column not in NON_FEATURE_COLUMNS]


def assert_no_leakage(feature_columns: Sequence[str]) -> None:
    """Reject exact training-only columns and accidental target/truth features."""
    forbidden = set(feature_columns) & (FORBIDDEN_TRAIN_COLUMNS | NON_FEATURE_COLUMNS)
    if forbidden:
        raise ValueError(f"forbidden feature columns: {sorted(forbidden)}")
    for column in feature_columns:
        lower = column.lower()
        if lower in {"target", "truth", "tvt"}:
            raise ValueError(f"target leakage feature: {column}")
        if lower.startswith("nb_") and column not in NEIGHBOR_FEATURE_COLUMNS:
            raise ValueError(f"unreviewed neighbor feature: {column}")


def warmup_factor(md_since: Sequence[float], tau: float = 85.0) -> np.ndarray:
    md_since_array = np.maximum(np.asarray(md_since, dtype=float), 0.0)
    if tau <= 1e-9:
        return np.ones_like(md_since_array)
    return 1.0 - np.exp(-md_since_array / float(tau))


def residual_to_tvt(
    frame: pd.DataFrame,
    residual_prediction: Sequence[float],
    *,
    tau: float = 85.0,
    alpha: float = 1.0,
) -> np.ndarray:
    residual = np.asarray(residual_prediction, dtype=float)
    if len(residual) != len(frame):
        raise ValueError("residual prediction length does not match feature frame")
    damped = float(alpha) * warmup_factor(frame["md_since"], tau) * residual
    return frame["baseline"].to_numpy(dtype=float) + damped


def train_group_oof(
    frame: pd.DataFrame,
    *,
    feature_columns: Sequence[str] | None = None,
    n_splits: int = 5,
    seed: int = 2026,
    train_stride: int = 5,
    lgbm_params: dict[str, Any] | None = None,
) -> tuple[np.ndarray, list[Any], list[dict[str, Any]], list[str]]:
    """Fit well-grouped LightGBM folds and return row-aligned OOF residuals."""
    from lightgbm import LGBMRegressor, early_stopping, log_evaluation
    from sklearn.model_selection import GroupKFold

    if "target" not in frame or "well" not in frame:
        raise ValueError("training frame requires target and well columns")
    feature_columns = (
        list(feature_columns) if feature_columns is not None else infer_feature_columns(frame)
    )
    assert_no_leakage(feature_columns)
    groups = frame["well"].astype(str).to_numpy()
    unique_groups = np.unique(groups)
    if len(unique_groups) < n_splits:
        raise ValueError("fewer unique wells than GroupKFold splits")
    if train_stride < 1:
        raise ValueError("train_stride must be at least 1")

    splitter = GroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    x = frame.loc[:, feature_columns]
    y = frame["target"].to_numpy(dtype=float)
    oof = np.full(len(frame), np.nan, dtype=float)
    models: list[Any] = []
    fold_reports: list[dict[str, Any]] = []
    base_params: dict[str, Any] = {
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
        "n_jobs": -1,
        "random_state": seed,
    }
    if lgbm_params:
        base_params.update(lgbm_params)

    for fold, (train_indices, valid_indices) in enumerate(
        splitter.split(x, y, groups=groups)
    ):
        train_wells = set(groups[train_indices])
        valid_wells = set(groups[valid_indices])
        overlap = train_wells & valid_wells
        if overlap:
            raise RuntimeError(f"GroupKFold leakage in fold {fold}: {sorted(overlap)[:3]}")

        stride_mask = (
            frame.iloc[train_indices]["eval_order"].to_numpy(dtype=int) % train_stride == 0
        )
        fit_indices = train_indices[stride_mask]
        model_params = dict(base_params)
        model_params["random_state"] = seed + fold
        model = LGBMRegressor(**model_params)
        model.fit(
            x.iloc[fit_indices],
            y[fit_indices],
            eval_X=x.iloc[valid_indices],
            eval_y=y[valid_indices],
            eval_metric="rmse",
            callbacks=[
                early_stopping(stopping_rounds=150, verbose=False),
                log_evaluation(period=0),
            ],
        )
        best_iteration = int(model.best_iteration_ or model.n_estimators)
        prediction = model.predict(x.iloc[valid_indices], num_iteration=best_iteration)
        oof[valid_indices] = prediction
        rmse = float(np.sqrt(np.mean((y[valid_indices] - prediction) ** 2)))
        fold_reports.append(
            {
                "fold": fold,
                "train_wells": len(train_wells),
                "valid_wells": len(valid_wells),
                "fit_rows": len(fit_indices),
                "valid_rows": len(valid_indices),
                "best_iteration": best_iteration,
                "residual_rmse": rmse,
                "well_overlap": 0,
            }
        )
        models.append(model)

    if not np.isfinite(oof).all():
        raise RuntimeError("OOF predictions contain missing or non-finite values")
    return oof, models, fold_reports, feature_columns


def predict_model_ensemble(
    models: Sequence[Any],
    frame: pd.DataFrame,
    feature_columns: Sequence[str],
) -> np.ndarray:
    if not models:
        raise ValueError("at least one fitted model is required")
    assert_no_leakage(feature_columns)
    predictions = []
    for model in models:
        best_iteration = int(
            getattr(model, "best_iteration_", 0)
            or max(int(getattr(model, "best_iteration", 0)), 0)
        )
        if best_iteration <= 0:
            current_iteration = getattr(model, "current_iteration", None)
            if callable(current_iteration):
                best_iteration = int(current_iteration())
        if best_iteration <= 0:
            best_iteration = int(getattr(model, "n_estimators", 0))
        num_iteration = best_iteration if best_iteration > 0 else None
        predictions.append(
            model.predict(frame.loc[:, feature_columns], num_iteration=num_iteration)
        )
    return np.mean(np.stack(predictions), axis=0)


__all__ = [
    "FORBIDDEN_TRAIN_COLUMNS",
    "HW_INFERENCE_COLUMNS",
    "NON_FEATURE_COLUMNS",
    "NEIGHBOR_FEATURE_COLUMNS",
    "PFDiagnostics",
    "TW_INFERENCE_COLUMNS",
    "assert_no_leakage",
    "build_well_features",
    "infer_feature_columns",
    "predict_model_ensemble",
    "predict_pf_with_diagnostics",
    "residual_to_tvt",
    "train_group_oof",
    "warmup_factor",
]
