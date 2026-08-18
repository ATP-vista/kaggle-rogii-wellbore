#!/usr/bin/env python3
"""Build the preregistered P-1 and P-3 Kaggle probe carriers.

P-1 appends one fail-closed vectorized cell that adds +1.0 ft to every
submission row.  Three byte-identical notebooks are emitted under distinct
kernel ids so they can be run independently.

P-3 changes exactly two lines in the exact-BYOD control notebook:
SP45_BLEND_WEIGHT becomes 0.00 and 0.00 is added to the candidate weights.

This builder never pushes, runs, or submits a Kaggle object.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = (
    ROOT
    / "docs"
    / "control_runs"
    / "2026-07-28"
    / "jinzhouli__rogii-arnav-control-byod-pin-20260728a"
    / "kernel_upload_v1"
)
SOURCE_NOTEBOOK = SOURCE_DIR / "rogii-public-6-451-base.ipynb"
SOURCE_METADATA = SOURCE_DIR / "kernel-metadata.json"
EXPECTED_SOURCE_NOTEBOOK_SHA256 = (
    "d3f8258e24effe67d29c5ea79b97ef6a981fda04c2e67cd33fd711d06688cb90"
)
EXPECTED_SOURCE_CELLS = 58
EXPECTED_SOURCE_CODE_CELLS = 45
SOURCE_KERNEL_VERSION = 338352660
METADATA_FIDELITY_FIELDS = (
    "docker_image",
    "enable_gpu",
    "dataset_sources",
    "kernel_sources",
)

OUTPUT_ROOT = ROOT / "docs" / "control_runs" / "2026-07-30"
P1_ROOT = OUTPUT_ROOT / "p1_global_shift_a1"
P3_ROOT = OUTPUT_ROOT / "p3_sp45_w000"

P1_KERNELS = (
    (
        "draw_1",
        "jinzhouli/rogii-p1-global-shift-a1-draw-1-20260730",
        "ROGII P1 global shift a1 draw 1 20260730",
    ),
    (
        "draw_2",
        "jinzhouli/rogii-p1-global-shift-a1-draw-2-20260730",
        "ROGII P1 global shift a1 draw 2 20260730",
    ),
    (
        "draw_3",
        "jinzhouli/rogii-p1-global-shift-a1-draw3r-20260730",
        "ROGII P1 global shift a1 draw 3 retry 20260730",
    ),
)
P3_KERNEL = (
    "jinzhouli/rogii-p3-sp45-w000r-20260730",
    "ROGII P3 SP45 w000 retry 20260730",
)

P3_OLD_WEIGHT = "SP45_BLEND_WEIGHT = float(_profile['sp45_blend_weight'])"
P3_NEW_WEIGHT = "SP45_BLEND_WEIGHT = 0.00"
P3_OLD_CANDIDATES = (
    "SP45_BLEND_CANDIDATE_WEIGHTS = tuple(sorted(set("
    "(0.50, 0.52, 0.55, 0.58, 0.60, SP45_BLEND_WEIGHT))))"
)
P3_NEW_CANDIDATES = (
    "SP45_BLEND_CANDIDATE_WEIGHTS = tuple(sorted(set("
    "(0.00, 0.50, 0.52, 0.55, 0.58, 0.60, SP45_BLEND_WEIGHT))))"
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_sha(value: Any) -> str:
    data = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return sha256_bytes(data)


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: Any) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def fidelity_report(source: dict[str, Any], built: dict[str, Any]) -> dict[str, Any]:
    report = {
        field: {
            "source": source.get(field),
            "built": built.get(field),
            "equal": source.get(field) == built.get(field),
        }
        for field in METADATA_FIDELITY_FIELDS
    }
    if not all(item["equal"] for item in report.values()):
        raise RuntimeError("metadata fidelity field drift")
    return report


def p1_runtime_cell(shift_ft: float = 1.0) -> str:
    return f'''# 【我们的改动】P-1 preregistered global shift: all rows +{shift_ft:.1f} ft.
# Sole appended cell. It fails closed before restoring submission.csv whenever
# the sample, ids, values, shift, or runtime invariant is invalid.
import hashlib as _p1_hashlib
import json as _p1_json
import os as _p1_os
import time as _p1_time
from pathlib import Path as _P1Path

import numpy as _p1_np
import pandas as _p1_pd

_p1_t0 = _p1_time.perf_counter()
_p1_shift_ft = {shift_ft!r}
_p1_work = _P1Path("/kaggle/working") if _P1Path("/kaggle/working").exists() else _P1Path.cwd()
_p1_submission = _p1_work / "submission.csv"
_p1_backup = _p1_work / "submission_before_p1_global_shift.csv"
_p1_candidate = _p1_work / "submission_p1_global_shift_candidate.csv"
_p1_manifest_path = _p1_work / "p1_global_shift_runtime_manifest.json"

if not _p1_np.isfinite(_p1_shift_ft) or _p1_shift_ft != 1.0:
    raise RuntimeError("P1 fail-closed: preregistered shift must be exactly +1.0 ft")
if not _p1_submission.is_file():
    raise RuntimeError("P1 fail-closed: base submission.csv is missing")
if _p1_backup.exists() or _p1_manifest_path.exists():
    raise RuntimeError("P1 fail-closed: correction cell is not re-entrant")

# Remove the scorable filename first. Any later failure leaves no submission.csv.
_p1_os.replace(_p1_submission, _p1_backup)

_p1_sample_candidates = [
    _P1Path("/kaggle/input/competitions/rogii-wellbore-geology-prediction/sample_submission.csv"),
    _P1Path("/kaggle/input/rogii-wellbore-geology-prediction/sample_submission.csv"),
    _p1_work / "sample_submission.csv",
]
_p1_sample_path = next((p for p in _p1_sample_candidates if p.is_file()), None)
if _p1_sample_path is None:
    raise RuntimeError("P1 fail-closed: sample_submission.csv is unavailable")

_p1_base = _p1_pd.read_csv(_p1_backup)
_p1_sample = _p1_pd.read_csv(_p1_sample_path)
if list(_p1_base.columns) != ["id", "tvt"]:
    raise RuntimeError("P1 fail-closed: base columns must be exactly id,tvt")
if list(_p1_sample.columns) != ["id", "tvt"]:
    raise RuntimeError("P1 fail-closed: sample columns must be exactly id,tvt")
_p1_base["id"] = _p1_base["id"].astype(str)
_p1_sample_ids = _p1_sample["id"].astype(str).tolist()
if _p1_base["id"].duplicated().any():
    raise RuntimeError("P1 fail-closed: duplicate submission id")
if len(_p1_base) != len(_p1_sample) or _p1_base["id"].tolist() != _p1_sample_ids:
    raise RuntimeError("P1 fail-closed: row count or id order differs from sample")

_p1_base_tvt = _p1_pd.to_numeric(_p1_base["tvt"], errors="coerce").to_numpy(dtype=float)
if not _p1_np.isfinite(_p1_base_tvt).all():
    raise RuntimeError("P1 fail-closed: base tvt contains NaN/Inf")
_p1_out = _p1_base.copy()
_p1_out["tvt"] = _p1_base_tvt + _p1_shift_ft
_p1_out_tvt = _p1_out["tvt"].to_numpy(dtype=float)
if not _p1_np.isfinite(_p1_out_tvt).all():
    raise RuntimeError("P1 fail-closed: shifted tvt contains NaN/Inf")
if not _p1_np.allclose(
    _p1_out_tvt - _p1_base_tvt, _p1_shift_ft, rtol=0.0, atol=1e-12
):
    raise RuntimeError("P1 fail-closed: not every row moved by exactly +1.0 ft")
if len(_p1_out) != len(_p1_sample) or _p1_out["id"].tolist() != _p1_sample_ids:
    raise RuntimeError("P1 fail-closed: shifted row count or id order changed")

_p1_out.to_csv(_p1_candidate, index=False)
_p1_bytes = _p1_candidate.read_bytes()
_p1_elapsed = float(_p1_time.perf_counter() - _p1_t0)
if _p1_elapsed >= 120.0:
    raise RuntimeError(
        f"P1 fail-closed: vectorized shift took {{_p1_elapsed:.3f}}s >= 120s"
    )

_p1_manifest = {{
    "status": "ok",
    "probe": "P-1",
    "global_shift_ft": float(_p1_shift_ft),
    "source_submission": str(_p1_backup),
    "output": str(_p1_submission),
    "sha256": _p1_hashlib.sha256(_p1_bytes).hexdigest(),
    "rows": int(len(_p1_out)),
    "changed_rows": int(
        _p1_np.count_nonzero(_p1_np.abs(_p1_out_tvt - _p1_base_tvt) > 0.0)
    ),
    "max_abs_delta_ft": float(
        _p1_np.max(_p1_np.abs(_p1_out_tvt - _p1_base_tvt))
    ),
    "elapsed_seconds": _p1_elapsed,
    "pushed": False,
    "submitted": False,
}}
_p1_manifest_path.write_text(
    _p1_json.dumps(_p1_manifest, indent=2, sort_keys=True) + "\\n",
    encoding="utf-8",
)
_p1_os.replace(_p1_candidate, _p1_submission)
print("P1 global shift OK", _p1_manifest, flush=True)
'''


def source_bundle() -> tuple[dict[str, Any], dict[str, Any], str]:
    source_bytes = SOURCE_NOTEBOOK.read_bytes()
    source_sha = sha256_bytes(source_bytes)
    if source_sha != EXPECTED_SOURCE_NOTEBOOK_SHA256:
        raise RuntimeError(
            f"source notebook SHA drift: {source_sha} != "
            f"{EXPECTED_SOURCE_NOTEBOOK_SHA256}"
        )
    notebook = json.loads(source_bytes)
    metadata = load_json(SOURCE_METADATA)
    if len(notebook["cells"]) != EXPECTED_SOURCE_CELLS:
        raise RuntimeError("source cell count drift")
    code_cells = sum(c.get("cell_type") == "code" for c in notebook["cells"])
    if code_cells != EXPECTED_SOURCE_CODE_CELLS:
        raise RuntimeError("source code-cell count drift")
    return notebook, metadata, source_sha


def write_kernel(
    output_dir: Path,
    notebook: dict[str, Any],
    metadata: dict[str, Any],
) -> tuple[Path, Path]:
    upload_dir = output_dir / "kernel_upload_v1"
    upload_dir.mkdir(parents=True, exist_ok=True)
    notebook_path = upload_dir / metadata["code_file"]
    metadata_path = upload_dir / "kernel-metadata.json"
    notebook_path.write_text(
        json.dumps(notebook, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )
    write_json(metadata_path, metadata)
    return notebook_path, metadata_path


def build_p1(
    source_nb: dict[str, Any],
    source_meta: dict[str, Any],
    source_sha: str,
) -> list[dict[str, Any]]:
    manifests: list[dict[str, Any]] = []
    runtime_cell = p1_runtime_cell(1.0)
    compile(runtime_cell, "<p1-runtime-cell>", "exec")

    for draw_name, kernel_id, title in P1_KERNELS:
        output_dir = P1_ROOT / draw_name
        notebook = copy.deepcopy(source_nb)
        notebook["cells"].append(
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": runtime_cell,
            }
        )
        if notebook["cells"][:-1] != source_nb["cells"]:
            raise RuntimeError(f"P1 {draw_name}: source cells changed")

        metadata = copy.deepcopy(source_meta)
        metadata["id"] = kernel_id
        metadata["title"] = title
        metadata["code_file"] = f"{kernel_id.split('/')[-1]}.ipynb"
        fidelity = fidelity_report(source_meta, metadata)
        notebook_path, metadata_path = write_kernel(output_dir, notebook, metadata)

        manifest = {
            "probe": "P-1",
            "draw": int(draw_name.split("_")[-1]),
            "independent_kernel_id": kernel_id,
            "source_kernel_version": SOURCE_KERNEL_VERSION,
            "source_notebook": str(SOURCE_NOTEBOOK.relative_to(ROOT)),
            "source_notebook_sha256": source_sha,
            "source_cells": EXPECTED_SOURCE_CELLS,
            "source_code_cells": EXPECTED_SOURCE_CODE_CELLS,
            "source_cells_canonical_sha256": canonical_sha(source_nb["cells"]),
            "source_cells_unchanged": notebook["cells"][:-1] == source_nb["cells"],
            "appended_cells": 1,
            "built_cells": len(notebook["cells"]),
            "built_code_cells": EXPECTED_SOURCE_CODE_CELLS + 1,
            "change_list": [
                "append one fail-closed vectorized postprocessor cell",
                "add +1.0 ft to every submission row",
            ],
            "global_shift_ft": 1.0,
            "built_notebook": str(notebook_path.relative_to(ROOT)),
            "built_notebook_sha256": sha256_bytes(notebook_path.read_bytes()),
            "built_metadata": str(metadata_path.relative_to(ROOT)),
            "built_metadata_sha256": sha256_bytes(metadata_path.read_bytes()),
            "metadata_fidelity": fidelity,
            "estimated_runtime_increment": "<2 min; vectorized arithmetic only",
            "runtime_gate_seconds": 120,
            "pushed": False,
            "kernel_version": None,
            "submitted": False,
            "submission_id": None,
            "public_score": None,
        }
        write_json(output_dir / "build-manifest.json", manifest)
        manifests.append(manifest)
    return manifests


def build_p3(
    source_nb: dict[str, Any],
    source_meta: dict[str, Any],
    source_sha: str,
) -> dict[str, Any]:
    notebook = copy.deepcopy(source_nb)
    weight_hits = 0
    candidates_hits = 0
    changed_cell_indexes: list[int] = []
    for index, cell in enumerate(notebook["cells"]):
        if cell.get("cell_type") != "code":
            continue
        source = cell.get("source", "")
        if P3_OLD_WEIGHT in source:
            source = source.replace(P3_OLD_WEIGHT, P3_NEW_WEIGHT)
            weight_hits += 1
        if P3_OLD_CANDIDATES in source:
            source = source.replace(P3_OLD_CANDIDATES, P3_NEW_CANDIDATES)
            candidates_hits += 1
        if source != cell.get("source", ""):
            cell["source"] = source
            changed_cell_indexes.append(index)
    if weight_hits != 1 or candidates_hits != 1:
        raise RuntimeError(
            f"P3 exact replacement count mismatch: "
            f"weight={weight_hits}, candidates={candidates_hits}"
        )
    if len(set(changed_cell_indexes)) != 1:
        raise RuntimeError("P3 must change exactly one code cell")

    metadata = copy.deepcopy(source_meta)
    metadata["id"] = P3_KERNEL[0]
    metadata["title"] = P3_KERNEL[1]
    metadata["code_file"] = f"{P3_KERNEL[0].split('/')[-1]}.ipynb"
    fidelity = fidelity_report(source_meta, metadata)
    notebook_path, metadata_path = write_kernel(P3_ROOT, notebook, metadata)

    changed_lines = []
    source_lines = source_nb["cells"][changed_cell_indexes[0]]["source"].splitlines()
    built_lines = notebook["cells"][changed_cell_indexes[0]]["source"].splitlines()
    for old, new in zip(source_lines, built_lines):
        if old != new:
            changed_lines.append({"before": old, "after": new})
    if changed_lines != [
        {"before": P3_OLD_WEIGHT, "after": P3_NEW_WEIGHT},
        {"before": P3_OLD_CANDIDATES, "after": P3_NEW_CANDIDATES},
    ]:
        raise RuntimeError(f"P3 changed-line audit failed: {changed_lines!r}")

    unchanged_cells = all(
        index == changed_cell_indexes[0] or built == source
        for index, (source, built) in enumerate(
            zip(source_nb["cells"], notebook["cells"])
        )
    )
    if not unchanged_cells:
        raise RuntimeError("P3 changed a cell outside the registered control cell")

    manifest = {
        "probe": "P-3",
        "independent_kernel_id": P3_KERNEL[0],
        "source_kernel_version": SOURCE_KERNEL_VERSION,
        "source_notebook": str(SOURCE_NOTEBOOK.relative_to(ROOT)),
        "source_notebook_sha256": source_sha,
        "source_cells": EXPECTED_SOURCE_CELLS,
        "source_code_cells": EXPECTED_SOURCE_CODE_CELLS,
        "built_cells": len(notebook["cells"]),
        "built_code_cells": EXPECTED_SOURCE_CODE_CELLS,
        "changed_cell_indexes_zero_based": changed_cell_indexes,
        "changed_lines": changed_lines,
        "all_other_cells_unchanged": unchanged_cells,
        "sp45_blend_weight": 0.0,
        "built_notebook": str(notebook_path.relative_to(ROOT)),
        "built_notebook_sha256": sha256_bytes(notebook_path.read_bytes()),
        "built_metadata": str(metadata_path.relative_to(ROOT)),
        "built_metadata_sha256": sha256_bytes(metadata_path.read_bytes()),
        "metadata_fidelity": fidelity,
        "estimated_runtime_increment": "0 s; scalar selection only",
        "pushed": False,
        "kernel_version": None,
        "submitted": False,
        "submission_id": None,
        "public_score": None,
    }
    write_json(P3_ROOT / "build-manifest.json", manifest)
    return manifest


def main() -> None:
    source_nb, source_meta, source_sha = source_bundle()
    p1_manifests = build_p1(source_nb, source_meta, source_sha)
    p3_manifest = build_p3(source_nb, source_meta, source_sha)

    plan = {
        "date_utc": "2026-07-30",
        "authorization_source": (
            "user message accompanying codex-clipboard-"
            "3ee49232-609a-4433-83ae-153ea010ade8.png"
        ),
        "score_monitoring": False,
        "score_dependent_work_deferred": True,
        "draws": [
            {
                "order": 1,
                "arm": "P-1",
                "kernel": P1_KERNELS[0][1],
                "independent_run": True,
            },
            {
                "order": 2,
                "arm": "P-1",
                "kernel": P1_KERNELS[1][1],
                "independent_run": True,
            },
            {
                "order": 3,
                "arm": "P-1",
                "kernel": P1_KERNELS[2][1],
                "independent_run": True,
            },
            {
                "order": 4,
                "arm": "P-3",
                "kernel": P3_KERNEL[0],
                "independent_run": True,
            },
            {
                "order": 5,
                "arm": "exact-BYOD lottery fallback",
                "kernel": "jinzhouli/rogii-arnav-control-byod-pin-20260728a",
                "kernel_version": SOURCE_KERNEL_VERSION,
                "independent_hidden_rerun": True,
                "rationale": (
                    "docs/12 section 4 assigns otherwise unused quota to "
                    "the best existing configuration"
                ),
            },
        ],
        "p1_built_notebook_sha256": [
            item["built_notebook_sha256"] for item in p1_manifests
        ],
        "p3_built_notebook_sha256": p3_manifest["built_notebook_sha256"],
        "pushed": False,
        "submissions_confirmed": 0,
        "public_scores_recorded": False,
    }
    write_json(OUTPUT_ROOT / "probe_submission_plan_20260730.json", plan)
    print(json.dumps(plan, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
