"""Bias-invariant offset-well features for the residual GBM.

The raw offset-well value ``U = TVT + Z`` is never returned as a feature.
Instead, each candidate neighbor well is queried at both the target point and
the target well's PS anchor.  The per-neighbor difference is formed first:

    dU_j(i) = U_j(X_i, Y_i) - U_j(X_ps, Y_ps)

Any well-specific additive TVT/U datum therefore cancels exactly before
different neighbor wells are combined.  Training targets are always excluded
from their own candidate-neighbor set.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree


BASE_NEIGHBOR_FEATURE_COLUMNS = (
    "nb_tvt",
    "nb_delta",
    "nb_pf_diff",
    "nb_dip",
    "nb_dU_min",
    "nb_dU_max",
)

DENSITY_FEATURE_COLUMNS = (
    "nb_center_dist_min",
    "nb_center_dist_mean",
    "nb_center_dist_std",
    "nb_center_count_r3000",
)

MULTISCALE_FEATURE_COLUMNS = (
    "nb_delta_k4_s10",
    "nb_delta_k4_s25",
    "nb_delta_k4_s50",
    "nb_delta_k8_s10",
    "nb_delta_k8_s50",
    "nb_delta_k16_s10",
    "nb_delta_k16_s25",
    "nb_delta_k16_s50",
)

DIRECTION_FEATURE_COLUMNS = (
    "nb_delta_along",
    "nb_delta_cross",
    "nb_delta_direction_gap",
    "nb_along_count",
    "nb_cross_count",
)

GR_CONSISTENCY_FEATURE_COLUMNS = (
    "nb_gr_diff_mean",
    "nb_gr_absdiff_mean",
    "nb_gr_absdiff_std",
)

DIVERGENCE_FEATURE_COLUMNS = ("nb_dU_std",)

NEIGHBOR_FEATURE_GROUPS = {
    "base": BASE_NEIGHBOR_FEATURE_COLUMNS,
    "density": DENSITY_FEATURE_COLUMNS,
    "multiscale": MULTISCALE_FEATURE_COLUMNS,
    "direction": DIRECTION_FEATURE_COLUMNS,
    "gr_consistency": GR_CONSISTENCY_FEATURE_COLUMNS,
    "divergence": DIVERGENCE_FEATURE_COLUMNS,
}

NEIGHBOR_FEATURE_COLUMNS = tuple(
    column
    for columns in NEIGHBOR_FEATURE_GROUPS.values()
    for column in columns
)


def _well_id(path: str | Path) -> str:
    return Path(path).name.replace("__horizontal_well.csv", "")


def _finite(values: pd.Series) -> np.ndarray:
    series = pd.to_numeric(values, errors="coerce").replace([np.inf, -np.inf], np.nan)
    if not series.notna().any():
        raise ValueError("neighbor library column has no finite values")
    return series.interpolate(limit_direction="both").fillna(series.median()).to_numpy(float)


@dataclass
class OffsetWell:
    """One downsampled, truth-bearing training well."""

    well: str
    xy: np.ndarray
    u: np.ndarray
    gr: np.ndarray
    center_xy: np.ndarray
    tree: cKDTree


@dataclass
class NeighborIndex:
    """Per-well surfaces plus a global point index for candidate discovery."""

    wells: tuple[OffsetWell, ...]
    well_to_code: dict[str, int]
    global_xy: np.ndarray
    global_codes: np.ndarray
    global_tree: cKDTree
    center_xy: np.ndarray
    center_tree: cKDTree
    stride: int


def build_neighbor_index(
    paths: Sequence[str | Path],
    *,
    stride: int = 5,
) -> NeighborIndex:
    """Build a downsampled index from truth-bearing competition training wells."""
    if stride < 1:
        raise ValueError("stride must be at least 1")

    wells: list[OffsetWell] = []
    global_xy: list[np.ndarray] = []
    global_codes: list[np.ndarray] = []
    seen: set[str] = set()
    for path in paths:
        well = _well_id(path)
        if well in seen:
            raise ValueError(f"duplicate neighbor-library well: {well}")
        seen.add(well)
        frame = pd.read_csv(path, usecols=["MD", "X", "Y", "Z", "GR", "TVT"])
        frame = frame.sort_values("MD", kind="stable").reset_index(drop=True)
        x = _finite(frame["X"])
        y = _finite(frame["Y"])
        z = _finite(frame["Z"])
        gr = _finite(frame["GR"])
        tvt = _finite(frame["TVT"])
        keep = np.arange(0, len(frame), stride, dtype=int)
        if len(frame) and (len(keep) == 0 or keep[-1] != len(frame) - 1):
            keep = np.r_[keep, len(frame) - 1]
        xy = np.column_stack((x[keep], y[keep])).astype(np.float64, copy=False)
        u = (tvt[keep] + z[keep]).astype(np.float64, copy=False)
        gr = gr[keep].astype(np.float64, copy=False)
        finite = np.isfinite(xy).all(axis=1) & np.isfinite(u) & np.isfinite(gr)
        xy = xy[finite]
        u = u[finite]
        gr = gr[finite]
        if len(xy) < 2:
            continue
        code = len(wells)
        wells.append(
            OffsetWell(
                well=well,
                xy=xy,
                u=u,
                gr=gr,
                center_xy=np.median(xy, axis=0),
                tree=cKDTree(xy),
            )
        )
        global_xy.append(xy)
        global_codes.append(np.full(len(xy), code, dtype=np.int32))

    if not wells:
        raise ValueError("neighbor library contains no usable wells")
    points = np.concatenate(global_xy)
    codes = np.concatenate(global_codes)
    centers = np.stack([well.center_xy for well in wells])
    return NeighborIndex(
        wells=tuple(wells),
        well_to_code={well.well: code for code, well in enumerate(wells)},
        global_xy=points,
        global_codes=codes,
        global_tree=cKDTree(points),
        center_xy=centers,
        center_tree=cKDTree(centers),
        stride=int(stride),
    )


def _candidate_codes(
    index: NeighborIndex,
    anchor_xy: np.ndarray,
    *,
    exclude_well: str,
    n_neighbors: int,
) -> list[int]:
    """Find the nearest unique well trajectories to an anchor point."""
    if n_neighbors < 1:
        raise ValueError("n_neighbors must be at least 1")
    excluded = index.well_to_code.get(str(exclude_well), -1)
    total = len(index.global_xy)
    query_k = min(total, max(64, n_neighbors * 16))
    chosen: list[int] = []
    while True:
        distance, point_index = index.global_tree.query(anchor_xy, k=query_k)
        distance = np.atleast_1d(distance)
        point_index = np.atleast_1d(point_index)
        order = np.argsort(distance, kind="stable")
        seen: set[int] = set()
        chosen = []
        for position in order:
            code = int(index.global_codes[int(point_index[position])])
            if code == excluded or code in seen:
                continue
            seen.add(code)
            chosen.append(code)
            if len(chosen) >= n_neighbors:
                return chosen
        if query_k >= total:
            break
        query_k = min(total, query_k * 2)
    if not chosen:
        raise ValueError(f"no offset wells available after excluding {exclude_well}")
    return chosen


def _surface_samples(
    well: OffsetWell,
    query_xy: np.ndarray,
    *,
    local_points: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Query local trajectory points once for reuse across feature scales."""
    k = min(max(int(local_points), 1), len(well.xy))
    distance, point_index = well.tree.query(query_xy, k=k)
    distance = np.asarray(distance, dtype=float)
    point_index = np.asarray(point_index, dtype=int)
    if distance.ndim == 1:
        distance = distance[:, None]
        point_index = point_index[:, None]
    return distance, point_index


def _interpolate_surface(
    values: np.ndarray,
    distance: np.ndarray,
    point_index: np.ndarray,
    *,
    smoothing_ft: float,
) -> np.ndarray:
    """IDW-interpolate sampled values with a specified smoothing scale."""
    surface = np.asarray(values, dtype=float)
    values_at_points = surface[point_index]
    weights = 1.0 / (distance**2 + max(float(smoothing_ft), 1e-6) ** 2)
    return np.sum(weights * values_at_points, axis=1) / np.sum(weights, axis=1)


def _surface_values(
    well: OffsetWell,
    query_xy: np.ndarray,
    *,
    local_points: int,
    smoothing_ft: float,
    values: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """IDW-interpolate one surface and return nearest-point distance."""
    distance, point_index = _surface_samples(
        well,
        query_xy,
        local_points=local_points,
    )
    surface = well.u if values is None else np.asarray(values, dtype=float)
    prediction = _interpolate_surface(
        surface,
        distance,
        point_index,
        smoothing_ft=smoothing_ft,
    )
    return prediction, distance[:, 0]


def _nearest_center_distances(
    index: NeighborIndex,
    anchor_xy: np.ndarray,
    *,
    exclude_well: str,
    n_neighbors: int,
) -> np.ndarray:
    """Return sorted distances to unique neighboring well centers."""
    excluded = index.well_to_code.get(str(exclude_well), -1)
    total = len(index.wells)
    query_k = min(total, n_neighbors + (1 if excluded >= 0 else 0))
    distance, code = index.center_tree.query(anchor_xy, k=query_k)
    pairs = sorted(
        (
            (float(current_distance), int(current_code))
            for current_distance, current_code in zip(
                np.atleast_1d(distance),
                np.atleast_1d(code),
            )
            if int(current_code) != excluded
        ),
        key=lambda pair: pair[0],
    )
    if not pairs:
        raise ValueError(f"no center neighbors available after excluding {exclude_well}")
    return np.asarray([pair[0] for pair in pairs[:n_neighbors]], dtype=float)


def _radius_center_count(
    index: NeighborIndex,
    anchor_xy: np.ndarray,
    *,
    exclude_well: str,
    radius_ft: float,
) -> int:
    excluded = index.well_to_code.get(str(exclude_well), -1)
    codes = index.center_tree.query_ball_point(anchor_xy, r=float(radius_ft))
    return int(sum(int(code) != excluded for code in codes))


def _weighted_mean(
    values: np.ndarray,
    distance: np.ndarray,
    *,
    smoothing_ft: float,
) -> np.ndarray:
    weights = 1.0 / (distance**2 + max(float(smoothing_ft), 1e-6) ** 2)
    return np.sum(weights * values, axis=0) / np.sum(weights, axis=0)


def _weighted_std(
    values: np.ndarray,
    distance: np.ndarray,
    *,
    smoothing_ft: float,
) -> np.ndarray:
    weights = 1.0 / (distance**2 + max(float(smoothing_ft), 1e-6) ** 2)
    mean = np.sum(weights * values, axis=0) / np.sum(weights, axis=0)
    variance = np.sum(weights * (values - mean) ** 2, axis=0) / np.sum(
        weights,
        axis=0,
    )
    return np.sqrt(np.maximum(variance, 0.0))


def _step_derivative(values: np.ndarray, md: np.ndarray) -> np.ndarray:
    result = np.zeros(len(values), dtype=float)
    if len(values) < 2:
        return result
    delta_md = np.diff(md)
    delta_value = np.diff(values)
    valid = np.isfinite(delta_md) & np.isfinite(delta_value) & (delta_md > 1e-9)
    result[1:] = np.divide(
        delta_value,
        delta_md,
        out=np.zeros_like(delta_value),
        where=valid,
    )
    result[0] = result[1]
    return result


def build_well_neighbor_features(
    frame: pd.DataFrame,
    index: NeighborIndex,
    *,
    n_neighbors: int = 8,
    local_points: int = 8,
    smoothing_ft: float = 25.0,
    dip_window: int = 21,
    feature_groups: Sequence[str] | None = None,
) -> pd.DataFrame:
    """Build bias-invariant neighbor signals and confidence features."""
    selected_groups = tuple(
        NEIGHBOR_FEATURE_GROUPS if feature_groups is None else feature_groups
    )
    unknown_groups = set(selected_groups) - set(NEIGHBOR_FEATURE_GROUPS)
    if unknown_groups:
        raise ValueError(f"unknown neighbor feature groups: {sorted(unknown_groups)}")
    selected_columns = [
        column
        for group in selected_groups
        for column in NEIGHBOR_FEATURE_GROUPS[group]
    ]
    required = {
        "well",
        "eval_order",
        "baseline",
        "x",
        "y",
        "z",
        "dx_ps",
        "dy_ps",
        "dz_ps",
        "md",
        "pf_tvt",
        "gr",
    }
    missing = required - set(frame)
    if missing:
        raise ValueError(f"neighbor feature frame missing columns: {sorted(missing)}")
    if frame["well"].nunique() != 1:
        raise ValueError("build_well_neighbor_features requires exactly one target well")

    ordered = frame.sort_values("eval_order", kind="stable")
    well = str(ordered["well"].iloc[0])
    x = ordered["x"].to_numpy(dtype=float)
    y = ordered["y"].to_numpy(dtype=float)
    z = ordered["z"].to_numpy(dtype=float)
    md = ordered["md"].to_numpy(dtype=float)
    baseline = ordered["baseline"].to_numpy(dtype=float)
    pf_tvt = ordered["pf_tvt"].to_numpy(dtype=float)
    target_gr = ordered["gr"].to_numpy(dtype=float)
    query_xy = np.column_stack((x, y))
    anchor_xy = np.array(
        [
            x[0] - float(ordered["dx_ps"].iloc[0]),
            y[0] - float(ordered["dy_ps"].iloc[0]),
        ],
        dtype=float,
    )
    dz_ps = ordered["dz_ps"].to_numpy(dtype=float)

    base_codes = _candidate_codes(
        index,
        anchor_xy,
        exclude_well=well,
        n_neighbors=n_neighbors,
    )
    needs_expanded_neighbors = bool(
        {"multiscale", "direction"} & set(selected_groups)
    )
    max_neighbors = max(16, int(n_neighbors)) if needs_expanded_neighbors else int(
        n_neighbors
    )
    expanded_codes = _candidate_codes(
        index,
        anchor_xy,
        exclude_well=well,
        n_neighbors=max_neighbors,
    )
    base_code_set = set(base_codes)
    candidate_codes = [
        *base_codes,
        *(code for code in expanded_codes if code not in base_code_set),
    ]
    base_count = len(base_codes)
    smoothing_values = (
        tuple(sorted({10.0, 25.0, 50.0, float(smoothing_ft)}))
        if "multiscale" in selected_groups
        else (float(smoothing_ft),)
    )
    drift_by_smoothing: dict[float, list[np.ndarray]] = {
        smoothing: [] for smoothing in smoothing_values
    }
    distance_stack: list[np.ndarray] = []
    gr_stack: list[np.ndarray] = []
    for code in candidate_codes:
        neighbor = index.wells[code]
        combined_xy = np.vstack((anchor_xy, query_xy))
        sample_distance, sample_index = _surface_samples(
            neighbor,
            combined_xy,
            local_points=local_points,
        )
        for current_smoothing in smoothing_values:
            surface_u = _interpolate_surface(
                neighbor.u,
                sample_distance,
                sample_index,
                smoothing_ft=current_smoothing,
            )
            # Form the within-neighbor difference before any cross-well
            # weighting. This is invariant to a per-well additive datum.
            drift_by_smoothing[current_smoothing].append(
                surface_u[1:] - surface_u[0]
            )
        if "gr_consistency" in selected_groups:
            surface_gr = _interpolate_surface(
                neighbor.gr,
                sample_distance,
                sample_index,
                smoothing_ft=smoothing_ft,
            )
            gr_stack.append(surface_gr[1:])
        nearest_distance = sample_distance[:, 0]
        distance_stack.append(np.hypot(nearest_distance[1:], nearest_distance[0]))

    drift_stacks = {
        smoothing: np.stack(values)
        for smoothing, values in drift_by_smoothing.items()
    }
    drift = drift_stacks[float(smoothing_ft)][:base_count]
    distance = np.stack(distance_stack)
    base_distance = distance[:base_count]
    neighbor_drift = _weighted_mean(
        drift,
        base_distance,
        smoothing_ft=smoothing_ft,
    )

    dip_by_neighbor = np.stack([_step_derivative(values, md) for values in drift])
    neighbor_dip = np.nanmedian(dip_by_neighbor, axis=0)
    if dip_window > 1:
        neighbor_dip = (
            pd.Series(neighbor_dip)
            .rolling(int(dip_window), center=True, min_periods=1)
            .median()
            .to_numpy(dtype=float)
        )

    nb_tvt = baseline + neighbor_drift - dz_ps
    data: dict[str, np.ndarray] = {
        "nb_tvt": nb_tvt,
        "nb_delta": nb_tvt - baseline,
        "nb_pf_diff": nb_tvt - pf_tvt,
        "nb_dip": neighbor_dip,
        "nb_dU_min": np.full(len(ordered), float(np.min(neighbor_drift))),
        "nb_dU_max": np.full(len(ordered), float(np.max(neighbor_drift))),
    }

    if "density" in selected_groups:
        center_distances = _nearest_center_distances(
            index,
            anchor_xy,
            exclude_well=well,
            n_neighbors=min(8, len(index.wells) - (well in index.well_to_code)),
        )
        data.update(
            {
                "nb_center_dist_min": np.full(len(ordered), np.min(center_distances)),
                "nb_center_dist_mean": np.full(len(ordered), np.mean(center_distances)),
                "nb_center_dist_std": np.full(len(ordered), np.std(center_distances)),
                "nb_center_count_r3000": np.full(
                    len(ordered),
                    _radius_center_count(
                        index,
                        anchor_xy,
                        exclude_well=well,
                        radius_ft=3000.0,
                    ),
                ),
            }
        )

    if "multiscale" in selected_groups:
        for current_k in (4, 8, 16):
            use_k = min(current_k, len(candidate_codes))
            for current_smoothing in smoothing_values:
                if current_k == 8 and current_smoothing == 25.0:
                    continue
                current_drift = _weighted_mean(
                    drift_stacks[current_smoothing][:use_k],
                    distance[:use_k],
                    smoothing_ft=current_smoothing,
                )
                data[
                    f"nb_delta_k{current_k}_s{int(current_smoothing)}"
                ] = current_drift - dz_ps

    if "direction" in selected_groups:
        target_vector = np.array(
            [float(ordered["dx_ps"].iloc[-1]), float(ordered["dy_ps"].iloc[-1])],
            dtype=float,
        )
        if np.linalg.norm(target_vector) <= 1e-9:
            target_vector = query_xy[-1] - query_xy[0]
        if np.linalg.norm(target_vector) <= 1e-9:
            target_vector = np.array([1.0, 0.0])
        target_vector /= np.linalg.norm(target_vector)
        center_vectors = np.stack(
            [index.wells[code].center_xy - anchor_xy for code in candidate_codes]
        )
        center_norm = np.linalg.norm(center_vectors, axis=1)
        center_unit = np.divide(
            center_vectors,
            center_norm[:, None],
            out=np.zeros_like(center_vectors),
            where=center_norm[:, None] > 1e-9,
        )
        along_mask = np.abs(center_unit @ target_vector) >= np.sqrt(0.5)
        cross_mask = ~along_mask

        def directional_drift(mask: np.ndarray) -> np.ndarray:
            if not mask.any():
                return neighbor_drift
            return _weighted_mean(
                drift_stacks[float(smoothing_ft)][mask],
                distance[mask],
                smoothing_ft=smoothing_ft,
            )

        along_drift = directional_drift(along_mask)
        cross_drift = directional_drift(cross_mask)
        data.update(
            {
                "nb_delta_along": along_drift - dz_ps,
                "nb_delta_cross": cross_drift - dz_ps,
                "nb_delta_direction_gap": along_drift - cross_drift,
                "nb_along_count": np.full(len(ordered), int(along_mask.sum())),
                "nb_cross_count": np.full(len(ordered), int(cross_mask.sum())),
            }
        )

    if "gr_consistency" in selected_groups:
        neighbor_gr = np.stack(gr_stack)[:base_count]
        gr_difference = neighbor_gr - target_gr[None, :]
        gr_abs_difference = np.abs(gr_difference)
        data.update(
            {
                "nb_gr_diff_mean": _weighted_mean(
                    gr_difference,
                    base_distance,
                    smoothing_ft=smoothing_ft,
                ),
                "nb_gr_absdiff_mean": _weighted_mean(
                    gr_abs_difference,
                    base_distance,
                    smoothing_ft=smoothing_ft,
                ),
                "nb_gr_absdiff_std": _weighted_std(
                    gr_abs_difference,
                    base_distance,
                    smoothing_ft=smoothing_ft,
                ),
            }
        )
    if "divergence" in selected_groups:
        data["nb_dU_std"] = _weighted_std(
            drift,
            base_distance,
            smoothing_ft=smoothing_ft,
        )

    output = pd.DataFrame(data, index=ordered.index).loc[:, selected_columns]
    if not np.isfinite(output.to_numpy(dtype=float)).all():
        raise RuntimeError(f"non-finite neighbor features for well {well}")
    return output.reindex(frame.index).astype(np.float32)


def add_neighbor_features(
    frame: pd.DataFrame,
    index: NeighborIndex,
    *,
    n_neighbors: int = 8,
    local_points: int = 8,
    smoothing_ft: float = 25.0,
    dip_window: int = 21,
) -> pd.DataFrame:
    """Return a copy of a Gate2 frame augmented with G3.2 features."""
    overlap = set(frame) & set(NEIGHBOR_FEATURE_COLUMNS)
    if overlap:
        raise ValueError(f"frame already has neighbor features: {sorted(overlap)}")
    features = compute_neighbor_features(
        frame,
        index,
        n_neighbors=n_neighbors,
        local_points=local_points,
        smoothing_ft=smoothing_ft,
        dip_window=dip_window,
    )
    output = frame.copy()
    output.loc[:, list(NEIGHBOR_FEATURE_COLUMNS)] = features
    return output


def compute_neighbor_features(
    frame: pd.DataFrame,
    index: NeighborIndex,
    *,
    n_neighbors: int = 8,
    local_points: int = 8,
    smoothing_ft: float = 25.0,
    dip_window: int = 21,
    feature_groups: Sequence[str] | None = None,
) -> pd.DataFrame:
    """Compute selected neighbor groups, preserving the input frame row index."""
    selected_groups = tuple(
        NEIGHBOR_FEATURE_GROUPS if feature_groups is None else feature_groups
    )
    selected_columns = [
        column
        for group in selected_groups
        for column in NEIGHBOR_FEATURE_GROUPS[group]
    ]
    parts = []
    for _, group in frame.groupby("well", sort=False):
        parts.append(
            build_well_neighbor_features(
                group,
                index,
                n_neighbors=n_neighbors,
                local_points=local_points,
                smoothing_ft=smoothing_ft,
                dip_window=dip_window,
                feature_groups=selected_groups,
            )
        )
    features = pd.concat(parts).reindex(frame.index)
    if list(features.columns) != selected_columns:
        raise RuntimeError("neighbor feature schema changed unexpectedly")
    return features


__all__ = [
    "BASE_NEIGHBOR_FEATURE_COLUMNS",
    "DENSITY_FEATURE_COLUMNS",
    "DIRECTION_FEATURE_COLUMNS",
    "DIVERGENCE_FEATURE_COLUMNS",
    "GR_CONSISTENCY_FEATURE_COLUMNS",
    "MULTISCALE_FEATURE_COLUMNS",
    "NEIGHBOR_FEATURE_COLUMNS",
    "NEIGHBOR_FEATURE_GROUPS",
    "NeighborIndex",
    "OffsetWell",
    "add_neighbor_features",
    "build_neighbor_index",
    "build_well_neighbor_features",
    "compute_neighbor_features",
]
