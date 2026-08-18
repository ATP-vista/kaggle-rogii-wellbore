#!/usr/bin/env python3
"""Materialize five independent, code-identical Round 12 a=-0.55 carriers."""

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
    / "2026-07-31"
    / "global_shift_neg055"
    / "draw_1"
    / "kernel_upload_v1"
)
CANONICAL_NOTEBOOK = (
    CANONICAL_DIR / "rogii-global-shift-neg055-draw-1-20260731.ipynb"
)
CANONICAL_METADATA = CANONICAL_DIR / "kernel-metadata.json"
OUTPUT_ROOT = (
    ROOT
    / "docs"
    / "control_runs"
    / "2026-08-03"
    / "neg055_draws"
)
EXPECTED_NOTEBOOK_SHA256 = (
    "64d8015f1544399a713af3e825a5ab66cf7d2f15f26f394c2c687669d8b6d976"
)
EXPECTED_CELLS = 59
EXPECTED_CODE_CELLS = 46
METADATA_FIELDS = (
    "docker_image",
    "enable_gpu",
    "dataset_sources",
    "kernel_sources",
)


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def source_text(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def main() -> None:
    notebook_bytes = CANONICAL_NOTEBOOK.read_bytes()
    if sha256_bytes(notebook_bytes) != EXPECTED_NOTEBOOK_SHA256:
        raise RuntimeError("frozen Round 9 a=-0.55 carrier SHA drift")

    notebook = json.loads(notebook_bytes)
    if len(notebook["cells"]) != EXPECTED_CELLS:
        raise RuntimeError("frozen Round 9 carrier cell-count drift")
    code_cells = [cell for cell in notebook["cells"] if cell.get("cell_type") == "code"]
    if len(code_cells) != EXPECTED_CODE_CELLS:
        raise RuntimeError("frozen Round 9 carrier code-cell-count drift")
    final_source = source_text(notebook["cells"][-1])
    required_fragments = (
        "_r9_shift_ft = -0.55",
        '_r9_out["tvt"] = _r9_base_tvt + _r9_shift_ft',
        "_r9_np.allclose(",
        "round9_global_shift_runtime_manifest.json",
    )
    missing = [fragment for fragment in required_fragments if fragment not in final_source]
    if missing:
        raise RuntimeError(f"frozen Round 9 carrier missing {missing}")

    canonical_metadata = json.loads(CANONICAL_METADATA.read_text(encoding="utf-8"))
    canonical_fidelity = {
        field: canonical_metadata.get(field) for field in METADATA_FIELDS
    }

    for draw in range(1, 6):
        draw_dir = OUTPUT_ROOT / f"draw_{draw}"
        upload_dir = draw_dir / "kernel_upload_v1"
        upload_dir.mkdir(parents=True, exist_ok=True)
        slug = f"rogii-round12-neg055-draw-{draw}-20260803"
        title = f"ROGII round12 neg055 draw {draw} 20260803"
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
            field: metadata.get(field) == canonical_fidelity[field]
            for field in METADATA_FIELDS
        }
        if not all(fidelity.values()):
            raise RuntimeError(f"draw {draw}: metadata fidelity drift {fidelity}")
        if notebook_path.read_bytes() != notebook_bytes:
            raise RuntimeError(f"draw {draw}: notebook bytes drift")

        manifest = {
            "round": 12,
            "draw": draw,
            "arm": "global_shift_a=-0.55_exploitation",
            "a": -0.55,
            "c1": 0.0,
            "c2": 0.0,
            "independent_kernel_ref": metadata["id"],
            "kernel_version": None,
            "script_version_id": None,
            "authoring_status": None,
            "pushed": False,
            "submitted": False,
            "submission_id": None,
            "public_score": None,
            "private_score": None,
            "canonical_carrier": str(CANONICAL_NOTEBOOK.relative_to(ROOT)),
            "canonical_notebook_sha256": EXPECTED_NOTEBOOK_SHA256,
            "notebook": str(notebook_path.relative_to(ROOT)),
            "notebook_sha256": sha256(notebook_path),
            "metadata": str(metadata_path.relative_to(ROOT)),
            "metadata_sha256": sha256(metadata_path),
            "notebook_bytes_equal_to_canonical": True,
            "metadata_fidelity": fidelity,
            "changed_metadata_fields": ["id", "title", "code_file"],
            "confidence": ">0.999",
            "falsifier": (
                "Notebook bytes differ from the frozen cloud-audited Round 9 "
                "a=-0.55 carrier, a fidelity field differs, or Kaggle does not "
                "create a distinct private V1/scriptVersionId."
            ),
        }
        write_json(draw_dir / "build-manifest.json", manifest)
        print(json.dumps(manifest, sort_keys=True))


if __name__ == "__main__":
    main()
