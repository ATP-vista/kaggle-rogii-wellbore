#!/usr/bin/env python3
"""Build the review-base V41 candidate with only the output-neutral gold loop removed."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (
    ROOT
    / "docs/control_runs/2026-07-27/v41_devisualized_dynq0261_review"
    / "kernel_upload_v1/rogii-v41-devisualized-dynq0261-review.ipynb"
)
OUT = ROOT / "docs/control_runs/2026-07-28/v41_runtime_cut_minimal_review"
UPLOAD = OUT / "kernel_upload_review"
DOCKER = (
    "gcr.io/kaggle-images/python@sha256:"
    "dafd4ce5668bbf1ad422e4c109e0f18c9623c3a7c7f48b0235f13142755c40b9"
)
DATASETS = [
    "phongnguyn23021656/koolbox-offline",
    "nina2025/rogii-03",
    "pilkwang/rogii-model-package",
    "thbdh5765/rogii-v10-fresh-artifacts",
    "fleongg/rogii-claude-models-pub",
    "needless090/rogii-tabicl-mirror",
    "ravaghi/wellbore-geology-prediction-artifacts",
]


def code_sha(nb: dict) -> str:
    source = "\n".join(
        "".join(cell["source"])
        for cell in nb["cells"]
        if cell["cell_type"] == "code"
    )
    return hashlib.sha256(source.encode()).hexdigest()


def main() -> None:
    nb = json.loads(SOURCE.read_text())
    hits = []
    old = "RUN_VISIBLE_PREFIX_CALIBRATION = bool(_profile['run_visible_prefix_calibration'])"
    new = "RUN_VISIBLE_PREFIX_CALIBRATION = False  # OUR CHANGE: output-neutral runtime cut"
    for index, cell in enumerate(nb["cells"]):
        if cell["cell_type"] != "code":
            continue
        source = "".join(cell["source"])
        if old in source:
            hits.append(index)
            cell["source"] = source.replace(old, new, 1).splitlines(keepends=True)
    if hits != [2]:
        raise RuntimeError(f"expected gold flag only in cell 2, got {hits}")
    for index, cell in enumerate(nb["cells"]):
        if cell["cell_type"] == "code":
            ast.parse("".join(cell["source"]), filename=f"cell_{index}")

    slug = "rogii-v41-runtime-cut-minimal-review-20260728"
    UPLOAD.mkdir(parents=True, exist_ok=True)
    notebook = UPLOAD / f"{slug}.ipynb"
    nb.setdefault("metadata", {})["our_change"] = {
        "purpose": "review-only minimal prediction-preserving runtime cut",
        "change": "disable visible-prefix gold calibration loop",
        "evidence": "paired baseline anchor and selected balanced output are byte-identical",
    }
    notebook.write_text(json.dumps(nb, ensure_ascii=False, indent=1) + "\n")
    metadata = {
        "id": f"jinzhouli/{slug}",
        "title": slug,
        "code_file": notebook.name,
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": False,
        "enable_tpu": False,
        "enable_internet": False,
        "docker_image": DOCKER,
        "keywords": ["review-only", "runtime-cut", "our-modification"],
        "dataset_sources": DATASETS,
        "kernel_sources": ["AmgedAlfaqih/7-091-public"],
        "competition_sources": ["rogii-wellbore-geology-prediction"],
        "model_sources": [],
    }
    (UPLOAD / "kernel-metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    manifest = {
        "source": str(SOURCE.relative_to(ROOT)),
        "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "source_code_sha256": code_sha(json.loads(SOURCE.read_text())),
        "built_sha256": hashlib.sha256(notebook.read_bytes()).hexdigest(),
        "built_code_sha256": code_sha(nb),
        "code_cells": sum(cell["cell_type"] == "code" for cell in nb["cells"]),
        "change": {"cell": 2, "old": old, "new": new},
        "metadata": metadata,
    }
    (OUT / "build-manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    )
    print(json.dumps(manifest, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
