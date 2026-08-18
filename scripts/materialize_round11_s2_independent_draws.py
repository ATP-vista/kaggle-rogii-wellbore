#!/usr/bin/env python3
"""Materialize three independent, code-identical Round 11 S2 carriers."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CANONICAL_DIR = (
    ROOT
    / "docs"
    / "control_runs"
    / "2026-08-01"
    / "shape_probe_shells"
    / "s2_bend_shrink"
    / "kernel_upload_v1"
)
CANONICAL_NOTEBOOK = (
    CANONICAL_DIR / "rogii-round10-s2-neg055-shell-20260801.ipynb"
)
CANONICAL_METADATA = CANONICAL_DIR / "kernel-metadata.json"
OUTPUT_ROOT = (
    ROOT
    / "docs"
    / "control_runs"
    / "2026-08-02"
    / "shape_probe_shells"
    / "s2_bend_shrink"
)
METADATA_FIELDS = (
    "docker_image",
    "enable_gpu",
    "dataset_sources",
    "kernel_sources",
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def main() -> None:
    notebook_bytes = CANONICAL_NOTEBOOK.read_bytes()
    canonical_metadata = json.loads(CANONICAL_METADATA.read_text(encoding="utf-8"))
    canonical_notebook_sha = sha256(CANONICAL_NOTEBOOK)

    for draw in (1, 2, 3):
        draw_dir = OUTPUT_ROOT / f"draw_{draw}"
        upload_dir = draw_dir / "kernel_upload_v1"
        upload_dir.mkdir(parents=True, exist_ok=True)
        slug = f"rogii-round11-s2-neg055-draw-{draw}-20260802"
        title = f"ROGII round11 S2 neg055 draw {draw} 20260802"
        notebook_name = f"{slug}.ipynb"
        notebook_path = upload_dir / notebook_name
        notebook_path.write_bytes(notebook_bytes)

        metadata = dict(canonical_metadata)
        metadata.update(
            {
                "id": f"jinzhouli/{slug}",
                "title": title,
                "code_file": notebook_name,
                "is_private": True,
            }
        )
        metadata_path = upload_dir / "kernel-metadata.json"
        write_json(metadata_path, metadata)

        fidelity = {
            field: metadata.get(field) == canonical_metadata.get(field)
            for field in METADATA_FIELDS
        }
        if not all(fidelity.values()):
            raise RuntimeError(f"draw {draw}: metadata fidelity drift {fidelity}")
        if notebook_path.read_bytes() != notebook_bytes:
            raise RuntimeError(f"draw {draw}: notebook bytes drift")

        manifest = {
            "round": 11,
            "draw": draw,
            "arm": "S2_bend_shrink_on_a=-0.55",
            "a": -0.55,
            "c": 1.0,
            "independent_kernel_ref": metadata["id"],
            "kernel_version": None,
            "script_version_id": None,
            "pushed": False,
            "submitted": False,
            "submission_id": None,
            "public_score": None,
            "canonical_carrier": str(CANONICAL_NOTEBOOK.relative_to(ROOT)),
            "canonical_notebook_sha256": canonical_notebook_sha,
            "notebook": str(notebook_path.relative_to(ROOT)),
            "notebook_sha256": sha256(notebook_path),
            "metadata": str(metadata_path.relative_to(ROOT)),
            "metadata_sha256": sha256(metadata_path),
            "notebook_bytes_equal_to_canonical": True,
            "metadata_fidelity": fidelity,
            "confidence": ">0.999",
            "falsifier": (
                "Notebook bytes differ from the frozen Round 10 S2 carrier, "
                "a fidelity field differs, or Kaggle does not create a distinct "
                "private V1/scriptVersionId."
            ),
        }
        write_json(draw_dir / "build-manifest.json", manifest)
        print(json.dumps(manifest, sort_keys=True))


if __name__ == "__main__":
    main()
