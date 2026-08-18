import sys
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ruler import oracle_predictions


def test_oracle_ladder_recovers_constant_and_line() -> None:
    md = np.arange(100.0, 111.0)
    carry = 1000.0
    truth = carry + 4.0 + 2.5 * (md - md[0])

    predictions = oracle_predictions(md, truth, carry)

    assert np.allclose(predictions["flat"], carry)
    assert np.allclose(predictions["constant"], np.mean(truth))
    assert np.allclose(predictions["line"], truth)
    assert np.allclose(predictions["smooth"], truth)


def test_robust_smooth_remains_finite_with_outlier() -> None:
    md = np.arange(80.0)
    truth = 200.0 + 0.1 * md + 0.002 * md**2
    truth[40] += 100.0

    predictions = oracle_predictions(md, truth, carry=200.0)

    assert set(predictions) == {"flat", "constant", "line", "smooth"}
    assert all(np.isfinite(values).all() for values in predictions.values())
