from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from src.selector import (
    PrefixCutStats,
    SelectorPolicy,
    aggregate_prefix_report,
    assert_selector_inputs,
    mask_after_cut,
    select_pf_weight,
    visible_prefix_cuts,
)


def _horizontal_frame(known_rows: int = 200, hidden_rows: int = 50) -> pd.DataFrame:
    rows = known_rows + hidden_rows
    return pd.DataFrame(
        {
            "MD": np.arange(rows, dtype=float),
            "X": np.arange(rows, dtype=float),
            "Y": np.zeros(rows),
            "Z": np.linspace(1000.0, 1010.0, rows),
            "GR": np.linspace(20.0, 80.0, rows),
            "TVT_input": np.r_[
                np.linspace(5000.0, 5005.0, known_rows),
                np.full(hidden_rows, np.nan),
            ],
        }
    )


class SelectorTests(unittest.TestCase):
    def test_rejects_training_target(self) -> None:
        frame = _horizontal_frame()
        frame["TVT"] = 1.0
        with self.assertRaisesRegex(ValueError, "forbidden"):
            assert_selector_inputs(frame)

    def test_cut_masks_only_after_anchor(self) -> None:
        frame = _horizontal_frame()
        cut = visible_prefix_cuts(frame, fractions=(0.5,))[0]
        masked = mask_after_cut(frame, cut)
        self.assertTrue(masked["TVT_input"].iloc[: cut.cutoff_position + 1].notna().all())
        self.assertTrue(masked["TVT_input"].iloc[cut.cutoff_position + 1 :].isna().all())
        self.assertTrue(frame["TVT_input"].iloc[:200].notna().all())

    def test_guarded_policy_falls_back_to_gbm(self) -> None:
        stats = [
            PrefixCutStats(0.5, 100, 100.0, -10.0, 400.0),
            PrefixCutStats(0.7, 100, 100.0, -20.0, 400.0),
        ]
        report = aggregate_prefix_report(stats)
        policy = SelectorPolicy(
            "guarded",
            shrink=1.0,
            min_gain=0.25,
            min_consistency=0.5,
        )
        self.assertEqual(select_pf_weight(report, policy), 0.0)

    def test_positive_prefix_signal_produces_bounded_weight(self) -> None:
        stats = [
            PrefixCutStats(0.5, 100, 400.0, 300.0, 500.0),
            PrefixCutStats(0.7, 100, 400.0, 280.0, 500.0),
        ]
        report = aggregate_prefix_report(stats)
        policy = SelectorPolicy("half", shrink=0.5, max_pf_weight=0.4)
        weight = select_pf_weight(report, policy)
        self.assertGreater(weight, 0.0)
        self.assertLessEqual(weight, 0.4)


if __name__ == "__main__":
    unittest.main()
