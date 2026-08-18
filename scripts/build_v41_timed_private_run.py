#!/usr/bin/env python3
"""Build a private-run-only timed V41 notebook without changing predictions."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "docs/control_runs/2026-07-27/v41_devisualized_dynq0261_review/kernel_upload_v1"
SRC = SRC_DIR / "rogii-v41-devisualized-dynq0261-review.ipynb"
OUT_DIR = ROOT / "docs/control_runs/2026-07-27/v41_devisualized_dynq0261_private_timed/kernel_upload_v1"
OUT = OUT_DIR / "rogii-v41-devisualized-dynq0261-private-timed.ipynb"


def wrap_lines(source: str, start: int, end: int, label: str, count: str, scalable: str) -> str:
    """Wrap an original inclusive line range in a timing context, preserving the body."""
    lines = source.splitlines()
    first = lines[start - 1]
    indent = first[: len(first) - len(first.lstrip())]
    body = ["    " + line for line in lines[start - 1 : end]]
    wrapper = f'{indent}with _rt_loop("{label}", {count}, {scalable}):'
    lines[start - 1 : end] = [wrapper, *body]
    return "\n".join(lines) + ("\n" if source.endswith("\n") else "")


def wrap_many(source: str, specs: list[tuple[int, int, str, str, str]]) -> str:
    for start, end, label, count, scalable in sorted(specs, reverse=True):
        source = wrap_lines(source, start, end, label, count, scalable)
    return source


def main() -> None:
    nb = json.loads(SRC.read_text())
    cells = nb["cells"]

    specs = {
        10: [
            (309, 316, "legacy_offset_imputer_train_wells", "len(well_ids)", "False"),
            (351, 358, "legacy_dense_imputer_train_wells", "len(well_ids)", "False"),
        ],
        18: [(11, 22, "ridge_savgol_test_wells", "df['well'].nunique()", "True")],
        22: [(14, 95, "selector_pf_test_wells", "len(test_wells)", "True")],
        26: [(22, 46, "projection_test_wells", "_base['well'].nunique()", "True")],
        32: [
            (26, 32, "learned_plane_imputer_train_wells", "len(well_ids)", "False"),
            (64, 69, "learned_dense_imputer_train_wells", "len(well_ids)", "False"),
        ],
        33: [
            (118, 118, "learned_likpf_parallel_wells", "len(wids)", "split == 'test'"),
            (123, 125, "learned_features_parallel_wells", "len(paths)", "split == 'test'"),
        ],
        35: [(22, 25, "learned_savgol_test_wells", "dfx['well'].nunique()", "True")],
        39: [(21, 38, "overlap_probe_test_wells", "_op_sub['well'].nunique()", "True")],
        40: [(108, 147, "guarded_contact_override_test_wells", "_sub['well'].nunique()", "True")],
        42: [
            (533, 582, "gold_profile_output_test_wells", "len(reports_by_well)", "True"),
            (642, 681, "gold_contact_override_test_wells", "sub['well'].nunique()", "True"),
            (752, 806, "gold_calibration_test_wells", "len(_gold_wells)", "True"),
        ],
        43: [
            (244, 248, "model_package_tcn_test_wells", "tmp['_group'].nunique()", "True"),
            (352, 359, "model_package_savgol_test_wells", "tmp['_group'].nunique()", "True"),
        ],
        44: [(48, 85, "pf_branch_report_test_wells", "len(globals().get('PF_SEED_BRANCH_STATS', {}) or {})", "True")],
        45: [(83, 111, "dynq0261_applied_test_wells", "len(_dyn_applied)", "True")],
    }
    for idx, ranges in specs.items():
        source = "".join(cells[idx]["source"])
        cells[idx]["source"] = wrap_many(source, ranges).splitlines(keepends=True)

    helper = '''# OUR PRIVATE-RUN-ONLY instrumentation: prediction-neutral wall-clock timers.
import contextlib as _rt_contextlib
import hashlib as _rt_hashlib
import json as _rt_json
import time as _rt_time
from pathlib import Path as _RtPath

_RT_TOTAL_START = _rt_time.perf_counter()
_RT_EVENTS = []
_RT_DISABLED_OR_UNUSED = [
    "optional_oracle_ladder_report (disabled by flag)",
    "optional_selector_sensitivity_report (disabled by flag)",
    "optional_heel_rule_report (disabled by flag)",
    "fig_tracker_vs_truth demo (definition only; calls removed)",
]

@_rt_contextlib.contextmanager
def _rt_loop(label, wells, scalable):
    _start = _rt_time.perf_counter()
    try:
        yield
    finally:
        _seconds = _rt_time.perf_counter() - _start
        _RT_EVENTS.append({
            "label": str(label),
            "wells": int(wells),
            "seconds": float(_seconds),
            "scalable_with_hidden_wells": bool(scalable),
        })
        print("RUNTIME_LOOP", _RT_EVENTS[-1], flush=True)
'''
    helper_cell = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {"tags": ["our-private-runtime-instrumentation"]},
        "outputs": [],
        "source": helper.splitlines(keepends=True),
    }
    cells.insert(2, helper_cell)

    summary = '''# OUR PRIVATE-RUN-ONLY runtime gate report. Runs after the final submission audit.
_rt_total = _rt_time.perf_counter() - _RT_TOTAL_START
_rt_scalable = [x for x in _RT_EVENTS if x["scalable_with_hidden_wells"]]
_rt_wells_seen = max([x["wells"] for x in _rt_scalable] or [0])
if _rt_wells_seen != 3:
    raise RuntimeError(f"runtime gate requires exactly 3 public test wells, got {_rt_wells_seen}")
_rt_t_well_3 = sum(x["seconds"] for x in _rt_scalable)
_rt_c = _rt_t_well_3 / 3.0
_rt_F = _rt_total - _rt_t_well_3
if _rt_F < 0:
    raise RuntimeError(f"invalid overlapping runtime timers: F={_rt_F}")
_rt_T200 = _rt_F + 200.0 * _rt_c
_rt_safety = 9.0 * 3600.0 / _rt_T200
_rt_anchor_name = "jinzhouli/rogii-public-6-451-control-notebook-20260725@v1"
_rt_anchor_3well_seconds = 809.406
_rt_anchor_ratio = _rt_total / _rt_anchor_3well_seconds
_rt_sub_path = _RtPath("/kaggle/working/submission.csv")
_rt_sha = _rt_hashlib.sha256(_rt_sub_path.read_bytes()).hexdigest()
_rt_report = {
    "measurement_scope": "single private run, 3 public sample wells",
    "T_total_3_seconds": _rt_total,
    "T_well_3_seconds": _rt_t_well_3,
    "F_seconds": _rt_F,
    "c_seconds_per_well": _rt_c,
    "T_200_seconds": _rt_T200,
    "T_200_hours": _rt_T200 / 3600.0,
    "safety_factor_9h_over_T200": _rt_safety,
    "gate_under_9h": _rt_T200 < 9.0 * 3600.0,
    "runtime_anchor": {
        "name": _rt_anchor_name,
        "three_well_seconds": _rt_anchor_3well_seconds,
        "hidden_run_result": "COMPLETE, self-tested score 6.566",
        "hidden_runtime_hours_approx": 6.6,
        "current_over_anchor_three_well_ratio": _rt_anchor_ratio,
    },
    "submission_sha256": _rt_sha,
    "per_well_loop_events": _RT_EVENTS,
    "disabled_or_unused_per_well_reports": _RT_DISABLED_OR_UNUSED,
}
_RtPath("/kaggle/working/runtime_extrapolation.json").write_text(
    _rt_json.dumps(_rt_report, indent=2, sort_keys=True) + "\\n"
)
print("RUNTIME_EXTRAPOLATION", _rt_json.dumps(_rt_report, sort_keys=True), flush=True)
if _rt_sha != "3aa70259ad4c4064783c42893d94d3cbc82c1c1a07597edd480c51f647ab1d01":
    raise RuntimeError(f"submission SHA mismatch: {_rt_sha}")
if not _rt_report["gate_under_9h"]:
    raise RuntimeError("runtime extrapolation gate failed")
print("A1_PRIVATE_ACCEPTANCE_COMPLETE", flush=True)
'''
    summary_cell = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {"tags": ["our-private-runtime-instrumentation"]},
        "outputs": [],
        "source": summary.splitlines(keepends=True),
    }
    cells.append(summary_cell)

    nb.setdefault("metadata", {})["our_change"] = {
        "purpose": "private execution acceptance with non-overlapping runtime extrapolation",
        "prediction_logic_changed": False,
        "base_notebook_sha256": hashlib.sha256(SRC.read_bytes()).hexdigest(),
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(nb, ensure_ascii=False, indent=1) + "\n")
    metadata = json.loads((SRC_DIR / "kernel-metadata.json").read_text())
    metadata["id"] = "jinzhouli/rogii-v41-devisualized-dynq0261-private-timed"
    metadata["title"] = "ROGII V41 devisualized DYNQ0261 private timed"
    metadata["code_file"] = OUT.name
    (OUT_DIR / "kernel-metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(OUT)


if __name__ == "__main__":
    main()
