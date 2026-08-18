#!/usr/bin/env python3
"""Fail-closed audit of the completed Round 10 S1 a=-0.55 cloud run."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = (
    ROOT
    / "docs"
    / "control_runs"
    / "2026-07-28"
    / "jinzhouli__rogii-arnav-control-byod-pin-20260728a"
    / "kernel_upload_v1"
)
SOURCE_NOTEBOOK = SOURCE_DIR / "rogii-public-6-451-base.ipynb"
SOURCE_METADATA = SOURCE_DIR / "kernel-metadata.json"
BUILT_DIR = (
    ROOT
    / "docs"
    / "control_runs"
    / "2026-08-01"
    / "shape_probe_shells"
    / "s1_md_ramp"
    / "kernel_upload_v1"
)
BUILT_NOTEBOOK = BUILT_DIR / "rogii-round10-s1-neg055-probe-20260801.ipynb"
BUILT_METADATA = BUILT_DIR / "kernel-metadata.json"
SAMPLE = ROOT / "data" / "raw" / "sample_submission.csv"
TEST_DIR = ROOT / "data" / "raw" / "test"
EXPECTED_SOURCE_SHA256 = (
    "d3f8258e24effe67d29c5ea79b97ef6a981fda04c2e67cd33fd711d06688cb90"
)
EXPECTED_SOURCE_CELLS = 58
EXPECTED_ROWS = 14_151
EXPECTED_A = -0.55
EXPECTED_C = 1.0
METADATA_FIELDS = (
    "docker_image",
    "enable_gpu",
    "dataset_sources",
    "kernel_sources",
)


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def one_file(directory: Path, pattern: str) -> Path:
    matches = sorted(directory.glob(pattern))
    if len(matches) != 1:
        raise RuntimeError(
            f"expected one {pattern} in {directory}, found {len(matches)}"
        )
    return matches[0]


def source_text(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def expected_s1_u(ids: pd.Series) -> np.ndarray:
    raw = np.empty(len(ids), dtype=float)
    id_text = ids.astype(str)
    wells = id_text.str.rsplit("_", n=1).str[0]
    row_indices = pd.to_numeric(
        id_text.str.rsplit("_", n=1).str[1], errors="raise"
    ).to_numpy(dtype=int)
    for well in wells.unique():
        mask = wells.to_numpy() == well
        path = TEST_DIR / f"{well}__horizontal_well.csv"
        frame = pd.read_csv(path, usecols=["MD", "TVT_input"])
        selected = frame.iloc[row_indices[mask]]
        md = pd.to_numeric(selected["MD"], errors="coerce").to_numpy(float)
        tvt_input = pd.to_numeric(
            selected["TVT_input"], errors="coerce"
        ).to_numpy(float)
        if len(md) != int(mask.sum()) or not np.isfinite(md).all():
            raise RuntimeError(f"{well}: selected MD rows or finite gate failed")
        if np.isfinite(tvt_input).any():
            raise RuntimeError(f"{well}: selected rows are not all evaluation rows")
        span = float(md.max() - md.min())
        if not np.isfinite(span) or span <= 0:
            raise RuntimeError(f"{well}: invalid MD span")
        raw[mask] = (md - float(md.min())) / span
    centered = raw - float(raw.mean())
    rms = float(np.sqrt(np.mean(centered**2)))
    if not np.isfinite(rms) or rms <= 0:
        raise RuntimeError("invalid global S1 RMS")
    return centered / rms


def audit(run_dir: Path) -> dict[str, Any]:
    output_dir = run_dir / "kaggle_output_v1"
    cloud_dir = run_dir / "cloud_source_v1"
    manifest_path = output_dir / "shape_probe_runtime_manifest.json"
    before_path = output_dir / "submission_before_s1_shape.csv"
    submission_path = output_dir / "submission.csv"
    log_path = one_file(output_dir, "*.log")
    cloud_notebook_path = one_file(cloud_dir, "*.ipynb")
    cloud_metadata_path = cloud_dir / "kernel-metadata.json"

    source_nb = load_json(SOURCE_NOTEBOOK)
    source_meta = load_json(SOURCE_METADATA)
    built_nb = load_json(BUILT_NOTEBOOK)
    built_meta = load_json(BUILT_METADATA)
    cloud_nb = load_json(cloud_notebook_path)
    cloud_meta = load_json(cloud_metadata_path)
    runtime = load_json(manifest_path)

    if sha256(SOURCE_NOTEBOOK) != EXPECTED_SOURCE_SHA256:
        raise RuntimeError("exact-BYOD source SHA drift")
    if len(source_nb["cells"]) != EXPECTED_SOURCE_CELLS:
        raise RuntimeError("exact-BYOD source cell count drift")
    if len(built_nb["cells"]) != EXPECTED_SOURCE_CELLS + 1:
        raise RuntimeError("local S1 carrier does not have one appended cell")
    if len(cloud_nb["cells"]) != EXPECTED_SOURCE_CELLS + 1:
        raise RuntimeError("cloud S1 carrier does not have one appended cell")

    source_sources = [source_text(cell) for cell in source_nb["cells"]]
    built_sources = [source_text(cell) for cell in built_nb["cells"]]
    cloud_sources = [source_text(cell) for cell in cloud_nb["cells"]]
    if built_sources[:EXPECTED_SOURCE_CELLS] != source_sources:
        raise RuntimeError("local carrier changes an exact-BYOD source cell")
    if cloud_sources != built_sources:
        raise RuntimeError("cloud source differs from the locally audited carrier")

    required_final_fragments = (
        "_s1_a = -0.55",
        "_s1_c = 1.0",
        "_s1_expected_delta = _s1_a + _s1_c * _s1_u",
        "rtol=0.0, atol=1e-12",
        "shape_probe_runtime_manifest.json",
    )
    missing_fragments = [
        item for item in required_final_fragments if item not in cloud_sources[-1]
    ]
    if missing_fragments:
        raise RuntimeError(f"cloud appended cell missing {missing_fragments}")

    metadata_equal = {
        field: (
            built_meta.get(field) == source_meta.get(field)
            and cloud_meta.get(field) == source_meta.get(field)
        )
        for field in METADATA_FIELDS
    }
    if not all(metadata_equal.values()):
        raise RuntimeError(f"cloud metadata fidelity drift: {metadata_equal}")

    sample = pd.read_csv(SAMPLE)
    before = pd.read_csv(before_path)
    after = pd.read_csv(submission_path)
    for label, frame in (("before", before), ("after", after)):
        if list(frame.columns) != ["id", "tvt"]:
            raise RuntimeError(f"{label}: wrong columns")
        if len(frame) != EXPECTED_ROWS:
            raise RuntimeError(f"{label}: wrong row count")
        if frame["id"].astype(str).tolist() != sample["id"].astype(str).tolist():
            raise RuntimeError(f"{label}: sample id order mismatch")
        values = pd.to_numeric(frame["tvt"], errors="coerce").to_numpy(float)
        if not np.isfinite(values).all():
            raise RuntimeError(f"{label}: non-finite TVT")

    base = pd.to_numeric(before["tvt"], errors="coerce").to_numpy(float)
    out = pd.to_numeric(after["tvt"], errors="coerce").to_numpy(float)
    delta = out - base
    u = expected_s1_u(after["id"])
    expected_delta = EXPECTED_A + EXPECTED_C * u
    max_abs_error = float(np.max(np.abs(delta - expected_delta)))
    if not np.allclose(delta, expected_delta, rtol=0.0, atol=1e-9):
        raise RuntimeError(f"cloud CSV S1 delta mismatch: max error {max_abs_error}")

    expected_runtime = {
        "status": "ok",
        "shape": "S1_md_ramp",
        "a": EXPECTED_A,
        "c": EXPECTED_C,
        "operation_order": "base_unshifted + a + c*u",
        "rows": EXPECTED_ROWS,
        "applied_rows": EXPECTED_ROWS,
        "changed_rows": EXPECTED_ROWS,
        "combined_allclose_atol": 1e-12,
    }
    for key, expected in expected_runtime.items():
        if runtime.get(key) != expected:
            raise RuntimeError(
                f"runtime manifest {key}={runtime.get(key)!r}, expected {expected!r}"
            )
    for key, expected in (
        ("mean_u", 0.0),
        ("rms_u", 1.0),
        ("shape_delta_rms_ft", 1.0),
        ("mean_output_delta_ft", EXPECTED_A),
    ):
        if abs(float(runtime[key]) - expected) >= 1e-9:
            raise RuntimeError(f"runtime manifest {key} gate failed")
    if runtime.get("truth_columns_read") != []:
        raise RuntimeError("runtime manifest reports truth-column access")
    if float(runtime["elapsed_seconds"]) >= 120.0:
        raise RuntimeError("postprocessor exceeded 120-second gate")

    log_text = log_path.read_text(encoding="utf-8", errors="replace")
    if re.search(r"Traceback|NameError|RuntimeError", log_text):
        raise RuntimeError("cloud log contains a fatal exception marker")
    fingerprint_lines = [
        line.strip()
        for line in log_text.splitlines()
        if re.search(
            r"(Fold [0-4].*(RMSE|root_mean_squared_error)|"
            r"Overall (RMSE|root_mean_squared_error)|"
            r"Loaded (lightgbm|catboost).+RMSE)",
            line,
            flags=re.IGNORECASE,
        )
    ]
    if len(fingerprint_lines) < 11:
        raise RuntimeError(
            f"insufficient deterministic fingerprint lines: {len(fingerprint_lines)}"
        )

    return {
        "status": "PASS",
        "run_dir": str(run_dir.relative_to(ROOT)),
        "cloud_kernel_ref": cloud_meta.get("id"),
        "cloud_title": cloud_meta.get("title"),
        "source_cells_unchanged": True,
        "cloud_source_equals_local_carrier": True,
        "metadata_fidelity": metadata_equal,
        "rows": int(len(after)),
        "applied_rows": int(runtime["applied_rows"]),
        "changed_rows": int(runtime["changed_rows"]),
        "mean_u": float(runtime["mean_u"]),
        "rms_u": float(runtime["rms_u"]),
        "shape_delta_rms_ft": float(runtime["shape_delta_rms_ft"]),
        "mean_output_delta_ft": float(runtime["mean_output_delta_ft"]),
        "csv_delta_max_abs_error_ft": max_abs_error,
        "runtime_combined_allclose_atol": float(
            runtime["combined_allclose_atol"]
        ),
        "postprocessor_elapsed_seconds": float(runtime["elapsed_seconds"]),
        "submission_sha256": sha256(submission_path),
        "before_sha256": sha256(before_path),
        "cloud_notebook_sha256": sha256(cloud_notebook_path),
        "cloud_metadata_sha256": sha256(cloud_metadata_path),
        "log_sha256": sha256(log_path),
        "deterministic_fingerprint_lines": fingerprint_lines,
        "confidence": ">0.999",
        "falsifier": (
            "Any exact source cell or fidelity field differs, output IDs/rows "
            "change, reconstructed S1 differs, or a runtime/log gate fails."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rendered = json.dumps(
        audit(args.run_dir.resolve()), indent=2, sort_keys=True
    ) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
