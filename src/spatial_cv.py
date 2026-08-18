"""Spatially blocked well-level cross-validation helpers.

Wells are represented by the median X/Y coordinate of their complete
horizontal trajectory. K-means is used only to form contiguous spatial blocks;
all rows from a well remain in exactly one validation fold.
"""

from __future__ import annotations

from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans


def read_well_centers(raw_paths: Mapping[str, str | Path]) -> pd.DataFrame:
    """Read finite median X/Y coordinates for each truth-bearing well."""
    rows: list[tuple[str, float, float]] = []
    for well, path in sorted(raw_paths.items()):
        frame = pd.read_csv(path, usecols=["X", "Y"])
        x = pd.to_numeric(frame["X"], errors="coerce").replace(
            [np.inf, -np.inf],
            np.nan,
        )
        y = pd.to_numeric(frame["Y"], errors="coerce").replace(
            [np.inf, -np.inf],
            np.nan,
        )
        finite = x.notna() & y.notna()
        if not finite.any():
            raise ValueError(f"well {well} has no finite X/Y coordinates")
        rows.append((str(well), float(x[finite].median()), float(y[finite].median())))
    if not rows:
        raise ValueError("no well centers available")
    return pd.DataFrame(rows, columns=["well", "center_x", "center_y"])


def make_spatial_folds(
    frame: pd.DataFrame,
    *,
    raw_paths: Mapping[str, str | Path],
    n_splits: int = 5,
    n_blocks: int | None = None,
    seed: int = 2026,
) -> tuple[list[tuple[np.ndarray, np.ndarray]], pd.DataFrame]:
    """Cluster well centers and return row indices for whole-block holdouts."""
    if "well" not in frame:
        raise ValueError("spatial CV frame requires a well column")
    wells = frame["well"].astype(str)
    unique_wells = sorted(wells.unique())
    if len(unique_wells) < n_splits:
        raise ValueError("fewer unique wells than requested spatial folds")
    n_blocks = n_splits if n_blocks is None else int(n_blocks)
    if n_blocks < n_splits:
        raise ValueError("spatial block count must be at least the fold count")
    if n_blocks > len(unique_wells):
        raise ValueError("spatial block count exceeds the number of wells")
    missing = [well for well in unique_wells if well not in raw_paths]
    if missing:
        raise FileNotFoundError(f"missing raw paths for wells: {missing[:3]}")

    centers = read_well_centers({well: raw_paths[well] for well in unique_wells})
    xy = centers.loc[:, ["center_x", "center_y"]].to_numpy(dtype=float)
    block_labels = KMeans(
        n_clusters=n_blocks,
        random_state=seed,
        n_init=20,
    ).fit_predict(xy)
    centers["spatial_block"] = block_labels.astype(int)
    rows_by_well = wells.value_counts()
    centers["rows"] = centers["well"].map(rows_by_well).to_numpy(dtype=int)
    block_rows = (
        centers.groupby("spatial_block", sort=True)["rows"].sum().to_dict()
    )
    fold_rows = np.zeros(n_splits, dtype=np.int64)
    block_to_fold: dict[int, int] = {}
    for block in sorted(block_rows, key=lambda value: (-block_rows[value], value)):
        fold = int(np.argmin(fold_rows))
        block_to_fold[int(block)] = fold
        fold_rows[fold] += int(block_rows[block])
    centers["spatial_fold"] = centers["spatial_block"].map(block_to_fold).astype(int)
    fold_by_well = centers.set_index("well")["spatial_fold"]
    row_fold = wells.map(fold_by_well).to_numpy(dtype=int)

    splits: list[tuple[np.ndarray, np.ndarray]] = []
    for fold in range(n_splits):
        valid_indices = np.flatnonzero(row_fold == fold)
        train_indices = np.flatnonzero(row_fold != fold)
        if len(valid_indices) == 0 or len(train_indices) == 0:
            raise RuntimeError(f"empty spatial split {fold}")
        train_wells = set(wells.iloc[train_indices])
        valid_wells = set(wells.iloc[valid_indices])
        if train_wells & valid_wells:
            raise RuntimeError(f"well leakage in spatial split {fold}")
        splits.append((train_indices, valid_indices))
    return splits, centers.sort_values(
        ["spatial_fold", "spatial_block", "well"]
    ).reset_index(drop=True)


def fold_distance_summary(centers: pd.DataFrame) -> list[dict[str, float | int]]:
    """Summarize each spatial block and its separation from training centers."""
    required = {"well", "center_x", "center_y", "spatial_fold"}
    missing = required - set(centers)
    if missing:
        raise ValueError(f"center table missing columns: {sorted(missing)}")
    xy = centers.loc[:, ["center_x", "center_y"]].to_numpy(dtype=float)
    labels = centers["spatial_fold"].to_numpy(dtype=int)
    reports: list[dict[str, float | int]] = []
    for fold in sorted(np.unique(labels)):
        valid_xy = xy[labels == fold]
        train_xy = xy[labels != fold]
        difference = valid_xy[:, None, :] - train_xy[None, :, :]
        nearest = np.sqrt(np.sum(difference**2, axis=2)).min(axis=1)
        reports.append(
            {
                "fold": int(fold),
                "valid_wells": int(len(valid_xy)),
                "nearest_train_center_min": float(np.min(nearest)),
                "nearest_train_center_median": float(np.median(nearest)),
                "nearest_train_center_mean": float(np.mean(nearest)),
                "nearest_train_center_max": float(np.max(nearest)),
            }
        )
    return reports


__all__ = [
    "fold_distance_summary",
    "make_spatial_folds",
    "read_well_centers",
]
