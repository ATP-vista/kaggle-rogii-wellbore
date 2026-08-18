#!/usr/bin/env python3
"""Build review-only de-visualized copies of audited public notebooks.

This script is deliberately fail-closed: it verifies the exact source notebook
SHA and every removed cell's source SHA before writing a derived notebook.
"""

from __future__ import annotations

import argparse
import copy
import difflib
import hashlib
import json
from pathlib import Path


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def source_text(cell: dict) -> str:
    source = cell.get("source", "")
    return "".join(source) if isinstance(source, list) else str(source)


def source_sha(cell: dict) -> str:
    return sha256_bytes(source_text(cell).encode("utf-8"))


def cell_label(index: int, cell: dict) -> str:
    first = next((line.strip() for line in source_text(cell).splitlines() if line.strip()), "<empty>")
    return f"raw-cell-{index:02d} {cell.get('cell_type')} {first[:100]}"


def notebook_source_export(notebook: dict) -> list[str]:
    lines: list[str] = []
    for index, cell in enumerate(notebook["cells"]):
        lines.append(f"# %% [{cell.get('cell_type')}] raw-cell-{index:02d}\n")
        text = source_text(cell)
        if cell.get("cell_type") == "markdown":
            lines.extend(f"# {line}\n" for line in text.splitlines())
        else:
            lines.extend(line + "\n" for line in text.splitlines())
        lines.append("\n")
    return lines


def build(args: argparse.Namespace) -> None:
    source_path = Path(args.source)
    output_path = Path(args.output)
    diff_path = Path(args.diff)
    manifest_path = Path(args.manifest)
    metadata_path = Path(args.kernel_metadata) if args.kernel_metadata else None

    source_bytes = source_path.read_bytes()
    actual_source_sha = sha256_bytes(source_bytes)
    if actual_source_sha != args.expected_source_sha:
        raise RuntimeError(
            f"source notebook SHA mismatch: expected={args.expected_source_sha} actual={actual_source_sha}"
        )

    original = json.loads(source_bytes)
    remove_spec = json.loads(Path(args.remove_spec).read_text(encoding="utf-8"))
    removed_indices = [int(item["raw_index"]) for item in remove_spec]
    if len(removed_indices) != len(set(removed_indices)):
        raise RuntimeError("remove spec contains duplicate raw indices")

    removed = []
    for item in remove_spec:
        index = int(item["raw_index"])
        cell = original["cells"][index]
        actual = source_sha(cell)
        if actual != item["source_sha256"]:
            raise RuntimeError(
                f"cell {index} SHA mismatch: expected={item['source_sha256']} actual={actual}"
            )
        removed.append(
            {
                "raw_index": index,
                "source_sha256": actual,
                "characters": len(source_text(cell)),
                "reason": item["reason"],
                "label": cell_label(index, cell),
            }
        )

    derived = copy.deepcopy(original)
    derived["cells"] = [
        cell for index, cell in enumerate(original["cells"]) if index not in set(removed_indices)
    ]
    notice = {
        "cell_type": "markdown",
        "metadata": {},
        "source": (
            "# 【我们的改动】去可视化审阅版\n\n"
            "本 notebook 仅删除纯绘图、纯报告或默认关闭的逐井诊断 cell；预测链、"
            "最终校正、artifact fail-closed、submission audit 与轻量摘要保持原样。"
            "完整删除清单、原始/派生 SHA 和 source diff 见同目录 manifest/diff。\n"
        ),
    }
    derived["cells"].insert(0, notice)
    derived.setdefault("metadata", {})["our_devisualization"] = {
        "attribution": "【我们的改动】",
        "review_only": True,
        "source_notebook": str(source_path),
        "source_sha256": actual_source_sha,
        "removed_raw_cells": removed_indices,
        "prediction_math_changed": False,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_bytes = (json.dumps(derived, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    output_path.write_bytes(output_bytes)
    output_sha = sha256_bytes(output_bytes)

    original_export = notebook_source_export(original)
    derived_export = notebook_source_export(derived)
    source_diff = "".join(
        difflib.unified_diff(
            original_export,
            derived_export,
            fromfile=f"{source_path.name} (original)",
            tofile=f"{output_path.name} (【我们的改动】devisualized)",
            n=3,
        )
    )
    diff_path.parent.mkdir(parents=True, exist_ok=True)
    diff_path.write_text(source_diff, encoding="utf-8")

    manifest = {
        "label": "【我们的改动】去可视化审阅版",
        "review_only": True,
        "source_notebook": str(source_path),
        "source_sha256": actual_source_sha,
        "derived_notebook": str(output_path),
        "derived_sha256": output_sha,
        "source_cells": len(original["cells"]),
        "derived_cells_including_notice": len(derived["cells"]),
        "removed_cells": removed,
        "diff_file": str(diff_path),
        "diff_sha256": sha256_bytes(source_diff.encode("utf-8")),
        "prediction_math_changed": False,
        "competition_submitted": False,
        "kernel_pushed": False,
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if metadata_path is not None:
        metadata = {
            "id": args.kernel_id,
            "title": args.kernel_title,
            "code_file": output_path.name,
            "language": "python",
            "kernel_type": "notebook",
            "is_private": True,
            "enable_gpu": args.enable_gpu,
            "enable_tpu": False,
            "enable_internet": False,
            "keywords": ["review-only", "devisualized", "our-modification"],
            "dataset_sources": json.loads(args.dataset_sources),
            "kernel_sources": json.loads(args.kernel_sources),
            "competition_sources": ["rogii-wellbore-geology-prediction"],
            "model_sources": [],
        }
        metadata_path.parent.mkdir(parents=True, exist_ok=True)
        metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(manifest, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--expected-source-sha", required=True)
    parser.add_argument("--remove-spec", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--diff", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--kernel-metadata")
    parser.add_argument("--kernel-id", default="")
    parser.add_argument("--kernel-title", default="")
    parser.add_argument("--enable-gpu", action="store_true")
    parser.add_argument("--dataset-sources", default="[]")
    parser.add_argument("--kernel-sources", default="[]")
    build(parser.parse_args())


if __name__ == "__main__":
    main()
