#!/usr/bin/env python3
"""Fail-closed audit of a completed Round 9 global-shift cloud run."""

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
SAMPLE = ROOT / "data" / "raw" / "sample_submission.csv"
EXPECTED_SOURCE_SHA256 = (
    "d3f8258e24effe67d29c5ea79b97ef6a981fda04c2e67cd33fd711d06688cb90"
)
EXPECTED_SOURCE_CELLS = 58
EXPECTED_SHIFT = -0.55
EXPECTED_ROWS = 14_151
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


def audit(draw_dir: Path) -> dict[str, Any]:
    output_dir = draw_dir / "kaggle_output_v1"
    cloud_dir = draw_dir / "cloud_source_v1"
    manifest_path = output_dir / "round9_global_shift_runtime_manifest.json"
    before_path = output_dir / "submission_before_round9_global_shift.csv"
    submission_path = output_dir / "submission.csv"
    log_path = one_file(output_dir, "*.log")
    cloud_notebook_path = one_file(cloud_dir, "*.ipynb")
    cloud_metadata_path = cloud_dir / "kernel-metadata.json"

    source_nb = load_json(SOURCE_NOTEBOOK)
    source_meta = load_json(SOURCE_METADATA)
    cloud_nb = load_json(cloud_notebook_path)
    cloud_meta = load_json(cloud_metadata_path)
    runtime = load_json(manifest_path)

    if sha256(SOURCE_NOTEBOOK) != EXPECTED_SOURCE_SHA256:
        raise RuntimeError("exact-BYOD source SHA drift")
    if len(source_nb["cells"]) != EXPECTED_SOURCE_CELLS:
        raise RuntimeError("exact-BYOD source cell count drift")
    if len(cloud_nb["cells"]) != EXPECTED_SOURCE_CELLS + 1:
        raise RuntimeError("cloud notebook does not have exactly one appended cell")
    source_sources = [source_text(cell) for cell in source_nb["cells"]]
    cloud_sources = [source_text(cell) for cell in cloud_nb["cells"]]
    if cloud_sources[:EXPECTED_SOURCE_CELLS] != source_sources:
        raise RuntimeError("a cloud source cell differs from exact-BYOD")
    final_source = cloud_sources[-1]
    required_final_fragments = (
        "_r9_shift_ft = -0.55",
        '_r9_out["tvt"] = _r9_base_tvt + _r9_shift_ft',
        "_r9_np.allclose(",
        "round9_global_shift_runtime_manifest.json",
    )
    missing_fragments = [
        item for item in required_final_fragments if item not in final_source
    ]
    if missing_fragments:
        raise RuntimeError(f"cloud final cell missing {missing_fragments}")

    metadata_equal = {
        field: cloud_meta.get(field) == source_meta.get(field)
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
    delta = (
        pd.to_numeric(after["tvt"], errors="coerce").to_numpy(float)
        - pd.to_numeric(before["tvt"], errors="coerce").to_numpy(float)
    )
    if not np.allclose(delta, EXPECTED_SHIFT, rtol=0.0, atol=1e-9):
        raise RuntimeError("cloud output is not an all-row -0.55 shift")

    expected_runtime = {
        "status": "ok",
        "global_shift_ft": EXPECTED_SHIFT,
        "rows": EXPECTED_ROWS,
        "applied_rows": EXPECTED_ROWS,
        "changed_rows": EXPECTED_ROWS,
    }
    for key, expected in expected_runtime.items():
        if runtime.get(key) != expected:
            raise RuntimeError(
                f"runtime manifest {key}={runtime.get(key)!r}, expected {expected!r}"
            )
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
            f"insufficient deterministic fingerprint lines: "
            f"{len(fingerprint_lines)}"
        )

    return {
        "status": "PASS",
        "draw_dir": str(draw_dir.relative_to(ROOT)),
        "cloud_kernel_ref": cloud_meta.get("id"),
        "cloud_title": cloud_meta.get("title"),
        "source_cells_unchanged": True,
        "metadata_fidelity": metadata_equal,
        "rows": int(len(after)),
        "applied_rows": int(runtime["applied_rows"]),
        "changed_rows": int(runtime["changed_rows"]),
        "min_delta_ft": float(delta.min()),
        "max_delta_ft": float(delta.max()),
        "delta_rms_ft": float(np.sqrt(np.mean(delta**2))),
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
            "change, delta is not -0.55 on every row, or the runtime/log gate fails."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("draw_dir", type=Path)
    args = parser.parse_args()
    draw_dir = args.draw_dir.resolve()
    print(json.dumps(audit(draw_dir), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
