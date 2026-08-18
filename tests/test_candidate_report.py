import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from candidate_report import report_candidate


def _frame() -> pd.DataFrame:
    rows = []
    for well_index in range(10):
        for row_index in range(12):
            truth = float(100 + 2 * well_index + row_index)
            rows.append(
                {
                    "well": f"w{well_index}",
                    "truth": truth,
                    "baseline": truth + 2.0,
                    "candidate": truth + 0.5,
                    "control": truth + (-1.0 if row_index % 2 else 1.0),
                }
            )
    return pd.DataFrame(rows)


def test_report_excludes_sealed_lockbox(tmp_path: Path) -> None:
    lockbox = tmp_path / "lockbox.json"
    lockbox.write_text(
        json.dumps(
            {
                "status": "sealed",
                "lockbox_wells": 2,
                "well_ids": ["w8", "w9"],
            }
        ),
        encoding="utf-8",
    )

    report = report_candidate(
        _frame(),
        candidate_name="synthetic",
        candidate_col="candidate",
        baseline_col="baseline",
        control_col="control",
        lockbox_path=lockbox,
        bootstrap_iterations=200,
        runtime={"within_kaggle_9h": True},
        hyperparameter_sources={"offset": "fixed before synthetic test"},
    )

    assert report["scope"]["development_wells"] == 8
    assert report["scope"]["sealed_lockbox_wells"] == 2
    assert report["scope"]["lockbox_rows_excluded"] == 24
    assert report["1_pooled_oof_rmse"]["candidate"] == 0.5
    assert report["1_pooled_oof_rmse"]["baseline"] == 2.0
    assert report["3_c_lockbox"]["result"] is None
    assert report["2_well_bootstrap_95ci"]["ci95_ft"][0] > 0.0
    assert report["5_catastrophic_wells"]["catastrophic_count_increased"] is False
    assert report["7_implementable_linear_blend"]["cross_fitted_blend_rmse"] >= 0.0


def test_report_without_control_is_not_ready_for_lockbox() -> None:
    report = report_candidate(
        _frame(),
        candidate_name="no-control",
        candidate_col="candidate",
        baseline_col="baseline",
        control_col=None,
        lockbox_path=None,
        bootstrap_iterations=100,
        runtime={"within_kaggle_9h": True},
    )

    assert report["6_control_error_correlation"]["rho"] is None
    assert report["7_implementable_linear_blend"] is None
    assert report["3_c_lockbox"]["ready_to_open"] is False
