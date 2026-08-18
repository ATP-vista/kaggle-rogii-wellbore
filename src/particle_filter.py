"""Particle-filter geosteering model for TVT prediction.

The filter only consumes columns available at inference time:

* horizontal well: MD, X, Y, Z, GR, TVT_input
* typewell: TVT, GR (Geology is intentionally not required)

Particles represent ``(tvt, v)`` where ``v = dTVT / dMD``.  The motion model
encodes the strong prior that horizontal-well TVT paths are smooth and have a
small local dip.  GR observations update particle weights against a calibrated
typewell/self-well reference.  An optional local normalized cross-correlation
(NCC) likelihood compares GR shape instead of amplitude alone.
"""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import pandas as pd


_HW_COLUMNS = ("MD", "X", "Y", "Z", "GR", "TVT_input")
_TW_COLUMNS = ("TVT", "GR")


def _carry_fallback(tvt_input: np.ndarray, default: float = 0.0) -> np.ndarray:
    """Fill unknown values with the last finite input value."""
    out = np.asarray(tvt_input, dtype=float).copy()
    known = np.isfinite(out)
    fill = float(out[known][-1]) if known.any() else float(default)
    out[~known] = fill
    return out


def _calibrate_gr(
    gr_horizontal: np.ndarray,
    gr_typewell: np.ndarray,
    shrink: float,
) -> tuple[float, float]:
    """Robustly fit ``horizontal_GR ~= a * typewell_GR + b``.

    The fitted transform is shrunk toward identity because a noisy known zone
    can otherwise over-calibrate the forward model.
    """
    valid = np.isfinite(gr_horizontal) & np.isfinite(gr_typewell)
    if valid.sum() < 10 or np.std(gr_typewell[valid]) < 1e-6:
        return 1.0, 0.0
    x = gr_typewell[valid]
    y = gr_horizontal[valid]
    design = np.column_stack([x, np.ones(len(x))])
    coefficients, *_ = np.linalg.lstsq(design, y, rcond=None)
    for _ in range(4):
        residual = y - design @ coefficients
        scale = _robust_scale(residual, minimum=1.0)
        weights = np.minimum(1.0, 1.5 * scale / np.maximum(np.abs(residual), 1e-12))
        coefficients, *_ = np.linalg.lstsq(
            design * np.sqrt(weights[:, None]),
            y * np.sqrt(weights),
            rcond=None,
        )
    a, b = coefficients
    if not np.isfinite(a) or not np.isfinite(b) or a <= 0:
        return 1.0, 0.0
    shrink = float(np.clip(shrink, 0.0, 1.0))
    return float(1.0 + shrink * (a - 1.0)), float(shrink * b)


def _robust_scale(values: np.ndarray, minimum: float = 1.0) -> float:
    """Return a finite MAD-based scale."""
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if len(values) < 5:
        return float(minimum)
    median = np.median(values)
    scale = 1.4826 * np.median(np.abs(values - median))
    return float(max(scale, minimum)) if np.isfinite(scale) else float(minimum)


def _prepare_reference(
    tw: pd.DataFrame,
    tvt_known: np.ndarray,
    gr_known: np.ndarray,
    *,
    grid_res: float,
    use_self: bool,
    self_weight: float,
    calibration_shrink: float,
) -> tuple[np.ndarray, np.ndarray, float]:
    """Build a calibrated, regularly sampled GR(TVT) reference.

    Typewell duplicate TVT samples are averaged.  Within the TVT range covered
    by the known part of the horizontal well, a binned self-reference can be
    blended in because it usually has higher sampling resolution.
    """
    clean = tw.loc[:, _TW_COLUMNS].replace([np.inf, -np.inf], np.nan).dropna()
    if len(clean) < 10:
        raise ValueError("typewell has fewer than 10 finite TVT/GR rows")
    clean = clean.groupby("TVT", as_index=False, sort=True)["GR"].mean()
    tw_tvt = clean["TVT"].to_numpy(dtype=float)
    tw_gr = clean["GR"].to_numpy(dtype=float)
    if len(tw_tvt) < 10 or tw_tvt[-1] - tw_tvt[0] <= grid_res:
        raise ValueError("typewell TVT support is degenerate")

    type_at_known = np.interp(tvt_known, tw_tvt, tw_gr)
    a, b = _calibrate_gr(gr_known, type_at_known, calibration_shrink)
    calibrated = a * tw_gr + b

    grid = np.arange(tw_tvt[0], tw_tvt[-1] + 0.5 * grid_res, grid_res)
    reference = np.interp(grid, tw_tvt, calibrated)

    if use_self and self_weight > 0:
        valid = np.isfinite(tvt_known) & np.isfinite(gr_known)
        if valid.sum() >= 10:
            indices = np.rint((tvt_known[valid] - grid[0]) / grid_res).astype(int)
            inside = (indices >= 0) & (indices < len(grid))
            indices = indices[inside]
            values = gr_known[valid][inside]
            sums = np.bincount(indices, weights=values, minlength=len(grid))
            counts = np.bincount(indices, minlength=len(grid))
            occupied = counts > 0
            if occupied.sum() >= 2:
                first, last = np.flatnonzero(occupied)[[0, -1]]
                segment = np.arange(first, last + 1)
                self_gr = np.interp(segment, np.flatnonzero(occupied), sums[occupied] / counts[occupied])
                w = float(np.clip(self_weight, 0.0, 1.0))
                reference[segment] = (1.0 - w) * reference[segment] + w * self_gr

    residual = gr_known - np.interp(tvt_known, grid, reference)
    observation_scale = _robust_scale(residual, minimum=10.0)
    return grid, reference, observation_scale


def _tail_dip(
    md: np.ndarray,
    z: np.ndarray,
    tvt_input: np.ndarray,
    known: np.ndarray,
    *,
    n_tail: int,
    horizontal_dz_max: float,
    v_max: float,
    structural: bool,
) -> float:
    """Estimate terminal dTVT/dMD or d(TVT+Z)/dMD from the known leg."""
    known_indices = np.flatnonzero(known)
    if len(known_indices) < 3:
        return 0.0
    tail = known_indices[-min(int(n_tail) + 1, len(known_indices)) :]
    dmd = np.diff(md[tail])
    dtvt = np.diff(tvt_input[tail])
    dz = np.diff(z[tail])
    state_delta = dtvt + dz if structural else dtvt
    valid = np.isfinite(dmd) & np.isfinite(dtvt) & (dmd > 0)
    if np.isfinite(z[tail]).all():
        valid &= np.abs(dz / np.maximum(dmd, 1e-12)) < horizontal_dz_max
    slopes = state_delta[valid] / dmd[valid]
    if len(slopes) < 5:
        valid = np.isfinite(dmd) & np.isfinite(dtvt) & (dmd > 0)
        slopes = state_delta[valid] / dmd[valid]
    if len(slopes) == 0:
        return 0.0
    return float(np.clip(np.median(slopes), -v_max, v_max))


def _neighbor_values(
    neighbors: Mapping[str, object] | None,
) -> tuple[float, float | None, float | None, float]:
    """Normalize the optional neighbor prior without requiring a fixed builder API."""
    if not neighbors:
        return 0.0, None, None, 0.0
    dip = neighbors.get("dip", neighbors.get("v_mean", 0.0))
    lo = neighbors.get("tvt_min")
    hi = neighbors.get("tvt_max")
    strength = neighbors.get("strength", 1.0)
    dip = float(dip) if np.isfinite(dip) else 0.0
    lo = float(lo) if lo is not None and np.isfinite(lo) else None
    hi = float(hi) if hi is not None and np.isfinite(hi) else None
    strength = float(max(strength, 0.0)) if np.isfinite(strength) else 0.0
    return dip, lo, hi, strength


def _systematic_resample(weights: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Systematic resampling in O(K)."""
    count = len(weights)
    positions = (rng.random() + np.arange(count)) / count
    cumulative = np.cumsum(weights)
    cumulative[-1] = 1.0
    return np.searchsorted(cumulative, positions, side="right")


def _predict_reference_core(
    hw: pd.DataFrame,
    tw: pd.DataFrame,
    *,
    seed: int,
    n_particles: int,
    sigma_t0: float,
    sigma_v0: float,
    sigma_t: float,
    sigma_v: float,
    rho: float,
    ess_fraction: float,
    roughen_t: float,
    roughen_v: float,
    _return_log_likelihood: bool,
) -> np.ndarray | tuple[np.ndarray, float]:
    """Clean reproduction of the public U=TVT+Z particle-filter core."""
    order = np.argsort(hw["MD"].to_numpy(dtype=float), kind="stable")
    inverse = np.empty_like(order)
    inverse[order] = np.arange(len(order))
    sorted_hw = hw.iloc[order].reset_index(drop=True)

    out = sorted_hw["TVT_input"].to_numpy(dtype=float).copy()
    known = np.isfinite(out)
    tw_clean = tw.loc[:, _TW_COLUMNS].copy()
    tw_clean["TVT"] = pd.to_numeric(tw_clean["TVT"], errors="coerce")
    tw_clean["GR"] = pd.to_numeric(tw_clean["GR"], errors="coerce")
    tw_clean = tw_clean.dropna(subset=["TVT"]).sort_values("TVT", kind="stable")
    tw_mean = float(tw_clean["GR"].mean())
    tw_clean["GR"] = tw_clean["GR"].fillna(tw_mean)
    tw_clean = tw_clean.dropna(subset=["GR"])

    default = float(tw_clean["TVT"].median()) if len(tw_clean) else 0.0
    fallback = _carry_fallback(out, default)

    def finish(values: np.ndarray, log_likelihood: float = 0.0):
        restored = values[inverse]
        return (restored, float(log_likelihood)) if _return_log_likelihood else restored

    if known.sum() == 0 or (~known).sum() == 0 or len(tw_clean) < 10:
        return finish(fallback)

    ps_index = int(np.flatnonzero(known)[-1])
    eval_indices = np.flatnonzero(~known & (np.arange(len(sorted_hw)) > ps_index))
    if len(eval_indices) == 0:
        return finish(fallback)

    md = sorted_hw["MD"].to_numpy(dtype=float)
    z = sorted_hw["Z"].to_numpy(dtype=float)
    gr = sorted_hw["GR"].to_numpy(dtype=float)
    if not np.isfinite(md).all() or not np.isfinite(z).all():
        return finish(fallback)
    tw_tvt = tw_clean["TVT"].to_numpy(dtype=float)
    tw_gr = tw_clean["GR"].to_numpy(dtype=float)

    type_at_known = np.interp(out[known], tw_tvt, tw_gr)
    known_gr_zero_filled = np.nan_to_num(gr[known], nan=0.0)
    gr_sigma = float(np.clip(np.std(known_gr_zero_filled - type_at_known), 10.0, 60.0))

    known_indices = np.flatnonzero(known)
    tail = known_indices[-min(30, len(known_indices)) :]
    dmd = np.diff(md[tail])
    du = np.diff(out[tail]) + np.diff(z[tail])
    valid = np.isfinite(dmd) & np.isfinite(du) & (dmd > 0)
    initial_rate = float(np.median(du[valid] / dmd[valid])) if valid.sum() >= 3 else 0.0

    interpolated_gr = (
        pd.Series(gr)
        .interpolate(limit_direction="both")
        .fillna(float(np.mean(tw_gr)))
        .to_numpy(dtype=float)
    )
    rng = np.random.default_rng(int(seed))
    state = out[ps_index] + z[ps_index] + sigma_t0 * rng.standard_normal(n_particles)
    velocity = initial_rate + sigma_v0 * rng.standard_normal(n_particles)
    weights = np.full(n_particles, 1.0 / n_particles)
    previous_md = md[ps_index]
    log_likelihood = 0.0

    for i in eval_indices:
        dm_step = max(float(md[i] - previous_md), 1.0)
        velocity = rho * velocity + sigma_v * rng.standard_normal(n_particles)
        state = state + velocity * dm_step + sigma_t * rng.standard_normal(n_particles)
        tvt_particles = np.clip(state - z[i], tw_tvt[0] - 100.0, tw_tvt[-1] + 100.0)
        state = tvt_particles + z[i]

        expected_gr = np.interp(tvt_particles, tw_tvt, tw_gr)
        standardized = (interpolated_gr[i] - expected_gr) / gr_sigma
        likelihood = np.exp(-0.5 * np.minimum(standardized**2, 600.0))
        likelihood = np.maximum(likelihood, 1e-300)
        evidence = float(np.sum(weights * likelihood))
        log_likelihood += np.log(max(evidence, 1e-300))
        weights *= likelihood
        total = float(weights.sum())
        weights = (
            weights / total
            if total > 0 and np.isfinite(total)
            else np.full(n_particles, 1.0 / n_particles)
        )

        if 1.0 / np.sum(weights**2) < ess_fraction * n_particles:
            selected = _systematic_resample(weights, rng)
            state = state[selected] + roughen_t * rng.standard_normal(n_particles)
            velocity = velocity[selected] + roughen_v * rng.standard_normal(n_particles)
            weights.fill(1.0 / n_particles)

        out[i] = float(np.sum(weights * (state - z[i])))
        previous_md = md[i]

    out[~np.isfinite(out)] = fallback[~np.isfinite(out)]
    return finish(out, log_likelihood)


def _ncc_log_likelihood(
    i: int,
    tvt: np.ndarray,
    velocity: np.ndarray,
    md: np.ndarray,
    gr: np.ndarray,
    ref_tvt: np.ndarray,
    ref_gr: np.ndarray,
    *,
    half_window: int,
    samples: int,
    beta: float,
    slope_spread: float,
    slope_count: int,
) -> np.ndarray | None:
    """Evaluate a local GR-shape likelihood for all particles.

    The particle's local linear path maps nearby MD positions into TVT before
    sampling the reference.  Centered windows are valid here because prediction
    is an offline sequence-inference task, even though filtering proceeds in MD
    order.
    """
    if beta <= 0 or half_window <= 0 or samples < 3:
        return None
    lo = max(0, i - half_window)
    hi = min(len(md) - 1, i + half_window)
    if hi - lo + 1 < 3:
        return None
    indices = np.unique(np.rint(np.linspace(lo, hi, samples)).astype(int))
    observed = gr[indices]
    finite = np.isfinite(observed)
    if finite.sum() < 3:
        return None
    observed = observed[finite]
    md_offsets = md[indices][finite] - md[i]
    observed_centered = observed - observed.mean()
    observed_norm = np.sqrt(np.sum(observed_centered**2))
    if observed_norm < 1e-8:
        return None

    if slope_count <= 1 or slope_spread <= 0:
        slopes = velocity[:, None]
    else:
        offsets = np.linspace(-slope_spread, slope_spread, int(slope_count))
        slopes = velocity[:, None] + offsets[None, :]
    query = tvt[:, None, None] + slopes[:, :, None] * md_offsets[None, None, :]
    modeled = np.interp(query.ravel(), ref_tvt, ref_gr).reshape(query.shape)
    modeled_centered = modeled - modeled.mean(axis=2, keepdims=True)
    modeled_norm = np.sqrt(np.sum(modeled_centered**2, axis=2))
    numerator = np.sum(modeled_centered * observed_centered[None, None, :], axis=2)
    correlations = numerator / np.maximum(modeled_norm * observed_norm, 1e-8)
    correlation = np.max(correlations, axis=1)
    return beta * np.clip(correlation, -1.0, 1.0)


def predict_well_pf(
    hw: pd.DataFrame,
    tw: pd.DataFrame,
    neighbors: Mapping[str, object] | None = None,
    seed: int = 0,
    *,
    n_particles: int = 600,
    grid_res: float = 0.25,
    half_span: float = 90.0,
    sigma_t0: float = 4.5,
    sigma_v0: float = 0.010,
    sigma_t: float = 0.005,
    sigma_v: float = 0.002,
    rho: float = 0.998,
    v_max: float = 0.06,
    n_tail: int = 300,
    horizontal_dz_max: float = 0.05,
    sigma_obs: float | None = None,
    point_beta: float = 0.20,
    use_self: bool = True,
    self_weight: float = 0.70,
    calibration_shrink: float = 0.45,
    ess_fraction: float = 0.50,
    roughen_t: float = 0.10,
    roughen_v: float = 0.001,
    use_structural_state: bool = True,
    ncc_beta: float = 0.0,
    ncc_interval: int = 20,
    ncc_half_window: int = 250,
    ncc_samples: int = 11,
    ncc_slope_spread: float = 0.015,
    ncc_slope_count: int = 3,
    range_sigma: float = 8.0,
    reference_core: bool = True,
    _return_log_likelihood: bool = False,
) -> np.ndarray | tuple[np.ndarray, float]:
    """Predict TVT in input-row order with a reproducible particle filter.

    ``neighbors`` may provide ``dip`` (or ``v_mean``), ``tvt_min``,
    ``tvt_max`` and ``strength``.  The optional prior remains deliberately
    lightweight so a future KDTree neighbor builder can be developed without
    changing this public prediction interface.
    """
    missing_hw = [column for column in _HW_COLUMNS if column not in hw]
    missing_tw = [column for column in _TW_COLUMNS if column not in tw]
    if missing_hw:
        raise ValueError(f"horizontal well missing columns: {missing_hw}")
    if missing_tw:
        raise ValueError(f"typewell missing columns: {missing_tw}")
    if n_particles < 2:
        raise ValueError("n_particles must be at least 2")
    if not 0 < rho <= 1:
        raise ValueError("rho must be in (0, 1]")
    if not 0 < ess_fraction <= 1:
        raise ValueError("ess_fraction must be in (0, 1]")
    if reference_core:
        return _predict_reference_core(
            hw,
            tw,
            seed=seed,
            n_particles=n_particles,
            sigma_t0=sigma_t0,
            sigma_v0=sigma_v0,
            sigma_t=sigma_t,
            sigma_v=sigma_v,
            rho=rho,
            ess_fraction=ess_fraction,
            roughen_t=roughen_t,
            roughen_v=roughen_v,
            _return_log_likelihood=_return_log_likelihood,
        )

    order = np.argsort(hw["MD"].to_numpy(dtype=float), kind="stable")
    inverse = np.empty_like(order)
    inverse[order] = np.arange(len(order))
    sorted_hw = hw.iloc[order].reset_index(drop=True)

    tvt_input = sorted_hw["TVT_input"].to_numpy(dtype=float)
    known = np.isfinite(tvt_input)
    type_default = float(pd.to_numeric(tw["TVT"], errors="coerce").median())
    if not np.isfinite(type_default):
        type_default = 0.0
    fallback = _carry_fallback(tvt_input, type_default)
    def finish(values: np.ndarray, log_likelihood: float = 0.0):
        restored = values[inverse]
        return (restored, float(log_likelihood)) if _return_log_likelihood else restored

    if known.sum() == 0 or (~known).sum() == 0:
        return finish(fallback)

    ps_index = int(np.flatnonzero(known)[-1])
    eval_indices = np.flatnonzero(~known & (np.arange(len(sorted_hw)) > ps_index))
    if len(eval_indices) == 0:
        return finish(fallback)

    md = sorted_hw["MD"].to_numpy(dtype=float)
    z = sorted_hw["Z"].to_numpy(dtype=float)
    gr = sorted_hw["GR"].to_numpy(dtype=float)
    if not np.isfinite(md).all():
        return finish(fallback)

    try:
        ref_tvt, ref_gr, auto_sigma_obs = _prepare_reference(
            tw,
            tvt_input[known],
            gr[known],
            grid_res=grid_res,
            use_self=use_self,
            self_weight=self_weight,
            calibration_shrink=calibration_shrink,
        )
    except (ValueError, TypeError, FloatingPointError):
        return finish(fallback)

    tvt_ps = float(tvt_input[ps_index])
    reference_lo = max(float(ref_tvt[0]), tvt_ps - half_span)
    reference_hi = min(float(ref_tvt[-1]), tvt_ps + half_span)
    if reference_lo >= reference_hi:
        return finish(fallback)

    initial_dip = _tail_dip(
        md,
        z,
        tvt_input,
        known,
        n_tail=n_tail,
        horizontal_dz_max=horizontal_dz_max,
        v_max=v_max,
        structural=use_structural_state,
    )
    target_dip, neighbor_lo, neighbor_hi, neighbor_strength = _neighbor_values(neighbors)
    target_dip = float(np.clip(target_dip, -v_max, v_max))

    rng = np.random.default_rng(int(seed))
    state_ps = tvt_ps + z[ps_index] if use_structural_state else tvt_ps
    state = rng.normal(state_ps, sigma_t0, size=n_particles)
    velocity = np.clip(
        rng.normal(initial_dip, sigma_v0, size=n_particles), -v_max, v_max
    )
    weights = np.full(n_particles, 1.0 / n_particles)
    output = fallback.copy()
    observation_sigma = float(sigma_obs) if sigma_obs is not None else auto_sigma_obs
    observation_sigma = max(observation_sigma, 1e-6)
    previous_md = md[ps_index]
    log_likelihood = 0.0

    for step, i in enumerate(eval_indices):
        dmd = max(float(md[i] - previous_md), 1e-6)
        previous_md = md[i]
        decay = rho**dmd
        velocity = (
            target_dip
            + decay * (velocity - target_dip)
            + rng.normal(0.0, sigma_v * np.sqrt(dmd), size=n_particles)
        )
        velocity = np.clip(velocity, -v_max, v_max)
        state = state + velocity * dmd + rng.normal(
            0.0, sigma_t * np.sqrt(dmd), size=n_particles
        )
        tvt = state - z[i] if use_structural_state else state

        log_weight_delta = np.zeros(n_particles)
        if np.isfinite(gr[i]) and point_beta > 0:
            modeled_gr = np.interp(tvt, ref_tvt, ref_gr)
            standardized = (gr[i] - modeled_gr) / observation_sigma
            log_weight_delta -= 0.5 * point_beta * standardized**2

        if ncc_beta > 0 and step % max(int(ncc_interval), 1) == 0:
            local_tvt_velocity = velocity
            if use_structural_state:
                dz_dmd = (z[i] - z[max(i - 1, 0)]) / dmd
                local_tvt_velocity = velocity - dz_dmd
            ncc_delta = _ncc_log_likelihood(
                i,
                tvt,
                local_tvt_velocity,
                md,
                gr,
                ref_tvt,
                ref_gr,
                half_window=ncc_half_window,
                samples=ncc_samples,
                beta=ncc_beta,
                slope_spread=ncc_slope_spread,
                slope_count=ncc_slope_count,
            )
            if ncc_delta is not None:
                log_weight_delta += ncc_delta

        below = np.maximum(reference_lo - tvt, 0.0)
        above = np.maximum(tvt - reference_hi, 0.0)
        log_weight_delta -= 0.5 * ((below + above) / max(range_sigma, 1e-6)) ** 2
        if neighbor_strength > 0 and neighbor_lo is not None:
            log_weight_delta -= 0.5 * neighbor_strength * (
                np.maximum(neighbor_lo - tvt, 0.0) / max(range_sigma, 1e-6)
            ) ** 2
        if neighbor_strength > 0 and neighbor_hi is not None:
            log_weight_delta -= 0.5 * neighbor_strength * (
                np.maximum(tvt - neighbor_hi, 0.0) / max(range_sigma, 1e-6)
            ) ** 2

        max_delta = float(np.max(log_weight_delta))
        likelihood = np.exp(log_weight_delta - max_delta)
        evidence = float(np.sum(weights * likelihood))
        log_likelihood += max_delta + np.log(max(evidence, 1e-300))
        weights *= likelihood
        total = weights.sum()
        if not np.isfinite(total) or total <= 0:
            weights.fill(1.0 / n_particles)
        else:
            weights /= total

        output[i] = float(np.sum(weights * tvt))
        ess = 1.0 / np.sum(weights**2)
        if ess < ess_fraction * n_particles:
            selected = _systematic_resample(weights, rng)
            state = state[selected] + rng.normal(0.0, roughen_t, size=n_particles)
            velocity = velocity[selected]
            velocity += rng.normal(0.0, roughen_v, size=n_particles)
            velocity = np.clip(velocity, -v_max, v_max)
            weights.fill(1.0 / n_particles)

    output[~np.isfinite(output)] = fallback[~np.isfinite(output)]
    return finish(output, log_likelihood)


def predict_well_pf_ensemble(
    hw: pd.DataFrame,
    tw: pd.DataFrame,
    neighbors: Mapping[str, object] | None = None,
    *,
    n_seeds: int = 16,
    likelihood_scale: float = 5.0,
    hold_weight: float = 0.0,
    **params,
) -> np.ndarray:
    """Combine fixed-seed PF paths using whole-trajectory evidence.

    ``hold_weight`` shrinks the uncertain correction toward carry-forward and
    protects against catastrophic wrong-mode selection.
    """
    if n_seeds < 1:
        raise ValueError("n_seeds must be at least 1")
    predictions = []
    log_likelihoods = []
    for seed in range(n_seeds):
        prediction, log_likelihood = predict_well_pf(
            hw,
            tw,
            neighbors=neighbors,
            seed=seed,
            _return_log_likelihood=True,
            **params,
        )
        predictions.append(prediction)
        log_likelihoods.append(log_likelihood)
    log_likelihoods = np.asarray(log_likelihoods, dtype=float)
    scaled = (log_likelihoods - np.max(log_likelihoods)) / max(likelihood_scale, 1e-6)
    seed_weights = np.exp(scaled)
    seed_weights /= seed_weights.sum()
    ensemble = np.average(np.stack(predictions), axis=0, weights=seed_weights)
    carry = _carry_fallback(hw["TVT_input"].to_numpy(dtype=float))
    unknown = ~np.isfinite(hw["TVT_input"].to_numpy(dtype=float))
    hold_weight = float(np.clip(hold_weight, 0.0, 1.0))
    ensemble[unknown] = (
        (1.0 - hold_weight) * ensemble[unknown] + hold_weight * carry[unknown]
    )
    return ensemble


__all__ = ["predict_well_pf", "predict_well_pf_ensemble"]
