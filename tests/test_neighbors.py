from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.neighbors import (
    BASE_NEIGHBOR_FEATURE_COLUMNS,
    NEIGHBOR_FEATURE_COLUMNS,
    add_neighbor_features,
    build_neighbor_index,
    compute_neighbor_features,
)
from src.residual_gbm import assert_no_leakage


def _write_well(root: Path, well: str, datum: float, slope: float) -> Path:
    md = np.arange(8, dtype=float)
    frame = pd.DataFrame(
        {
            "MD": md,
            "X": 100.0 * int(well) + md,
            "Y": np.zeros(len(md)),
            "Z": 1000.0 + md,
            "GR": 80.0 + slope * md,
            "TVT": datum + slope * md - (1000.0 + md),
        }
    )
    path = root / f"{well}__horizontal_well.csv"
    frame.to_csv(path, index=False)
    return path


def _target_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "well": ["0"] * 4,
            "eval_order": np.arange(4),
            "baseline": np.full(4, 500.0),
            "x": 100.0 + np.arange(1.0, 5.0),
            "y": np.zeros(4),
            "z": 1001.0 + np.arange(4),
            "dx_ps": np.arange(1.0, 5.0),
            "dy_ps": np.zeros(4),
            "dz_ps": np.arange(1.0, 5.0),
            "md": 10.0 + np.arange(1.0, 5.0),
            "pf_tvt": np.full(4, 501.0),
            "gr": 82.0 + np.arange(4),
        }
    )


class NeighborFeatureTests(unittest.TestCase):
    def test_per_well_datum_shift_cancels(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths_a = [
                _write_well(root, "0", 1_000_000.0, 50.0),
                _write_well(root, "1", 2000.0, 2.0),
                _write_well(root, "2", 3000.0, 4.0),
            ]
            index_a = build_neighbor_index(paths_a, stride=1)
            features_a = add_neighbor_features(
                _target_frame(),
                index_a,
                n_neighbors=2,
                local_points=2,
            )

            paths_b = [
                _write_well(root, "0", -9_000_000.0, 50.0),
                _write_well(root, "1", 22_000.0, 2.0),
                _write_well(root, "2", -37_000.0, 4.0),
            ]
            index_b = build_neighbor_index(paths_b, stride=1)
            features_b = add_neighbor_features(
                _target_frame(),
                index_b,
                n_neighbors=2,
                local_points=2,
            )
            np.testing.assert_allclose(
                features_a.loc[:, NEIGHBOR_FEATURE_COLUMNS],
                features_b.loc[:, NEIGHBOR_FEATURE_COLUMNS],
                atol=1e-5,
            )

    def test_target_well_is_excluded(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index = build_neighbor_index(
                [
                    _write_well(root, "0", 1_000_000.0, 1000.0),
                    _write_well(root, "1", 2000.0, 2.0),
                ],
                stride=1,
            )
            features = add_neighbor_features(
                _target_frame(),
                index,
                n_neighbors=1,
                local_points=2,
            )
            self.assertLess(float(np.abs(features["nb_delta"]).max()), 20.0)

    def test_leakage_audit_accepts_only_reviewed_neighbor_features(self) -> None:
        assert_no_leakage(["baseline", *NEIGHBOR_FEATURE_COLUMNS])
        with self.assertRaisesRegex(ValueError, "unreviewed neighbor"):
            assert_no_leakage(["nb_raw_u"])

    def test_base_only_fast_path_matches_full_feature_computation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index = build_neighbor_index(
                [
                    _write_well(root, "0", 1000.0, 1.0),
                    _write_well(root, "1", 2000.0, 2.0),
                    _write_well(root, "2", 3000.0, 3.0),
                ],
                stride=1,
            )
            full = compute_neighbor_features(
                _target_frame(),
                index,
                n_neighbors=2,
                local_points=2,
            )
            base_only = compute_neighbor_features(
                _target_frame(),
                index,
                n_neighbors=2,
                local_points=2,
                feature_groups=("base",),
            )
            np.testing.assert_allclose(
                full.loc[:, BASE_NEIGHBOR_FEATURE_COLUMNS],
                base_only,
                atol=1e-6,
            )


if __name__ == "__main__":
    unittest.main()
