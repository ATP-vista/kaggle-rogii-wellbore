#!/usr/bin/env python3
"""Materialize Round 13's three frozen shifts and two exact-BYOD reruns."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
ROUND_ROOT = ROOT / "docs" / "control_runs" / "2026-08-04"

SHIFT_DIR = (
    ROOT
    / "docs"
    / "control_runs"
    / "2026-07-31"
    / "global_shift_neg055"
    / "draw_1"
    / "kernel_upload_v1"
)
SHIFT_NOTEBOOK = SHIFT_DIR / "rogii-global-shift-neg055-draw-1-20260731.ipynb"
SHIFT_METADATA = SHIFT_DIR / "kernel-metadata.json"
EXPECTED_SHIFT_SHA256 = (
    "64d8015f1544399a713af3e825a5ab66cf7d2f15f26f394c2c687669d8b6d976"
)
EXPECTED_SHIFT_CELLS = 59
EXPECTED_SHIFT_CODE_CELLS = 46

CONTROL_DIR = (
    ROOT
    / "docs"
    / "control_runs"
    / "2026-07-28"
    / "jinzhouli__rogii-arnav-control-byod-pin-20260728a"
    / "kernel_upload_v1"
)
CONTROL_NOTEBOOK = CONTROL_DIR / "rogii-public-6-451-base.ipynb"
CONTROL_METADATA = CONTROL_DIR / "kernel-metadata.json"
CONTROL_REF = "jinzhouli/rogii-arnav-control-byod-pin-20260728a"
CONTROL_VERSION = 1
CONTROL_SCRIPT_VERSION_ID = 338352660
EXPECTED_CONTROL_SHA256 = (
    "d3f8258e24effe67d29c5ea79b97ef6a981fda04c2e67cd33fd711d06688cb90"
)
EXPECTED_CONTROL_CELLS = 58
EXPECTED_CONTROL_CODE_CELLS = 45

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


def validate_notebook(
    path: Path,
    *,
    expected_sha256: str,
    expected_cells: int,
    expected_code_cells: int,
) -> dict[str, Any]:
    raw = path.read_bytes()
    if sha256_bytes(raw) != expected_sha256:
        raise RuntimeError(f"frozen notebook SHA drift: {path}")
    notebook = json.loads(raw)
    cells = notebook.get("cells", [])
    code_cells = [cell for cell in cells if cell.get("cell_type") == "code"]
    if len(cells) != expected_cells:
        raise RuntimeError(f"cell-count drift: {path}")
    if len(code_cells) != expected_code_cells:
        raise RuntimeError(f"code-cell-count drift: {path}")
    return notebook


def materialize_shifts() -> None:
    notebook = validate_notebook(
        SHIFT_NOTEBOOK,
        expected_sha256=EXPECTED_SHIFT_SHA256,
        expected_cells=EXPECTED_SHIFT_CELLS,
        expected_code_cells=EXPECTED_SHIFT_CODE_CELLS,
    )
    final_source = source_text(notebook["cells"][-1])
    required_fragments = (
        "_r9_shift_ft = -0.55",
        '_r9_out["tvt"] = _r9_base_tvt + _r9_shift_ft',
        "_r9_np.allclose(",
        "round9_global_shift_runtime_manifest.json",
    )
    missing = [fragment for fragment in required_fragments if fragment not in final_source]
    if missing:
        raise RuntimeError(f"frozen shift carrier missing {missing}")

    notebook_bytes = SHIFT_NOTEBOOK.read_bytes()
    canonical_metadata = json.loads(SHIFT_METADATA.read_text(encoding="utf-8"))
    canonical_fidelity = {
        field: canonical_metadata.get(field) for field in METADATA_FIELDS
    }

    for draw in range(1, 4):
        draw_dir = ROUND_ROOT / "shift_draws" / f"draw_{draw}"
        upload_dir = draw_dir / "kernel_upload_v1"
        upload_dir.mkdir(parents=True, exist_ok=True)
        slug = f"rogii-round13-neg055-draw-{draw}-20260804"
        title = f"ROGII round13 neg055 draw {draw} 20260804"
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
            raise RuntimeError(f"shift draw {draw}: metadata fidelity drift {fidelity}")
        if notebook_path.read_bytes() != notebook_bytes:
            raise RuntimeError(f"shift draw {draw}: notebook bytes drift")

        manifest = {
            "round": 13,
            "draw_within_arm": draw,
            "arm": "global_shift_a=-0.55",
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
            "canonical_carrier": str(SHIFT_NOTEBOOK.relative_to(ROOT)),
            "canonical_notebook_sha256": EXPECTED_SHIFT_SHA256,
            "notebook": str(notebook_path.relative_to(ROOT)),
            "notebook_sha256": sha256(notebook_path),
            "metadata": str(metadata_path.relative_to(ROOT)),
            "metadata_sha256": sha256(metadata_path),
            "notebook_bytes_equal_to_canonical": True,
            "metadata_fidelity": fidelity,
            "changed_metadata_fields": ["id", "title", "code_file"],
            "confidence": ">0.999",
            "falsifier": (
                "Notebook bytes differ from the frozen cloud-audited shift "
                "carrier, a fidelity field differs, or Kaggle does not create "
                "a distinct private V1/scriptVersionId."
            ),
        }
        write_json(draw_dir / "build-manifest.json", manifest)
        print(json.dumps(manifest, sort_keys=True))


def materialize_controls() -> None:
    validate_notebook(
        CONTROL_NOTEBOOK,
        expected_sha256=EXPECTED_CONTROL_SHA256,
        expected_cells=EXPECTED_CONTROL_CELLS,
        expected_code_cells=EXPECTED_CONTROL_CODE_CELLS,
    )
    metadata = json.loads(CONTROL_METADATA.read_text(encoding="utf-8"))
    if metadata.get("id") != CONTROL_REF:
        raise RuntimeError("exact-BYOD control ref drift")
    fidelity = {field: field in metadata for field in METADATA_FIELDS}
    if not all(fidelity.values()):
        raise RuntimeError(f"control metadata missing fidelity fields: {fidelity}")

    for draw in range(1, 3):
        draw_dir = ROUND_ROOT / "control_draws" / f"draw_{draw}"
        manifest = {
            "round": 13,
            "draw_within_arm": draw,
            "arm": "exact-BYOD_control_unchanged",
            "a": 0.0,
            "independent_hidden_rerun_on_submission": True,
            "reuses_same_immutable_authoring_version": True,
            "kernel_ref": CONTROL_REF,
            "kernel_version": CONTROL_VERSION,
            "script_version_id": CONTROL_SCRIPT_VERSION_ID,
            "authoring_status": "COMPLETE",
            "pushed": False,
            "submitted": False,
            "submission_id": None,
            "public_score": None,
            "private_score": None,
            "canonical_carrier": str(CONTROL_NOTEBOOK.relative_to(ROOT)),
            "canonical_notebook_sha256": EXPECTED_CONTROL_SHA256,
            "notebook_sha256": sha256(CONTROL_NOTEBOOK),
            "metadata": str(CONTROL_METADATA.relative_to(ROOT)),
            "metadata_sha256": sha256(CONTROL_METADATA),
            "source_cells_unchanged": True,
            "metadata_fidelity_fields_present": fidelity,
            "changed_metadata_fields": [],
            "confidence": ">0.999",
            "falsifier": (
                "The immutable exact-BYOD V1 source/metadata differs from the "
                "archived control or Kaggle does not register a distinct "
                "competition submission ID for this rerun."
            ),
        }
        write_json(draw_dir / "build-manifest.json", manifest)
        print(json.dumps(manifest, sort_keys=True))


def main() -> None:
    materialize_shifts()
    materialize_controls()


if __name__ == "__main__":
    main()
