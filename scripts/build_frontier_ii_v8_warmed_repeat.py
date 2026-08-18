#!/usr/bin/env python3
"""Build Round-4 Frontier-II V8 private warmed-repeat measurements.

The public V8 notebook is kept as the source.  Measurement-only edits force
the three visible wells through the hidden-well path, repeat the operational
selector and learned-likPF loops six times, and write every timing sample.
No competition submission is authorized.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (
    ROOT
    / "docs/control_runs/2026-07-29/frontier_ii_v8_validation/source_exact_v8"
    / "rogii-public-score-frontier-ii-visuals-v8.ipynb"
)
METADATA_TEMPLATE = (
    ROOT
    / "docs/control_runs/2026-07-29/frontier_ii_v8_validation/private_exact_v8"
    / "kernel_upload_v1/kernel-metadata.json"
)
OUT_ROOT = (
    ROOT
    / "docs/control_runs/2026-07-29/frontier_ii_v8_validation/warmed_repeat"
)


def load_round3_builder():
    path = ROOT / "scripts/build_round3_warmed_repeat.py"
    spec = importlib.util.spec_from_file_location("round3_wr_builder", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def code_sha(nb: dict) -> str:
    code = [
        "".join(cell.get("source", []))
        for cell in nb["cells"]
        if cell.get("cell_type") == "code"
    ]
    return hashlib.sha256("\n".join(code).encode()).hexdigest()


def code_text(nb: dict) -> str:
    blocks = []
    for index, cell in enumerate(nb["cells"]):
        if cell.get("cell_type") != "code":
            continue
        blocks.append(f"# ===== CODE CELL {index} =====\n")
        source = "".join(cell.get("source", []))
        blocks.append(source)
        if source and not source.endswith("\n"):
            blocks.append("\n")
    return "".join(blocks)


def build(repeat: str) -> Path:
    r3 = load_round3_builder()
    nb = json.loads(SOURCE.read_text())
    source_nb = json.loads(SOURCE.read_text())
    source_code_sha = code_sha(nb)
    changes: list[dict] = []

    r3.insert_timer_helper(nb, changes)
    r3.disable_control_same_well_paths(nb, changes)
    r3.repeat_selector(nb, False, changes)
    r3.repeat_likpf(nb, False, changes)
    # V8 operationally disables Gold/visible-prefix and model-package layers.
    # Measure only the two scalable loops that remain active.
    r3.insert_summary(nb, ["selector", "likpf"], "frontier-ii-v8", changes)

    summary_cells = [
        cell
        for cell in nb["cells"]
        if cell.get("cell_type") == "code"
        and "OUR ROUND3 warmed-repeat summary" in "".join(cell.get("source", []))
    ]
    if len(summary_cells) != 1:
        raise RuntimeError(f"expected one summary cell, got {len(summary_cells)}")
    summary = "".join(summary_cells[0]["source"])
    summary = summary.replace("OUR ROUND3", "OUR ROUND4")
    summary = summary.replace("ROUND3_WARMED_REPEAT_REPORT", "ROUND4_WARMED_REPEAT_REPORT")
    summary = summary.replace(
        "round3_warmed_repeat_report.json", "round4_warmed_repeat_report.json"
    )
    summary = summary.replace(
        "ROUND3_PRIVATE_MEASUREMENT_COMPLETE_EXPECTED_ERROR",
        "ROUND4_PRIVATE_MEASUREMENT_COMPLETE_EXPECTED_ERROR",
    )
    summary_cells[0]["source"] = summary.splitlines(keepends=True)
    summary_cells[0]["metadata"] = {"tags": ["our-round4-warmed-repeat-summary"]}

    slug = f"rogii-r4-wr-frontier-ii-{repeat}-20260729"
    out_parent = OUT_ROOT / f"frontier-{repeat}"
    out_dir = out_parent / "kernel_upload_v1"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_nb = out_dir / f"{slug}.ipynb"

    nb.setdefault("metadata", {})["our_round4_change"] = {
        "purpose": "private Frontier-II V8 paired warmed-repeat measurement",
        "repeat": repeat,
        "passes": 6,
        "source_script_version_id": 338353575,
        "source_notebook_sha256": sha256(SOURCE),
        "hidden_well_path_forced": True,
        "operational_loops": ["selector", "likpf"],
        "competition_submit_authorized": False,
        "changes": changes,
    }
    out_nb.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n")

    diff = "".join(
        difflib.unified_diff(
            code_text(source_nb).splitlines(keepends=True),
            code_text(nb).splitlines(keepends=True),
            fromfile="frontier-ii-v8-exact-code",
            tofile=f"frontier-ii-v8-warmed-repeat-{repeat}-code",
        )
    )
    (out_parent / "notebook_code.diff").write_text(diff)

    metadata = json.loads(METADATA_TEMPLATE.read_text())
    metadata["id"] = f"jinzhouli/{slug}"
    metadata["title"] = slug
    metadata["code_file"] = out_nb.name
    metadata["is_private"] = True
    metadata["enable_internet"] = False
    metadata["keywords"] = []
    (out_dir / "kernel-metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n"
    )

    built_code_sha = code_sha(nb)
    manifest = {
        "slug": metadata["id"],
        "repeat": repeat,
        "source_notebook": str(SOURCE.relative_to(ROOT)),
        "source_notebook_sha256": sha256(SOURCE),
        "built_notebook_sha256": sha256(out_nb),
        "source_code_sha256": source_code_sha,
        "built_code_sha256": built_code_sha,
        "code_diff": str((out_parent / "notebook_code.diff").relative_to(ROOT)),
        "code_diff_sha256": sha256(out_parent / "notebook_code.diff"),
        "operational_loops": ["selector", "likpf"],
        "control_report": str(
            (
                ROOT
                / "docs/control_runs/2026-07-28/v41_runtime_cut_round3/warmed-repeat"
                / f"control-{repeat}/kaggle_output_v1/round3_warmed_repeat_report.json"
            ).relative_to(ROOT)
        ),
        "metadata_fidelity": {
            key: metadata.get(key)
            for key in [
                "docker_image",
                "enable_gpu",
                "dataset_sources",
                "kernel_sources",
                "competition_sources",
            ]
        },
        "changes": changes,
        "competition_submit_authorized": False,
        "prediction_output_relevant": False,
    }
    (out_parent / "build-manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    )
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    return out_dir


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeat", required=True, choices=["r1", "r2"])
    args = parser.parse_args()
    build(args.repeat)


if __name__ == "__main__":
    main()
