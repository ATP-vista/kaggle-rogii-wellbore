"""Bounded, non-causal global alignment in structural ``U = TVT + Z`` space.

The model anchors absolute position at the last known ``TVT_input`` row (PS).
Gamma ray observations only score relative structural movement inside a
strict ``+/- half_span`` TVT-correction band around the PS carry baseline.
A forward-backward dynamic program over ``(U, dU/dMD)`` uses the whole hidden
interval, so later observations can revise earlier estimates.

The default observation is the validated pointwise typewell GR likelihood,
made robust by clipping each standardized squared residual.  Experimental
low-frequency, gradient, or shape terms are deliberately absent by default;
they can be supplied one at a time through ``observation_hooks``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd


HW_COLUMNS = ("MD", "X", "Y", "Z", "GR", "TVT_input")
TW_COLUMNS = ("TVT", "GR")


@dataclass(frozen=True)
class ObservationContext:
    """Read-only inputs exposed to an optional experimental observation hook."""

    knot_index: int
    row_indices: np.ndarray
    u_grid: np.ndarray
    velocity_grid: np.ndarray
    md: np.ndarray
    z: np.ndarray
    gr: np.ndarray
    reference_tvt: np.ndarray
    reference_gr: np.ndarray
    observation_sigma: float


ObservationHook = Callable[[ObservationContext], np.ndarray]


@dataclass(frozen=True)
class GlobalUAlignResult:
    """Predictions and ambiguity diagnostics in original input-row order."""

    posterior_mean: np.ndarray
    map_path: np.ndarray
    second_path: np.ndarray
    best_path_cost: float
    second_path_cost: float
    mode_distance: float
    mode_weight: float
    ps_index: int
    search_half_span: float
    fallback_used: bool
    fallback_reason: str | None

    @property
    def prediction(self) -> np.ndarray:
        """Competition prediction: posterior mean under squared-error loss."""
        return self.posterior_mean


def _logsumexp(values: np.ndarray, axis: int | None = None) -> np.ndarray:
    maximum = np.max(values, axis=axis, keepdims=True)
    finite = np.isfinite(maximum)
    safe_maximum = np.where(finite, maximum, 0.0)
    total = np.sum(np.exp(values - safe_maximum), axis=axis, keepdims=True)
    result = safe_maximum + np.log(np.maximum(total, 1e-300))
    result = np.where(finite, result, -np.inf)
    if axis is None:
        return np.asarray(result).reshape(())
    return np.squeeze(result, axis=axis)


def _carry(tvt_input: np.ndarray, default: float) -> np.ndarray:
    output = np.asarray(tvt_input, dtype=float).copy()
    known = np.isfinite(output)
    fill = float(output[known][-1]) if known.any() else float(default)
    output[~known] = fill
    return output


def _robust_scale(values: np.ndarray, minimum: float = 10.0) -> float:
    finite = np.asarray(values, dtype=float)
    finite = finite[np.isfinite(finite)]
    if len(finite) < 5:
        return float(minimum)
    median = float(np.median(finite))
    scale = 1.4826 * float(np.median(np.abs(finite - median)))
    if not np.isfinite(scale):
        return float(minimum)
    return float(np.clip(scale, minimum, 60.0))


def _prepare_reference(
    tw: pd.DataFrame,
    known_tvt: np.ndarray,
    known_gr: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, float]:
    clean = tw.loc[:, TW_COLUMNS].copy()
    clean["TVT"] = pd.to_numeric(clean["TVT"], errors="coerce")
    clean["GR"] = pd.to_numeric(clean["GR"], errors="coerce")
    clean = clean.replace([np.inf, -np.inf], np.nan).dropna()
    clean = clean.groupby("TVT", as_index=False, sort=True)["GR"].mean()
    if len(clean) < 10:
        raise ValueError("typewell has fewer than 10 finite TVT/GR rows")
    ref_tvt = clean["TVT"].to_numpy(dtype=float)
    ref_gr = clean["GR"].to_numpy(dtype=float)
    if ref_tvt[-1] <= ref_tvt[0]:
        raise ValueError("typewell TVT support is degenerate")
    residual = known_gr - np.interp(known_tvt, ref_tvt, ref_gr)
    # Match the clean PF reference core's point likelihood scale, while using
    # a MAD fallback when a few extreme known-prefix residuals dominate.
    standard_scale = float(np.nanstd(np.nan_to_num(residual, nan=0.0)))
    mad_scale = _robust_scale(residual)
    observation_sigma = float(np.clip(min(standard_scale, 2.5 * mad_scale), 10.0, 60.0))
    return ref_tvt, ref_gr, observation_sigma


def _initial_velocity(
    md: np.ndarray,
    z: np.ndarray,
    tvt_input: np.ndarray,
    known: np.ndarray,
    *,
    n_tail: int = 50,
) -> float:
    indices = np.flatnonzero(known)
    if len(indices) < 4:
        return 0.0
    tail = indices[-min(len(indices), int(n_tail) + 1) :]
    dmd = np.diff(md[tail])
    du = np.diff(tvt_input[tail] + z[tail])
    valid = np.isfinite(dmd) & np.isfinite(du) & (dmd > 0)
    if valid.sum() < 3:
        return 0.0
    return float(np.median(du[valid] / dmd[valid]))


def _make_knots(md: np.ndarray, ps_index: int, eval_indices: np.ndarray, spacing: float) -> np.ndarray:
    knots = [int(ps_index)]
    last_md = float(md[ps_index])
    for index in eval_indices:
        if float(md[index]) - last_md >= spacing:
            knots.append(int(index))
            last_md = float(md[index])
    if knots[-1] != int(eval_indices[-1]):
        knots.append(int(eval_indices[-1]))
    return np.asarray(knots, dtype=np.int32)


def _knot_cells(md: np.ndarray, knots: np.ndarray, eval_indices: np.ndarray) -> list[np.ndarray]:
    if len(knots) == 1:
        return [np.asarray([], dtype=np.int32)]
    knot_md = md[knots]
    boundaries = 0.5 * (knot_md[:-1] + knot_md[1:])
    assignments = np.searchsorted(boundaries, md[eval_indices], side="right")
    cells: list[np.ndarray] = [np.asarray([], dtype=np.int32)]
    for knot_index in range(1, len(knots)):
        cells.append(eval_indices[assignments == knot_index])
    # Rows closest to PS are assigned to knot 0 by midpoint partitioning.
    # Move them to the first hidden knot so every hidden observation is used.
    first = eval_indices[assignments == 0]
    if len(first):
        cells[1] = np.concatenate([first, cells[1]])
    return cells


def _observation_costs(
    cells: list[np.ndarray],
    u_grids: np.ndarray,
    velocity_grid: np.ndarray,
    md: np.ndarray,
    z: np.ndarray,
    gr: np.ndarray,
    ref_tvt: np.ndarray,
    ref_gr: np.ndarray,
    observation_sigma: float,
    *,
    point_beta: float,
    robust_clip: float,
    observation_hooks: Sequence[ObservationHook],
) -> np.ndarray:
    n_u = u_grids.shape[1]
    costs = np.zeros((len(cells), n_u, len(velocity_grid)), dtype=np.float64)
    for knot_index in range(1, len(cells)):
        u_grid = u_grids[knot_index]
        rows = cells[knot_index]
        finite_rows = rows[np.isfinite(gr[rows])]
        if len(finite_rows):
            query_tvt = u_grid[:, None] - z[finite_rows][None, :]
            modeled = np.interp(query_tvt.ravel(), ref_tvt, ref_gr).reshape(query_tvt.shape)
            standardized = (gr[finite_rows][None, :] - modeled) / observation_sigma
            point = 0.5 * float(point_beta) * np.minimum(
                standardized**2, float(robust_clip) ** 2
            )
            # The reference PF accumulates one point likelihood per row.  Use
            # the same sum here; averaging would make the result depend on the
            # arbitrary knot count and would underweight dense 1-ft logs.
            base = np.sum(point, axis=1)
            costs[knot_index] = base[:, None]
        if observation_hooks:
            context = ObservationContext(
                knot_index=knot_index,
                row_indices=rows.copy(),
                u_grid=u_grid.copy(),
                velocity_grid=velocity_grid.copy(),
                md=md,
                z=z,
                gr=gr,
                reference_tvt=ref_tvt,
                reference_gr=ref_gr,
                observation_sigma=observation_sigma,
            )
            for hook in observation_hooks:
                extra = np.asarray(hook(context), dtype=float)
                if extra.shape == (len(u_grid),):
                    extra = extra[:, None]
                if extra.shape not in {
                    (len(u_grid), 1),
                    (len(u_grid), len(velocity_grid)),
                }:
                    raise ValueError(
                        "observation hook must return shape (n_u,) or (n_u, n_velocity)"
                    )
                if not np.isfinite(extra).all() or (extra < 0).any():
                    raise ValueError("observation hook costs must be finite and non-negative")
                costs[knot_index] += extra
    return costs


def _transition_offsets(
    knot_md: np.ndarray,
    knot_centers: np.ndarray,
    velocity_grid: np.ndarray,
    grid_res: float,
) -> np.ndarray:
    offsets = np.zeros((len(knot_md), len(velocity_grid)), dtype=np.int16)
    for knot_index in range(1, len(knot_md)):
        delta_md = float(knot_md[knot_index] - knot_md[knot_index - 1])
        center_shift = float(knot_centers[knot_index - 1] - knot_centers[knot_index])
        offsets[knot_index] = np.rint(
            (center_shift + velocity_grid * delta_md) / grid_res
        ).astype(np.int16)
    return offsets


def _forward_backward(
    observation_cost: np.ndarray,
    offsets: np.ndarray,
    acceleration_cost: np.ndarray,
    initial_velocity_cost: np.ndarray,
    anchor_index: int,
) -> np.ndarray:
    n_knots, n_u, n_velocity = observation_cost.shape
    alpha = np.full((n_knots, n_u, n_velocity), -np.inf, dtype=np.float64)
    alpha[0, anchor_index] = -initial_velocity_cost
    alpha[0] -= float(_logsumexp(alpha[0]))

    for knot_index in range(1, n_knots):
        previous = alpha[knot_index - 1]
        current = np.full((n_u, n_velocity), -np.inf, dtype=np.float64)
        for velocity_index in range(n_velocity):
            shift = int(offsets[knot_index, velocity_index])
            if abs(shift) >= n_u:
                continue
            if shift >= 0:
                source = slice(0, n_u - shift)
                destination = slice(shift, n_u)
            else:
                source = slice(-shift, n_u)
                destination = slice(0, n_u + shift)
            candidates = previous[source] - acceleration_cost[:, velocity_index][None, :]
            current[destination, velocity_index] = _logsumexp(candidates, axis=1)
        current -= observation_cost[knot_index]
        current -= float(_logsumexp(current))
        alpha[knot_index] = current

    beta = np.zeros((n_u, n_velocity), dtype=np.float64)
    posterior_u = np.empty((n_knots, n_u), dtype=np.float64)
    joint = alpha[-1] + beta
    joint -= float(_logsumexp(joint))
    posterior_u[-1] = np.exp(_logsumexp(joint, axis=1))

    for knot_index in range(n_knots - 2, -1, -1):
        current = np.full((n_u, n_velocity), -np.inf, dtype=np.float64)
        terms = np.full((n_u, n_velocity, n_velocity), -np.inf, dtype=np.float64)
        for next_velocity in range(n_velocity):
            shift = int(offsets[knot_index + 1, next_velocity])
            if abs(shift) >= n_u:
                continue
            if shift >= 0:
                source = slice(0, n_u - shift)
                destination = slice(shift, n_u)
            else:
                source = slice(-shift, n_u)
                destination = slice(0, n_u + shift)
            future = (
                -observation_cost[knot_index + 1, destination, next_velocity]
                + beta[destination, next_velocity]
            )
            terms[source, :, next_velocity] = (
                future[:, None] - acceleration_cost[:, next_velocity][None, :]
            )
        current = _logsumexp(terms, axis=2)
        current -= float(_logsumexp(current))
        beta = current
        joint = alpha[knot_index] + beta
        joint -= float(_logsumexp(joint))
        posterior_u[knot_index] = np.exp(_logsumexp(joint, axis=1))

    posterior_u /= np.maximum(posterior_u.sum(axis=1, keepdims=True), 1e-300)
    return posterior_u


def _two_best_paths(
    observation_cost: np.ndarray,
    offsets: np.ndarray,
    acceleration_cost: np.ndarray,
    initial_velocity_cost: np.ndarray,
    anchor_index: int,
) -> tuple[np.ndarray, np.ndarray, float, float]:
    n_knots, n_u, n_velocity = observation_cost.shape
    costs = np.full((n_u, n_velocity, 2), np.inf, dtype=np.float64)
    costs[anchor_index, :, 0] = initial_velocity_cost
    previous_velocity = np.full(
        (n_knots, n_u, n_velocity, 2), -1, dtype=np.int16
    )
    previous_rank = np.full((n_knots, n_u, n_velocity, 2), -1, dtype=np.int8)

    for knot_index in range(1, n_knots):
        updated = np.full_like(costs, np.inf)
        for velocity_index in range(n_velocity):
            shift = int(offsets[knot_index, velocity_index])
            if abs(shift) >= n_u:
                continue
            if shift >= 0:
                source_indices = np.arange(0, n_u - shift)
            else:
                source_indices = np.arange(-shift, n_u)
            destination_indices = source_indices + shift
            candidates = (
                costs[source_indices]
                + acceleration_cost[:, velocity_index][None, :, None]
            ).reshape(len(source_indices), -1)
            order = np.argsort(candidates, axis=1, kind="stable")[:, :2]
            rows = np.arange(len(source_indices))[:, None]
            best = candidates[rows, order]
            updated[destination_indices, velocity_index] = (
                best + observation_cost[knot_index, destination_indices, velocity_index, None]
            )
            previous_velocity[
                knot_index, destination_indices, velocity_index
            ] = order // 2
            previous_rank[knot_index, destination_indices, velocity_index] = order % 2
        costs = updated

    flat = costs.reshape(-1)
    finite = np.flatnonzero(np.isfinite(flat))
    if len(finite) < 2:
        raise RuntimeError("global DP produced fewer than two finite paths")
    chosen = finite[np.argsort(flat[finite], kind="stable")]

    def backtrack(flat_index: int) -> tuple[np.ndarray, float]:
        u_index, velocity_index, rank = np.unravel_index(
            int(flat_index), costs.shape
        )
        path = np.empty(n_knots, dtype=np.int32)
        path_cost = float(costs[u_index, velocity_index, rank])
        for knot_index in range(n_knots - 1, -1, -1):
            path[knot_index] = u_index
            if knot_index == 0:
                break
            old_velocity = int(
                previous_velocity[knot_index, u_index, velocity_index, rank]
            )
            old_rank = int(previous_rank[knot_index, u_index, velocity_index, rank])
            u_index -= int(offsets[knot_index, velocity_index])
            velocity_index, rank = old_velocity, old_rank
        return path, path_cost

    best_path, best_cost = backtrack(int(chosen[0]))
    second_path = best_path.copy()
    second_cost = np.inf
    # Distinct velocity histories can quantize to the same U path.  Track C
    # needs a genuinely different structural mode, so scan ranked endpoints
    # until at least one hidden knot differs by one U-grid cell.
    for flat_index in chosen[1:]:
        candidate, candidate_cost = backtrack(int(flat_index))
        if np.any(candidate[1:] != best_path[1:]):
            second_path, second_cost = candidate, candidate_cost
            break
    if not np.isfinite(second_cost):
        second_cost = best_cost
    return best_path, second_path, best_cost, second_cost


def predict_well_global_u(
    hw: pd.DataFrame,
    tw: pd.DataFrame,
    *,
    half_span: float = 60.0,
    grid_res: float = 0.5,
    knot_spacing: float = 20.0,
    velocity_max: float = 0.12,
    velocity_step: float = 0.015,
    acceleration_sigma: float = 0.010,
    initial_velocity_sigma: float = 0.030,
    point_beta: float = 0.10,
    robust_clip: float = 5.0,
    posterior_temperature: float = 0.20,
    observation_hooks: Sequence[ObservationHook] | None = None,
) -> GlobalUAlignResult:
    """Run bounded whole-trajectory alignment and return ambiguity diagnostics.

    ``half_span`` may be made smaller but never larger than 60 ft.  No global
    jump guard or datum-search term is present.  The only transition prior is
    second-order smoothness in ``dU/dMD``.
    """
    missing_hw = [column for column in HW_COLUMNS if column not in hw]
    missing_tw = [column for column in TW_COLUMNS if column not in tw]
    if missing_hw:
        raise ValueError(f"horizontal well missing columns: {missing_hw}")
    if missing_tw:
        raise ValueError(f"typewell missing columns: {missing_tw}")
    if not 0 < half_span <= 60.0:
        raise ValueError("half_span must be in (0, 60]")
    if grid_res <= 0 or knot_spacing <= 0:
        raise ValueError("grid_res and knot_spacing must be positive")
    if velocity_max <= 0 or velocity_step <= 0:
        raise ValueError("velocity_max and velocity_step must be positive")
    if acceleration_sigma <= 0 or initial_velocity_sigma <= 0:
        raise ValueError("velocity prior scales must be positive")
    if point_beta < 0 or robust_clip <= 0 or posterior_temperature <= 0:
        raise ValueError("likelihood parameters must be non-negative/positive")

    order = np.argsort(hw["MD"].to_numpy(dtype=float), kind="stable")
    inverse = np.empty_like(order)
    inverse[order] = np.arange(len(order))
    sorted_hw = hw.iloc[order].reset_index(drop=True)
    md = sorted_hw["MD"].to_numpy(dtype=float)
    z = sorted_hw["Z"].to_numpy(dtype=float)
    gr = sorted_hw["GR"].to_numpy(dtype=float)
    tvt_input = sorted_hw["TVT_input"].to_numpy(dtype=float)
    known = np.isfinite(tvt_input)
    type_default = float(pd.to_numeric(tw["TVT"], errors="coerce").median())
    if not np.isfinite(type_default):
        type_default = 0.0
    fallback = _carry(tvt_input, type_default)

    def fallback_result(reason: str, ps_index: int = -1) -> GlobalUAlignResult:
        restored = fallback[inverse]
        return GlobalUAlignResult(
            posterior_mean=restored.copy(),
            map_path=restored.copy(),
            second_path=restored.copy(),
            best_path_cost=0.0,
            second_path_cost=np.inf,
            mode_distance=0.0,
            mode_weight=1.0,
            ps_index=int(order[ps_index]) if ps_index >= 0 else -1,
            search_half_span=float(half_span),
            fallback_used=True,
            fallback_reason=reason,
        )

    if not np.isfinite(md).all() or not np.isfinite(z).all():
        return fallback_result("non-finite MD or Z")
    if known.sum() == 0 or (~known).sum() == 0:
        return fallback_result("missing known or hidden interval")
    ps_index = int(np.flatnonzero(known)[-1])
    eval_indices = np.flatnonzero(~known & (np.arange(len(sorted_hw)) > ps_index))
    if len(eval_indices) < 2:
        return fallback_result("fewer than two post-PS hidden rows", ps_index)

    try:
        ref_tvt, ref_gr, observation_sigma = _prepare_reference(
            tw, tvt_input[known], gr[known]
        )
    except (ValueError, TypeError, FloatingPointError) as error:
        return fallback_result(str(error), ps_index)

    u_ps = float(tvt_input[ps_index] + z[ps_index])
    steps = int(np.floor(half_span / grid_res + 1e-9))
    delta_u = np.arange(-steps, steps + 1, dtype=float) * grid_res
    anchor_index = int(np.argmin(np.abs(delta_u)))
    velocity_grid = np.arange(
        -velocity_max,
        velocity_max + 0.5 * velocity_step,
        velocity_step,
        dtype=float,
    )
    velocity_grid = np.unique(np.append(velocity_grid, 0.0))
    velocity_grid.sort()

    knots = _make_knots(md, ps_index, eval_indices, knot_spacing)
    cells = _knot_cells(md, knots, eval_indices)
    # The bounded search band is the correction around carry TVT at each
    # knot, expressed in structural coordinates.  Its center therefore moves
    # as ``TVT_ps + Z``.  This allows a legitimate U trajectory to accumulate
    # hundreds of feet over a long lateral without ever reopening the datum
    # search: the TVT correction remains strictly within +/-60 ft.
    knot_centers = float(tvt_input[ps_index]) + z[knots]
    u_grids = knot_centers[:, None] + delta_u[None, :]
    u_grids[0, anchor_index] = u_ps
    hooks = tuple(observation_hooks or ())
    observation_cost = _observation_costs(
        cells,
        u_grids,
        velocity_grid,
        md,
        z,
        gr,
        ref_tvt,
        ref_gr,
        observation_sigma,
        point_beta=point_beta,
        robust_clip=robust_clip,
        observation_hooks=hooks,
    )
    observation_cost /= float(posterior_temperature)
    offsets = _transition_offsets(
        md[knots], knot_centers, velocity_grid, grid_res
    )
    acceleration_cost = 0.5 * (
        (velocity_grid[:, None] - velocity_grid[None, :]) / acceleration_sigma
    ) ** 2 / float(posterior_temperature)
    initial_velocity = float(
        np.clip(
            _initial_velocity(md, z, tvt_input, known),
            -velocity_max,
            velocity_max,
        )
    )
    initial_velocity_cost = 0.5 * (
        (velocity_grid - initial_velocity) / initial_velocity_sigma
    ) ** 2 / float(posterior_temperature)

    posterior_u = _forward_backward(
        observation_cost,
        offsets,
        acceleration_cost,
        initial_velocity_cost,
        anchor_index,
    )
    best_indices, second_indices, best_cost, second_cost = _two_best_paths(
        observation_cost,
        offsets,
        acceleration_cost,
        initial_velocity_cost,
        anchor_index,
    )
    posterior_delta_knots = posterior_u @ delta_u
    best_delta_knots = delta_u[best_indices]
    second_delta_knots = delta_u[second_indices]

    output_mean = fallback.copy()
    output_best = fallback.copy()
    output_second = fallback.copy()
    eval_md = md[eval_indices]
    tvt_ps = float(tvt_input[ps_index])
    output_mean[eval_indices] = tvt_ps + np.interp(
        eval_md, md[knots], posterior_delta_knots
    )
    output_best[eval_indices] = tvt_ps + np.interp(
        eval_md, md[knots], best_delta_knots
    )
    output_second[eval_indices] = tvt_ps + np.interp(
        eval_md, md[knots], second_delta_knots
    )

    separation = np.abs(best_delta_knots[1:] - second_delta_knots[1:])
    mode_distance = float(np.sqrt(np.mean(separation**2))) if len(separation) else 0.0
    cost_delta = float(np.clip(second_cost - best_cost, 0.0, 700.0))
    mode_weight = float(1.0 / (1.0 + np.exp(-cost_delta)))
    return GlobalUAlignResult(
        posterior_mean=output_mean[inverse],
        map_path=output_best[inverse],
        second_path=output_second[inverse],
        best_path_cost=float(best_cost),
        second_path_cost=float(second_cost),
        mode_distance=mode_distance,
        mode_weight=mode_weight,
        ps_index=int(order[ps_index]),
        search_half_span=float(half_span),
        fallback_used=False,
        fallback_reason=None,
    )


__all__ = [
    "GlobalUAlignResult",
    "ObservationContext",
    "ObservationHook",
    "predict_well_global_u",
]
