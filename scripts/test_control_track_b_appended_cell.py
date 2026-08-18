"""Execute only the D-final Track-B cell against local three-well test data.

The control CSV is the byte-verified visible three-well output from this
account's completed private A-v2 control kernel. The untouched upstream
control notebook is not executed locally, so mounted third-party model
artifacts are never deserialized.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

import nbformat
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = (
    ROOT
    / "notebooks"
    / "control_a_v2_plus_track_b_d_final_20260726.ipynb"
)
CONTROL_FIXTURE = (
    ROOT
    / "docs"
    / "control_runs"
    / "2026-07-25"
    / "jinzhouli__rogii-public-6-451-control-20260725"
    / "output_notebook_v1"
    / "submission.csv"
)
EXPECTED_CONTROL_FIXTURE_SHA256 = (
    "b192d3f348ae00680dc4df942b95cef5fd708c636a741f77dfb6b6e89b9ded4a"
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    if _sha256(CONTROL_FIXTURE) != EXPECTED_CONTROL_FIXTURE_SHA256:
        raise RuntimeError("temporary control fixture SHA-256 mismatch")
    notebook = nbformat.read(NOTEBOOK, as_version=4)
    appended = notebook.cells[-1]
    if appended.cell_type != "code":
        raise RuntimeError("last notebook cell is not executable Track-B code")

    with tempfile.TemporaryDirectory(prefix="rogii_ctb_local_") as temp_name:
        temp = Path(temp_name)
        shutil.copyfile(CONTROL_FIXTURE, temp / "submission.csv")
        previous = Path.cwd()
        os.chdir(temp)
        try:
            namespace = {
                # The real notebook runs in ``__main__``. Dataclasses defined
                # by the embedded source require that module to be registered.
                "__name__": "__main__",
                "np": np,
                "pd": pd,
                "COMPETITION_DATA_ROOT": str(ROOT / "data" / "raw"),
            }
            exec(compile(appended.source, str(NOTEBOOK), "exec"), namespace)
            final = pd.read_csv(temp / "submission.csv")
            sample = pd.read_csv(ROOT / "data" / "raw" / "sample_submission.csv")
            control_copy = pd.read_csv(
                temp / "submission_control_a_v2_unchanged.csv"
            )
            delta_report = json.loads(
                (temp / "control_track_b_delta_report.json").read_text(
                    encoding="utf-8"
                )
            )
        finally:
            os.chdir(previous)

    result = {
        "source_label": "[自测][本账号A-v2可见三井输出]",
        "control_fixture_is_current_account_a_v2_visible_output": True,
        "control_fixture_sha256": EXPECTED_CONTROL_FIXTURE_SHA256,
        "original_control_notebook_executed": False,
        "third_party_pickle_loaded": False,
        "rows": len(final),
        "columns": list(final.columns),
        "id_order_matches_sample": final["id"].astype(str).equals(
            sample["id"].astype(str)
        ),
        "duplicate_ids": int(final["id"].duplicated().sum()),
        "nan_tvt": int(final["tvt"].isna().sum()),
        "finite_tvt": bool(
            np.isfinite(final["tvt"].to_numpy(dtype=float)).all()
        ),
        "control_copy_matches_fixture_rowwise": control_copy.equals(
            pd.read_csv(CONTROL_FIXTURE)
        ),
        "delta_report": delta_report,
    }
    required = {
        "rows_match_sample": result["rows"] == len(sample),
        "columns_exact": result["columns"] == ["id", "tvt"],
        "id_order_matches_sample": result["id_order_matches_sample"],
        "duplicate_ids_zero": result["duplicate_ids"] == 0,
        "nan_tvt_zero": result["nan_tvt"] == 0,
        "finite_tvt": result["finite_tvt"],
        "control_copy_matches_fixture": result[
            "control_copy_matches_fixture_rowwise"
        ],
        "track_b_weight_0_12": delta_report["TRACK_B_WEIGHT"] == 0.12,
        "control_weight_0_88": delta_report["CONTROL_WEIGHT"] == 0.88,
        "delta_std_guard_passed": delta_report["std"] <= 2.0,
        "failed_wells_zero": delta_report["failed_wells"] == 0,
    }
    result["required_checks"] = required
    if not all(required.values()):
        raise RuntimeError(json.dumps(result, indent=2, sort_keys=True))
    print(json.dumps(result, indent=2, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
