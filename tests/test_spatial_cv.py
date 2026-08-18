from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.spatial_cv import make_spatial_folds


class SpatialCVTests(unittest.TestCase):
    def test_whole_wells_are_kept_in_one_spatial_fold(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw_paths = {}
            rows = []
            for index in range(10):
                well = f"w{index}"
                path = root / f"{well}__horizontal_well.csv"
                pd.DataFrame(
                    {
                        "X": np.full(3, float(index * 1000)),
                        "Y": np.full(3, float((index % 2) * 100)),
                    }
                ).to_csv(path, index=False)
                raw_paths[well] = path
                rows.extend([(well, 0), (well, 1)])
            frame = pd.DataFrame(rows, columns=["well", "row"])
            splits, centers = make_spatial_folds(
                frame,
                raw_paths=raw_paths,
                n_splits=2,
                n_blocks=4,
                seed=7,
            )
            self.assertEqual(len(splits), 2)
            self.assertEqual(set(centers["well"]), set(raw_paths))
            self.assertTrue(
                (centers.groupby("spatial_block")["spatial_fold"].nunique() == 1).all()
            )
            seen = np.zeros(len(frame), dtype=int)
            for train_indices, valid_indices in splits:
                train_wells = set(frame.iloc[train_indices]["well"])
                valid_wells = set(frame.iloc[valid_indices]["well"])
                self.assertFalse(train_wells & valid_wells)
                seen[valid_indices] += 1
            np.testing.assert_array_equal(seen, np.ones(len(frame), dtype=int))


if __name__ == "__main__":
    unittest.main()
