import json
import sys
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from analyze_control_oof import analyze_control_oof


def test_analyzer_excludes_lockbox_before_reporting(tmp_path: Path) -> None:
    rows = []
    for well_index in range(4):
        for row_id in range(5):
            truth = float(100 + well_index + row_id)
            rows.append(
                {
                    "well": f"w{well_index}",
                    "row_id": row_id,
                    "ytrue": truth,
                    "control_tvt": truth + 1.0,
                }
            )
    oof = tmp_path / "control.parquet"
    pd.DataFrame(rows).to_parquet(oof, index=False, compression="zstd")
    scores = tmp_path / "scores.json"
    scores.write_text(
        json.dumps(
            {
                "rows": 20,
                "wells": 4,
                "nan_ytrue": 0,
                "nan_control_tvt": 0,
                "pooled_rmse_recomputed": 1.0,
                "overall_scores": {"ridge (pp)": 1.0},
                "fold_scores": {"ridge (pp)": [1.0] * 5},
            }
        ),
        encoding="utf-8",
    )
    lockbox = tmp_path / "lockbox.json"
    lockbox.write_text(
        json.dumps(
            {
                "status": "sealed",
                "well_ids": ["w3"],
                "lockbox_wells": 1,
                "development_wells": 3,
            }
        ),
        encoding="utf-8",
    )

    development, report = analyze_control_oof(oof, scores, lockbox)

    assert set(development["well"]) == {"w0", "w1", "w2"}
    assert len(development) == 15
    assert report["development_only"]["pooled_rmse"] == 1.0
    assert report["c_lockbox"]["performance_numbers_computed_locally"] is False
