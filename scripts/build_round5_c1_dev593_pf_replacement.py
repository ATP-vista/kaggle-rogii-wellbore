#!/usr/bin/env python3
"""Build a byte-identical PF-R7 replacement for the broken PF-R1 slug."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PF_ROOT = (
    ROOT
    / "docs/control_runs/2026-07-29/round5_best_of_n_dev593/private_pf_replays"
)
SOURCE_DIR = PF_ROOT / "run2/kernel_upload_v1"
OUT_DIR = PF_ROOT / "run7/kernel_upload_v1"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def code_text(notebook: dict) -> str:
    return "\n\n".join(
        "".join(cell.get("source", []))
        for cell in notebook["cells"]
        if cell.get("cell_type") == "code"
    )


def main() -> None:
    source_metadata = json.loads((SOURCE_DIR / "kernel-metadata.json").read_text())
    source_notebook_path = SOURCE_DIR / source_metadata["code_file"]
    notebook = json.loads(source_notebook_path.read_text(encoding="utf-8"))
    source_code_sha = sha256(code_text(notebook).encode())

    slug_tail = "rogii-round5-c1-pf-dev593-r7-20260729"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    notebook_path = OUT_DIR / f"{slug_tail}.ipynb"
    notebook_path.write_text(
        json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    metadata = dict(source_metadata)
    metadata.update(
        {
            "id": f"jinzhouli/{slug_tail}",
            "title": slug_tail,
            "code_file": notebook_path.name,
        }
    )
    (OUT_DIR / "kernel-metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
    )
    output_notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    output_code_sha = sha256(code_text(output_notebook).encode())
    if output_code_sha != source_code_sha:
        raise RuntimeError("replacement code differs from successful PF-R2 source")
    manifest = {
        "run": 7,
        "replaces": "PF-R1 after three input-mount failures",
        "slug": metadata["id"],
        "source_notebook": str(source_notebook_path.relative_to(ROOT)),
        "source_notebook_sha256": sha256(source_notebook_path.read_bytes()),
        "notebook": str(notebook_path.relative_to(ROOT)),
        "notebook_sha256": sha256(notebook_path.read_bytes()),
        "code_sha256": output_code_sha,
        "code_identical_to_successful_pf_r2": True,
        "metadata_fidelity": {
            key: metadata.get(key)
            for key in ["docker_image", "enable_gpu", "dataset_sources", "kernel_sources"]
        },
        "c_lockbox_access": "none",
        "competition_submit_authorized": False,
    }
    (PF_ROOT / "run7/build-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
