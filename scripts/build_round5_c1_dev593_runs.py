#!/usr/bin/env python3
"""Build six private Round-5 dev593 OOF reruns for the C1/C2 audit.

The source is the existing arnav OOF dump notebook.  The measurement change
restricts every training-file enumeration used before the dump to the
authoritative 593-well development manifest, writes the OOF artifact, and then
stops before any submission-path cells execute.  The six notebooks are
code-identical and differ only in their private Kaggle slug/title.
"""

from __future__ import annotations

import difflib
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = (
    ROOT
    / "docs/control_audit/2026-07-25/private_kernel_control_oof_arnav"
)
SOURCE = SOURCE_DIR / "rogii-control-oof-arnav-private.ipynb"
SOURCE_METADATA = SOURCE_DIR / "kernel-metadata.json"
DEV_MANIFEST = ROOT / "data/processed/C_DEVELOPMENT_WELLS_593.json"
OUT_ROOT = (
    ROOT
    / "docs/control_runs/2026-07-29/round5_best_of_n_dev593"
)
RUN_COUNT = 6


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def code_text(notebook: dict) -> str:
    return "\n\n".join(
        f"# === CODE CELL {index} ===\n{''.join(cell.get('source', []))}"
        for index, cell in enumerate(notebook["cells"])
        if cell.get("cell_type") == "code"
    )


def set_source(cell: dict, source: str) -> None:
    cell["source"] = source.splitlines(keepends=True)


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one match, got {count}")
    return source.replace(old, new, 1)


def build_notebook() -> tuple[dict, list[dict]]:
    source_bytes = SOURCE.read_bytes()
    notebook = json.loads(source_bytes)
    manifest = json.loads(DEV_MANIFEST.read_text(encoding="utf-8"))
    wells = [str(value) for value in manifest["well_ids"]]
    if len(wells) != 593 or len(set(wells)) != 593:
        raise RuntimeError("development manifest must contain 593 unique wells")

    changes: list[dict] = []
    guard_cell = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {"tags": ["our-round5-c1-dev593-boundary"]},
        "outputs": [],
        "source": (
            "# OUR ROUND5 C1 CHANGE: authoritative development boundary only.\n"
            f"_C1_DEV_WELLS = frozenset({wells!r})\n"
            "_C1_EXPECTED_DEV_COUNT = 593\n"
            f"_C1_DEV_WELLS_SHA256 = {manifest['well_ids_sha256']!r}\n"
            "if len(_C1_DEV_WELLS) != _C1_EXPECTED_DEV_COUNT:\n"
            "    raise RuntimeError('C1 development boundary count mismatch')\n"
            "print('C1_DEV593_BOUNDARY', {\n"
            "    'wells': len(_C1_DEV_WELLS),\n"
            "    'well_ids_sha256': _C1_DEV_WELLS_SHA256,\n"
            "    'c_lockbox_access': 'none',\n"
            "    'competition_submit_authorized': False,\n"
            "}, flush=True)\n"
        ).splitlines(keepends=True),
    }
    notebook["cells"].insert(2, guard_cell)
    changes.append(
        {
            "cell": 2,
            "change": "embed authoritative dev593 IDs and zero-submission boundary",
        }
    )

    # The insertion shifts every original source-cell index by one.
    for original_index in (13,):
        index = original_index + 1
        source = "".join(notebook["cells"][index]["source"])
        needle = (
            "        wells = sorted(p.name.replace('__horizontal_well.csv', '') "
            "for p in train_dir.glob('*__horizontal_well.csv'))\n"
        )
        replacement = (
            needle
            + "        wells = [well for well in wells if well in _C1_DEV_WELLS]\n"
        )
        count = source.count(needle)
        if count != 3:
            raise RuntimeError(
                f"cell {original_index} train enumeration: expected 3 matches, got {count}"
            )
        source = source.replace(needle, replacement)
        set_source(notebook["cells"][index], source)
        changes.append(
            {
                "cell": index,
                "change": "filter three model-package train enumerations to dev593",
            }
        )

    index = 15 + 1
    source = "".join(notebook["cells"][index]["source"])
    old = (
        "hw_paths=sorted((CFG.dataset_path / \"train\").glob('*__horizontal_well.csv'))\n"
        "train_wids=[p.stem.replace('__horizontal_well','') for p in hw_paths]\n"
    )
    new = (
        "hw_paths=sorted(\n"
        "    p for p in (CFG.dataset_path / \"train\").glob('*__horizontal_well.csv')\n"
        "    if p.stem.replace('__horizontal_well','') in _C1_DEV_WELLS\n"
        ")\n"
        "train_wids=[p.stem.replace('__horizontal_well','') for p in hw_paths]\n"
        "if len(train_wids) != _C1_EXPECTED_DEV_COUNT:\n"
        "    raise RuntimeError(f'C1 train_wids boundary mismatch: {len(train_wids)}')\n"
    )
    source = replace_once(source, old, new, "cell 15 dev593 filter")
    set_source(notebook["cells"][index], source)
    changes.append(
        {
            "cell": index,
            "change": "construct spatial imputers from dev593 only",
        }
    )

    index = 16 + 1
    source = "".join(notebook["cells"][index]["source"])
    source = replace_once(
        source,
        'if (CFG.artifacts_path / "data" / "train.csv").exists():\n',
        (
            'if False and (CFG.artifacts_path / "data" / "train.csv").exists():  '
            "# OUR ROUND5 C1 CHANGE: rebuild dev593 features\n"
        ),
        "cell 16 force dev593 feature rebuild",
    )
    old = (
        "    train_paths = sorted((CFG.dataset_path / \"train\").glob('*__horizontal_well.csv'))\n"
    )
    new = (
        "    train_paths = sorted(\n"
        "        p for p in (CFG.dataset_path / \"train\").glob('*__horizontal_well.csv')\n"
        "        if p.stem.replace('__horizontal_well','') in _C1_DEV_WELLS\n"
        "    )\n"
        "    if len(train_paths) != _C1_EXPECTED_DEV_COUNT:\n"
        "        raise RuntimeError(f'C1 train_paths boundary mismatch: {len(train_paths)}')\n"
    )
    source = replace_once(source, old, new, "cell 16 dev593 filter")
    set_source(notebook["cells"][index], source)
    changes.append(
        {
            "cell": index,
            "change": (
                "force feature rebuild and restrict OOF feature/training rows "
                "to dev593 before raw-file reads"
            ),
        }
    )

    for original_index, model_name in ((19, "LightGBM"), (20, "CatBoost")):
        index = original_index + 1
        source = "".join(notebook["cells"][index]["source"])
        old = "    if (CFG.artifacts_path / save_path).exists():\n"
        new = (
            "    if False and (CFG.artifacts_path / save_path).exists():  "
            f"# OUR ROUND5 C1 CHANGE: refit {model_name} on dev593\n"
        )
        source = replace_once(
            source,
            old,
            new,
            f"cell {original_index} force {model_name} refit",
        )
        set_source(notebook["cells"][index], source)
        changes.append(
            {
                "cell": index,
                "change": (
                    f"refit {model_name} on dev593 so artifact OOF rows from "
                    "sealed wells are never loaded"
                ),
            }
        )

    index = 24 + 1
    source = "".join(notebook["cells"][index]["source"])
    marker = "# CODEX_CONTROL_OOF_DUMP_END\n"
    stop = (
        "# OUR ROUND5 C1 CHANGE: stop after the private dev593 OOF artifact exists.\n"
        "if int(_control_oof['well'].nunique()) != _C1_EXPECTED_DEV_COUNT:\n"
        "    raise RuntimeError('C1 OOF well coverage is not exact dev593')\n"
        "if set(_control_oof['well'].astype(str).unique()) != set(_C1_DEV_WELLS):\n"
        "    raise RuntimeError('C1 OOF membership differs from dev593')\n"
        "print('C1_MEASUREMENT_COMPLETE', {\n"
        "    'rows': len(_control_oof),\n"
        "    'wells': _control_oof['well'].nunique(),\n"
        "    'c_lockbox_access': 'none',\n"
        "    'competition_submit_authorized': False,\n"
        "}, flush=True)\n"
        "raise RuntimeError('ROUND5_C1_PRIVATE_MEASUREMENT_COMPLETE_EXPECTED_STOP')\n"
    )
    source = replace_once(source, marker, marker + stop, "post-dump stop")
    set_source(notebook["cells"][index], source)
    changes.append(
        {
            "cell": index,
            "change": "verify exact dev593 OOF coverage and stop before submission cells",
        }
    )

    notebook.setdefault("metadata", {})["our_round5_c1_change"] = {
        "purpose": "private dev593 best-of-N transfer and averaging audit",
        "run_count": RUN_COUNT,
        "development_wells": 593,
        "development_well_ids_sha256": manifest["well_ids_sha256"],
        "c_lockbox_access": "none",
        "competition_submit_authorized": False,
        "source_notebook_sha256": sha256_bytes(source_bytes),
        "changes": changes,
    }
    return notebook, changes


def main() -> None:
    notebook, changes = build_notebook()
    source_notebook = json.loads(SOURCE.read_text(encoding="utf-8"))
    source_metadata = json.loads(SOURCE_METADATA.read_text(encoding="utf-8"))
    OUT_ROOT.mkdir(parents=True, exist_ok=True)

    diff = difflib.unified_diff(
        code_text(source_notebook).splitlines(keepends=True),
        code_text(notebook).splitlines(keepends=True),
        fromfile=str(SOURCE.relative_to(ROOT)),
        tofile="ROUND5_C1_DEV593_CODE",
    )
    diff_path = OUT_ROOT / "notebook_code.diff"
    diff_path.write_text("".join(diff), encoding="utf-8")

    built_code = code_text(notebook)
    common = {
        "source_notebook": str(SOURCE.relative_to(ROOT)),
        "source_notebook_sha256": sha256_bytes(SOURCE.read_bytes()),
        "source_code_sha256": sha256_bytes(code_text(source_notebook).encode()),
        "built_code_sha256": sha256_bytes(built_code.encode()),
        "diff": str(diff_path.relative_to(ROOT)),
        "diff_sha256": sha256_bytes(diff_path.read_bytes()),
        "run_count": RUN_COUNT,
        "metadata_fidelity": {
            "docker_image": source_metadata.get("docker_image"),
            "enable_gpu": source_metadata["enable_gpu"],
            "dataset_sources": source_metadata["dataset_sources"],
            "kernel_sources": source_metadata["kernel_sources"],
        },
        "changes": changes,
        "c_lockbox_access": "none",
        "competition_submit_authorized": False,
    }

    run_manifests = []
    for run_number in range(1, RUN_COUNT + 1):
        slug_tail = f"rogii-round5-c1-dev593-r{run_number}-20260729"
        run_dir = OUT_ROOT / f"run{run_number}" / "kernel_upload_v1"
        run_dir.mkdir(parents=True, exist_ok=True)
        notebook_path = run_dir / f"{slug_tail}.ipynb"
        notebook_path.write_text(
            json.dumps(notebook, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8",
        )
        metadata = dict(source_metadata)
        metadata.update(
            {
                "id": f"jinzhouli/{slug_tail}",
                "title": slug_tail,
                "code_file": notebook_path.name,
                "is_private": True,
                "keywords": [
                    "private-diagnostic",
                    "round5-c1",
                    "dev593-only",
                    "zero-submission",
                ],
            }
        )
        (run_dir / "kernel-metadata.json").write_text(
            json.dumps(metadata, indent=2) + "\n",
            encoding="utf-8",
        )
        run_manifest = {
            "run": run_number,
            "slug": metadata["id"],
            "upload_dir": str(run_dir.relative_to(ROOT)),
            "notebook_sha256": sha256_bytes(notebook_path.read_bytes()),
            "code_sha256": sha256_bytes(built_code.encode()),
            "metadata": metadata,
        }
        run_manifests.append(run_manifest)
        (run_dir.parent / "build-manifest.json").write_text(
            json.dumps({**common, **run_manifest}, indent=2, ensure_ascii=False)
            + "\n",
            encoding="utf-8",
        )

    summary = {**common, "runs": run_manifests}
    (OUT_ROOT / "build-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
