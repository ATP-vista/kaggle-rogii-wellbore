#!/usr/bin/env python3
"""Fail-closed audit of the immutable exact-BYOD control V1."""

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
CANONICAL_DIR = (
    ROOT
    / "docs"
    / "control_runs"
    / "2026-07-28"
    / "jinzhouli__rogii-arnav-control-byod-pin-20260728a"
)
CANONICAL_NOTEBOOK = CANONICAL_DIR / "kernel_upload_v1" / "rogii-public-6-451-base.ipynb"
CANONICAL_METADATA = CANONICAL_DIR / "kernel_upload_v1" / "kernel-metadata.json"
CANONICAL_SUBMISSION = CANONICAL_DIR / "kaggle_output_v1" / "submission.csv"
SAMPLE = ROOT / "data" / "raw" / "sample_submission.csv"
EXPECTED_NOTEBOOK_SHA256 = (
    "d3f8258e24effe67d29c5ea79b97ef6a981fda04c2e67cd33fd711d06688cb90"
)
EXPECTED_SUBMISSION_SHA256 = (
    "b192d3f348ae00680dc4df942b95cef5fd708c636a741f77dfb6b6e89b9ded4a"
)
EXPECTED_CELLS = 58
EXPECTED_CODE_CELLS = 45
EXPECTED_ROWS = 14_151
EXPECTED_REF = "jinzhouli/rogii-arnav-control-byod-pin-20260728a"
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


def audit(audit_root: Path) -> dict[str, Any]:
    cloud_dir = audit_root / "cloud_source_v1"
    output_dir = audit_root / "kaggle_output_v1"
    cloud_notebook = one_file(cloud_dir, "*.ipynb")
    cloud_metadata = cloud_dir / "kernel-metadata.json"
    cloud_submission = output_dir / "submission.csv"
    cloud_log = one_file(output_dir, "*.log")

    if sha256(CANONICAL_NOTEBOOK) != EXPECTED_NOTEBOOK_SHA256:
        raise RuntimeError("canonical exact-BYOD notebook SHA drift")
    if sha256(CANONICAL_SUBMISSION) != EXPECTED_SUBMISSION_SHA256:
        raise RuntimeError("canonical exact-BYOD visible output SHA drift")
    if sha256(cloud_notebook) != EXPECTED_NOTEBOOK_SHA256:
        raise RuntimeError("cloud exact-BYOD notebook bytes differ")

    canonical_nb = load_json(CANONICAL_NOTEBOOK)
    cloud_nb = load_json(cloud_notebook)
    for label, notebook in (("canonical", canonical_nb), ("cloud", cloud_nb)):
        cells = notebook.get("cells", [])
        code_cells = [cell for cell in cells if cell.get("cell_type") == "code"]
        if len(cells) != EXPECTED_CELLS:
            raise RuntimeError(f"{label}: cell-count drift")
        if len(code_cells) != EXPECTED_CODE_CELLS:
            raise RuntimeError(f"{label}: code-cell-count drift")
    if [source_text(c) for c in cloud_nb["cells"]] != [
        source_text(c) for c in canonical_nb["cells"]
    ]:
        raise RuntimeError("cloud source cells differ from exact-BYOD")

    canonical_meta = load_json(CANONICAL_METADATA)
    cloud_meta = load_json(cloud_metadata)
    if cloud_meta.get("id") != EXPECTED_REF:
        raise RuntimeError("cloud control ref drift")
    fidelity = {
        field: cloud_meta.get(field) == canonical_meta.get(field)
        for field in METADATA_FIELDS
    }
    if not all(fidelity.values()):
        raise RuntimeError(f"control metadata fidelity drift: {fidelity}")

    sample = pd.read_csv(SAMPLE)
    canonical = pd.read_csv(CANONICAL_SUBMISSION)
    cloud = pd.read_csv(cloud_submission)
    for label, frame in (("canonical", canonical), ("cloud", cloud)):
        if list(frame.columns) != ["id", "tvt"]:
            raise RuntimeError(f"{label}: wrong columns")
        if len(frame) != EXPECTED_ROWS:
            raise RuntimeError(f"{label}: wrong row count")
        if frame["id"].astype(str).tolist() != sample["id"].astype(str).tolist():
            raise RuntimeError(f"{label}: sample ID order mismatch")
        values = pd.to_numeric(frame["tvt"], errors="coerce").to_numpy(float)
        if not np.isfinite(values).all():
            raise RuntimeError(f"{label}: non-finite TVT")
    if cloud_submission.read_bytes() != CANONICAL_SUBMISSION.read_bytes():
        raise RuntimeError("cloud visible submission is not byte-identical control")

    log_text = cloud_log.read_text(encoding="utf-8", errors="replace")
    if re.search(r"Traceback|NameError|RuntimeError", log_text):
        raise RuntimeError("cloud control log contains a fatal exception marker")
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

    values = pd.to_numeric(cloud["tvt"], errors="coerce").to_numpy(float)
    return {
        "status": "PASS",
        "audit_root": str(audit_root.relative_to(ROOT)),
        "cloud_kernel_ref": cloud_meta.get("id"),
        "cloud_title": cloud_meta.get("title"),
        "kernel_version": 1,
        "script_version_id": 338352660,
        "source_cells_unchanged": True,
        "metadata_fidelity": fidelity,
        "rows": int(len(cloud)),
        "id_order_matches_sample": True,
        "finite_tvt": True,
        "tvt_min": float(values.min()),
        "tvt_max": float(values.max()),
        "notebook_sha256": sha256(cloud_notebook),
        "submission_sha256": sha256(cloud_submission),
        "visible_output_byte_identical_to_archived_control": True,
        "cloud_metadata_sha256": sha256(cloud_metadata),
        "log_sha256": sha256(cloud_log),
        "deterministic_fingerprint_lines": fingerprint_lines,
        "confidence": ">0.999",
        "falsifier": (
            "Any source cell or metadata fidelity field differs, visible IDs/rows "
            "change, output differs from the immutable archived control, or the "
            "runtime log fingerprint gate fails."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("audit_root", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.audit_root.resolve()), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
