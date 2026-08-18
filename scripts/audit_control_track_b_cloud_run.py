"""Audit the completed private D kernel without submitting it."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RUN = (
    ROOT
    / "docs"
    / "control_runs"
    / "2026-07-26"
    / "jinzhouli__rogii-control-plus-track-b-d-20260726"
)
CLOUD_NOTEBOOK = RUN / "cloud_source_v1" / "rogii-control-plus-track-b-d-20260726.ipynb"
LOCAL_NOTEBOOK = (
    ROOT
    / "notebooks"
    / "push_control_track_b_d_20260726"
    / "rogii-control-track-b-d-20260726.ipynb"
)
OUTPUT_DIR = RUN / "output_v1"
REPORT_PATH = RUN / "cloud_v1_audit.json"
KEY_LOG = RUN / "cloud_log_key_lines.txt"
SAMPLE = ROOT / "data" / "raw" / "sample_submission.csv"
EXPECTED_CONTROL_SHA = (
    "b192d3f348ae00680dc4df942b95cef5fd708c636a741f77dfb6b6e89b9ded4a"
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _cell_output_text(notebook: dict[str, object]) -> tuple[str, list[dict[str, object]]]:
    parts: list[str] = []
    errors: list[dict[str, object]] = []
    for index, cell in enumerate(notebook["cells"]):
        for output in cell.get("outputs", []):
            if output.get("output_type") == "error":
                errors.append(
                    {
                        "cell": index,
                        "ename": output.get("ename"),
                        "evalue": output.get("evalue"),
                        "traceback": output.get("traceback"),
                    }
                )
            text = output.get("text")
            if isinstance(text, list):
                parts.extend(str(item) for item in text)
            elif isinstance(text, str):
                parts.append(text)
            data = output.get("data", {})
            plain = data.get("text/plain") if isinstance(data, dict) else None
            if isinstance(plain, list):
                parts.extend(str(item) for item in plain)
            elif isinstance(plain, str):
                parts.append(plain)
    return "".join(parts), errors


def main() -> None:
    if REPORT_PATH.exists():
        raise FileExistsError(f"refusing to overwrite: {REPORT_PATH}")
    local = json.loads(LOCAL_NOTEBOOK.read_text(encoding="utf-8"))
    cloud = json.loads(CLOUD_NOTEBOOK.read_text(encoding="utf-8"))
    stream_text, errors = _cell_output_text(cloud)
    log_text = KEY_LOG.read_text(encoding="utf-8")
    relevant_patterns = (
        "projection applied",
        "test wells:",
        "GUARDED override done:",
        "TRACK_B_DEPLOYMENT_WEIGHT:",
        "CONTROL_DEPLOYMENT_WEIGHT:",
        "CONTROL_TO_BLEND_DELTA_SUMMARY:",
        "FINAL_HARD_CHECKS:",
    )
    relevant_lines = [
        line
        for line in log_text.splitlines()
        if any(pattern in line for pattern in relevant_patterns)
    ]

    final = pd.read_csv(OUTPUT_DIR / "submission.csv")
    control = pd.read_csv(OUTPUT_DIR / "submission_control_a_v2_unchanged.csv")
    sample = pd.read_csv(SAMPLE)
    delta = final["tvt"].to_numpy(dtype=float) - control["tvt"].to_numpy(
        dtype=float
    )
    recomputed = {
        "mean": float(np.mean(delta)),
        "std": float(np.std(delta)),
        "min": float(np.min(delta)),
        "max": float(np.max(delta)),
    }
    recorded = json.loads(
        (OUTPUT_DIR / "control_track_b_delta_report.json").read_text(
            encoding="utf-8"
        )
    )
    well_report = pd.read_csv(OUTPUT_DIR / "control_track_b_well_report.csv")
    guard_match = re.search(
        r"GUARDED override done: overridden=(\d+) skipped=(\d+)",
        log_text,
    )
    checks = {
        "cloud_cell_count_60": len(cloud["cells"]) == 60,
        "local_cloud_cell_types_equal": (
            [cell["cell_type"] for cell in local["cells"]]
            == [cell["cell_type"] for cell in cloud["cells"]]
        ),
        "local_cloud_cell_sources_equal": (
            [cell["source"] for cell in local["cells"]]
            == [cell["source"] for cell in cloud["cells"]]
        ),
        "cloud_pull_has_no_execution_outputs": (
            len(errors) == 0
            and sum(len(cell.get("outputs", [])) for cell in cloud["cells"])
            == 0
        ),
        "kaggle_log_page_reports_success": (
            "Status: Successfully ran in 820.4s" in log_text
            and "contained no traceback" in log_text
        ),
        "guard_print_present": guard_match is not None,
        "guard_overridden_3": (
            guard_match is not None and int(guard_match.group(1)) == 3
        ),
        "guard_skipped_0": (
            guard_match is not None and int(guard_match.group(2)) == 0
        ),
        "rows_match_sample": len(final) == len(sample) == len(control),
        "columns_exact": list(final.columns) == ["id", "tvt"],
        "id_order_matches_sample": final["id"].astype(str).equals(
            sample["id"].astype(str)
        ),
        "duplicate_ids_zero": int(final["id"].duplicated().sum()) == 0,
        "nan_tvt_zero": int(final["tvt"].isna().sum()) == 0,
        "finite_tvt": bool(
            np.isfinite(final["tvt"].to_numpy(dtype=float)).all()
        ),
        "control_copy_sha_matches_a_v2": (
            _sha256(OUTPUT_DIR / "submission_control_a_v2_unchanged.csv")
            == EXPECTED_CONTROL_SHA
        ),
        "track_b_weight_0_12": recorded["TRACK_B_WEIGHT"] == 0.12,
        "control_weight_0_88": recorded["CONTROL_WEIGHT"] == 0.88,
        "delta_stats_match_report": all(
            abs(recomputed[key] - float(recorded[key])) <= 1e-9
            for key in recomputed
        ),
        "delta_std_guard_passed": recomputed["std"] <= 2.0,
        "failed_wells_zero": recorded["failed_wells"] == 0,
        "fallback_wells_zero": recorded["model_fallback_wells"] == 0,
        "well_report_rows_3": len(well_report) == 3,
        "well_report_fallback_zero": (
            int(well_report["fallback_used"].astype(bool).sum()) == 0
        ),
        "competition_submission_performed": False,
    }
    required_true = [
        key for key in checks if key != "competition_submission_performed"
    ]
    if not all(checks[key] for key in required_true):
        raise RuntimeError(json.dumps(checks, indent=2, sort_keys=True))

    report = {
        "source_label": "[自测][私有kernel v1输出审计]",
        "kernel_ref": "jinzhouli/rogii-control-plus-track-b-d-20260726",
        "kernel_status": "COMPLETE",
        "notebook_version": 1,
        "submitted_to_competition": False,
        "local_notebook_sha256": _sha256(LOCAL_NOTEBOOK),
        "cloud_notebook_sha256": _sha256(CLOUD_NOTEBOOK),
        "cloud_source_cells_equal_local": True,
        "final_submission_sha256": _sha256(OUTPUT_DIR / "submission.csv"),
        "control_submission_sha256": _sha256(
            OUTPUT_DIR / "submission_control_a_v2_unchanged.csv"
        ),
        "rows": len(final),
        "delta_mean_std_min_max": recomputed,
        "guard_counts": {
            "overridden": int(guard_match.group(1)),
            "skipped": int(guard_match.group(2)),
        },
        "relevant_cloud_output_lines": relevant_lines,
        "cloud_pull_execution_outputs": errors,
        "kaggle_log_source": (
            "authenticated Logs page read in full; review-critical lines "
            "saved in cloud_log_key_lines.txt"
        ),
        "checks": checks,
    }
    REPORT_PATH.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True), flush=True)
    print(f"wrote {REPORT_PATH}", flush=True)


if __name__ == "__main__":
    main()
