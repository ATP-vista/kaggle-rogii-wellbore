#!/usr/bin/env python3
"""Build PF-R1 V3 with an input-mount readiness guard only."""

from __future__ import annotations

import ast
import difflib
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUN_ROOT = (
    ROOT
    / "docs/control_runs/2026-07-29/round5_best_of_n_dev593"
    / "private_pf_replays/run1"
)
SOURCE_DIR = RUN_ROOT / "kernel_upload_v1"
OUT_DIR = RUN_ROOT / "kernel_upload_v3"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def cell_source(cell: dict) -> str:
    source = cell.get("source", [])
    return "".join(source) if isinstance(source, list) else str(source)


def code_text(notebook: dict) -> str:
    return "\n\n".join(
        cell_source(cell)
        for cell in notebook["cells"]
        if cell.get("cell_type") == "code"
    )


def main() -> None:
    source_metadata = json.loads((SOURCE_DIR / "kernel-metadata.json").read_text())
    source_path = SOURCE_DIR / source_metadata["code_file"]
    notebook = json.loads(source_path.read_text(encoding="utf-8"))
    original_code = code_text(notebook)

    hits = [
        cell
        for cell in notebook["cells"]
        if "our-round5-c1-replay" in cell.get("metadata", {}).get("tags", [])
    ]
    if len(hits) != 1:
        raise RuntimeError(f"expected one replay cell, found {len(hits)}")
    replay = cell_source(hits[0])
    marker = "_round5_started = time.time()\n_round5_wells = sorted(DEV_WELLS)\n"
    if replay.count(marker) != 1:
        raise RuntimeError("could not locate PF replay start marker")
    readiness = """# OUR ROUND5 C1 RETRY CHANGE: wait for the competition mount to be complete.
_round5_wells = sorted(DEV_WELLS)
_round5_missing = []
for _round5_mount_attempt in range(13):
    _round5_missing = [
        well
        for well in _round5_wells
        if not (TRAIN_DIR / f"{well}__horizontal_well.csv").is_file()
        or not (TRAIN_DIR / f"{well}__typewell.csv").is_file()
    ]
    if not _round5_missing:
        break
    print(
        "ROUND5_C1_INPUT_MOUNT_WAIT",
        {"attempt": _round5_mount_attempt + 1, "missing_wells": len(_round5_missing)},
        flush=True,
    )
    if _round5_mount_attempt < 12:
        time.sleep(10)
if _round5_missing:
    raise RuntimeError(
        f"competition input mount incomplete after retries: {len(_round5_missing)} wells"
    )
print("ROUND5_C1_INPUT_MOUNT_READY", {"wells": len(_round5_wells)}, flush=True)
_round5_started = time.time()
"""
    replay = replay.replace(marker, readiness, 1)
    hits[0]["source"] = replay.splitlines(keepends=True)
    ast.parse(replay, filename="pf_r1_v3_replay")
    notebook.setdefault("metadata", {})["our_round5_c1_retry"] = {
        "version": 3,
        "reason": "two prior runs saw different missing train files during initial mount",
        "change": "read-only bounded 593-well input readiness guard before unchanged PF replay",
        "prediction_math_changed": False,
        "competition_submit_authorized": False,
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    output_name = "rogii-round5-c1-pf-dev593-r1-20260729-v3.ipynb"
    output_path = OUT_DIR / output_name
    output_path.write_text(
        json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    metadata = dict(source_metadata)
    metadata["code_file"] = output_name
    (OUT_DIR / "kernel-metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
    )
    diff = "".join(
        difflib.unified_diff(
            original_code.splitlines(keepends=True),
            code_text(notebook).splitlines(keepends=True),
            fromfile=str(source_path.relative_to(ROOT)),
            tofile=str(output_path.relative_to(ROOT)),
        )
    )
    diff_path = RUN_ROOT / "pf_r1_v3_code.diff"
    diff_path.write_text(diff, encoding="utf-8")
    manifest = {
        "slug": metadata["id"],
        "source_notebook": str(source_path.relative_to(ROOT)),
        "source_notebook_sha256": sha256(source_path.read_bytes()),
        "source_code_sha256": sha256(original_code.encode()),
        "notebook": str(output_path.relative_to(ROOT)),
        "notebook_sha256": sha256(output_path.read_bytes()),
        "code_sha256": sha256(code_text(notebook).encode()),
        "diff": str(diff_path.relative_to(ROOT)),
        "diff_sha256": sha256(diff_path.read_bytes()),
        "metadata_fidelity": {
            key: metadata.get(key)
            for key in ["docker_image", "enable_gpu", "dataset_sources", "kernel_sources"]
        },
        "change": "bounded read-only input mount readiness guard only",
        "prediction_math_changed": False,
        "c_lockbox_access": "none",
        "competition_submit_authorized": False,
    }
    (RUN_ROOT / "build-manifest-v3.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
