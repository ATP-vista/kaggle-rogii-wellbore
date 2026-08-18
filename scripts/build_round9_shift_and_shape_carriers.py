#!/usr/bin/env python3
"""Build Round 9 global-shift draws and unpushed S1/S2 probe shells.

The exact-BYOD source notebook is immutable.  The four a=-0.55 draw
notebooks append one byte-identical, fail-closed vectorized cell under four
distinct private kernel ids.  The S1 and S2 shells each append one
fail-closed vectorized shape cell and are deliberately left unpushed.

This builder never pushes, runs, or submits a Kaggle object.
"""

from __future__ import annotations

import ast
import copy
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path
from types import SimpleNamespace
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
SOURCE_KERNEL_REF = "jinzhouli/rogii-arnav-control-byod-pin-20260728a"
SOURCE_KERNEL_VERSION = 1
SOURCE_SCRIPT_VERSION_ID = 338352660

P1_PREFLIGHT_NOTEBOOK = (
    ROOT
    / "docs"
    / "control_runs"
    / "2026-07-30"
    / "p1_global_shift_a1"
    / "draw_1"
    / "kernel_upload_v1"
    / "rogii-p1-global-shift-a1-draw-1-20260730.ipynb"
)
EXPECTED_P1_PREFLIGHT_SHA256 = (
    "32094b1df1342fe973b1c3e0f6610464e0d1324abe91ea8893f3285f159b195b"
)

VISIBLE_BASE_SUBMISSION = (
    ROOT
    / "docs"
    / "control_runs"
    / "2026-07-30"
    / "p1_global_shift_a1"
    / "draw_1"
    / "kaggle_output_v1"
    / "submission_before_p1_global_shift.csv"
)
VISIBLE_SAMPLE = ROOT / "data" / "raw" / "sample_submission.csv"
VISIBLE_DATA_ROOT = ROOT / "data" / "raw"

OUTPUT_ROOT = ROOT / "docs" / "control_runs" / "2026-07-31"
SHIFT_ROOT = OUTPUT_ROOT / "global_shift_neg055"
SHAPE_ROOT = OUTPUT_ROOT / "shape_probe_shells"
LEDGER_PATH = OUTPUT_ROOT / "submission_ledger_20260731.json"

SHIFT_FT = -0.55
SHAPE_C = 1.0
RUNTIME_GATE_SECONDS = 120.0
METADATA_FIDELITY_FIELDS = (
    "docker_image",
    "enable_gpu",
    "dataset_sources",
    "kernel_sources",
)

SHIFT_KERNELS = (
    (
        1,
        "jinzhouli/rogii-global-shift-0-55-draw-1-20260731",
        "ROGII global shift -0.55 draw 1 20260731",
    ),
    (
        2,
        "jinzhouli/rogii-global-shift-0-55-draw-2-20260731",
        "ROGII global shift -0.55 draw 2 20260731",
    ),
    (
        3,
        "jinzhouli/rogii-round9-neg055-draw-3-retry-20260731",
        "ROGII round9 neg055 draw 3 retry 20260731",
    ),
    (
        4,
        "jinzhouli/rogii-round9-neg055-draw-4-retry-20260731",
        "ROGII round9 neg055 draw 4 retry 20260731",
    ),
)
S1_KERNEL = (
    "jinzhouli/rogii-s1-md-ramp-shell-20260731",
    "ROGII S1 MD ramp shell 20260731",
)
S2_KERNEL = (
    "jinzhouli/rogii-s2-bend-shrink-shell-20260731",
    "ROGII S2 bend shrink shell 20260731",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_sha(value: Any) -> str:
    data = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return sha256_bytes(data)


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def fidelity_report(
    source: dict[str, Any],
    built: dict[str, Any],
) -> dict[str, Any]:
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
    code_cells = sum(
        cell.get("cell_type") == "code" for cell in notebook["cells"]
    )
    if code_cells != EXPECTED_SOURCE_CODE_CELLS:
        raise RuntimeError("source code-cell count drift")
    return notebook, metadata, source_sha


def code_cell(source: str) -> dict[str, Any]:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": source,
    }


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


def preflight_p1_all_rows() -> dict[str, Any]:
    """Prove the prior P-1 carrier applies one scalar to the full TVT column."""
    p1_bytes = P1_PREFLIGHT_NOTEBOOK.read_bytes()
    p1_sha = sha256_bytes(p1_bytes)
    if p1_sha != EXPECTED_P1_PREFLIGHT_SHA256:
        raise RuntimeError(
            f"P-1 carrier SHA drift: {p1_sha} != "
            f"{EXPECTED_P1_PREFLIGHT_SHA256}"
        )

    source_nb = load_json(SOURCE_NOTEBOOK)
    p1_nb = json.loads(p1_bytes)
    if len(p1_nb["cells"]) != EXPECTED_SOURCE_CELLS + 1:
        raise RuntimeError("P-1 carrier must contain exactly one appended cell")
    if p1_nb["cells"][:-1] != source_nb["cells"]:
        raise RuntimeError("P-1 carrier changed an exact-BYOD source cell")

    source = p1_nb["cells"][-1].get("source", "")
    if p1_nb["cells"][-1].get("cell_type") != "code":
        raise RuntimeError("P-1 final cell is not code")
    tree = ast.parse(source)
    assignments: list[ast.Assign] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Subscript):
            continue
        if not isinstance(target.value, ast.Name) or target.value.id != "_p1_out":
            continue
        slice_value = target.slice
        if (
            isinstance(slice_value, ast.Constant)
            and slice_value.value == "tvt"
        ):
            assignments.append(node)
    if len(assignments) != 1:
        raise RuntimeError(
            f"P-1 expected one _p1_out['tvt'] assignment, got "
            f"{len(assignments)}"
        )

    value = assignments[0].value
    expected_shape = (
        isinstance(value, ast.BinOp)
        and isinstance(value.op, ast.Add)
        and isinstance(value.left, ast.Name)
        and value.left.id == "_p1_base_tvt"
        and isinstance(value.right, ast.Name)
        and value.right.id == "_p1_shift_ft"
    )
    if not expected_shape:
        raise RuntimeError(
            "P-1 TVT assignment is not full-array base + scalar shift"
        )

    forbidden_call_names = {"clip", "merge", "join", "query", "groupby"}
    forbidden_hits: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else None
        if name in forbidden_call_names:
            forbidden_hits.append(name)
    if forbidden_hits:
        raise RuntimeError(
            f"P-1 carrier contains forbidden filtering calls: {forbidden_hits}"
        )

    return {
        "status": "PASS",
        "carrier": str(P1_PREFLIGHT_NOTEBOOK.relative_to(ROOT)),
        "carrier_sha256": p1_sha,
        "source_cells_unchanged": True,
        "appended_cell_is_last": True,
        "tvt_assignment_ast": ast.unparse(assignments[0]),
        "assignment_scope": "entire _p1_out['tvt'] column",
        "mask_join_clip_calls": forbidden_hits,
        "post_assignment_all_rows_assertion": (
            "_p1_np.allclose(_p1_out_tvt - _p1_base_tvt, "
            "_p1_shift_ft, rtol=0.0, atol=1e-12)"
        ),
        "conclusion": (
            "No well, MD, row-index, mask, join, or clip condition applies "
            "to the scalar shift; ||u||^2/n = 1 for u_i = 1."
        ),
        "confidence": ">0.999",
        "falsifier": (
            "The exact archived carrier SHA changes, source cells differ, "
            "or the final-cell AST is not full-array base plus one scalar."
        ),
    }


def shift_runtime_cell(shift_ft: float) -> str:
    source = r'''# 【我们的改动】Round 9 preregistered global shift on every submission row.
# Sole appended cell. Any invariant failure removes the scorable filename.
import hashlib as _r9_hashlib
import json as _r9_json
import os as _r9_os
import time as _r9_time
from pathlib import Path as _R9Path

import numpy as _r9_np
import pandas as _r9_pd

_r9_t0 = _r9_time.perf_counter()
_r9_shift_ft = __SHIFT_LITERAL__
_r9_kaggle_work = _R9Path("/kaggle/working")
_r9_work = (
    _r9_kaggle_work
    if _r9_kaggle_work.is_dir() and _R9Path("/kaggle/input").is_dir()
    else _R9Path.cwd()
)
_r9_submission = _r9_work / "submission.csv"
_r9_backup = _r9_work / "submission_before_round9_global_shift.csv"
_r9_candidate = _r9_work / "submission_round9_global_shift_candidate.csv"
_r9_manifest_path = _r9_work / "round9_global_shift_runtime_manifest.json"

if not _r9_np.isfinite(_r9_shift_ft) or _r9_shift_ft != -0.55:
    raise RuntimeError("Round 9 fail-closed: shift must be exactly -0.55 ft")
if not _r9_submission.is_file():
    raise RuntimeError("Round 9 fail-closed: base submission.csv is missing")
if _r9_backup.exists() or _r9_manifest_path.exists():
    raise RuntimeError("Round 9 fail-closed: correction cell is not re-entrant")

# Remove the scorable filename first. Any later failure leaves no submission.csv.
_r9_os.replace(_r9_submission, _r9_backup)

_r9_sample_candidates = [
    _R9Path("/kaggle/input/competitions/rogii-wellbore-geology-prediction/sample_submission.csv"),
    _R9Path("/kaggle/input/rogii-wellbore-geology-prediction/sample_submission.csv"),
    _r9_work / "sample_submission.csv",
]
_r9_sample_path = next(
    (path for path in _r9_sample_candidates if path.is_file()),
    None,
)
if _r9_sample_path is None:
    raise RuntimeError(
        "Round 9 fail-closed: sample_submission.csv is unavailable"
    )

_r9_base = _r9_pd.read_csv(_r9_backup)
_r9_sample = _r9_pd.read_csv(_r9_sample_path)
if list(_r9_base.columns) != ["id", "tvt"]:
    raise RuntimeError("Round 9 fail-closed: base columns must be id,tvt")
if list(_r9_sample.columns) != ["id", "tvt"]:
    raise RuntimeError("Round 9 fail-closed: sample columns must be id,tvt")
_r9_base["id"] = _r9_base["id"].astype(str)
_r9_sample_ids = _r9_sample["id"].astype(str).tolist()
if _r9_base["id"].duplicated().any():
    raise RuntimeError("Round 9 fail-closed: duplicate submission id")
if (
    len(_r9_base) != len(_r9_sample)
    or _r9_base["id"].tolist() != _r9_sample_ids
):
    raise RuntimeError(
        "Round 9 fail-closed: row count or id order differs from sample"
    )

_r9_base_tvt = _r9_pd.to_numeric(
    _r9_base["tvt"],
    errors="coerce",
).to_numpy(dtype=float)
if not _r9_np.isfinite(_r9_base_tvt).all():
    raise RuntimeError("Round 9 fail-closed: base tvt contains NaN/Inf")

_r9_out = _r9_base.copy()
_r9_out["tvt"] = _r9_base_tvt + _r9_shift_ft
_r9_out_tvt = _r9_out["tvt"].to_numpy(dtype=float)
_r9_delta = _r9_out_tvt - _r9_base_tvt
if not _r9_np.isfinite(_r9_out_tvt).all():
    raise RuntimeError("Round 9 fail-closed: shifted tvt contains NaN/Inf")
if not _r9_np.allclose(
    _r9_delta,
    _r9_shift_ft,
    rtol=0.0,
    atol=1e-12,
):
    raise RuntimeError(
        "Round 9 fail-closed: not every row moved by exactly -0.55 ft"
    )
if (
    len(_r9_out) != len(_r9_sample)
    or _r9_out["id"].tolist() != _r9_sample_ids
):
    raise RuntimeError(
        "Round 9 fail-closed: shifted row count or id order changed"
    )

_r9_out.to_csv(_r9_candidate, index=False)
_r9_bytes = _r9_candidate.read_bytes()
_r9_elapsed = float(_r9_time.perf_counter() - _r9_t0)
if _r9_elapsed >= 120.0:
    raise RuntimeError(
        f"Round 9 fail-closed: vectorized shift took "
        f"{_r9_elapsed:.3f}s >= 120s"
    )

_r9_manifest = {
    "status": "ok",
    "arm": "global_shift",
    "global_shift_ft": float(_r9_shift_ft),
    "u_definition": "u_i = 1 for every submission row",
    "u_rms": 1.0,
    "source_submission": str(_r9_backup),
    "output": str(_r9_submission),
    "sha256": _r9_hashlib.sha256(_r9_bytes).hexdigest(),
    "rows": int(len(_r9_out)),
    "applied_rows": int(len(_r9_out)),
    "changed_rows": int(_r9_np.count_nonzero(_r9_delta != 0.0)),
    "min_delta_ft": float(_r9_np.min(_r9_delta)),
    "max_delta_ft": float(_r9_np.max(_r9_delta)),
    "delta_rms_ft": float(_r9_np.sqrt(_r9_np.mean(_r9_delta ** 2))),
    "elapsed_seconds": _r9_elapsed,
    "pushed": False,
    "submitted": False,
}
_r9_manifest_path.write_text(
    _r9_json.dumps(_r9_manifest, indent=2, sort_keys=True) + "\n",
    encoding="utf-8",
)
_r9_os.replace(_r9_candidate, _r9_submission)
print("Round 9 global shift OK", _r9_manifest, flush=True)
'''
    return source.replace("__SHIFT_LITERAL__", repr(float(shift_ft)))


S1_RUNTIME_CELL = r'''# 【我们的改动】S1 shell: per-well normalized-MD ramp, c=+1.0.
# Sole appended cell. It reads only MD/TVT_input from hidden test inputs and
# applies a globally centered, unit-RMS shape to every submission row.
import hashlib as _s1_hashlib
import json as _s1_json
import os as _s1_os
import time as _s1_time
from pathlib import Path as _S1Path

import numpy as _s1_np
import pandas as _s1_pd

_s1_t0 = _s1_time.perf_counter()
_s1_c = 1.0
_s1_kaggle_work = _S1Path("/kaggle/working")
_s1_work = (
    _s1_kaggle_work
    if _s1_kaggle_work.is_dir() and _S1Path("/kaggle/input").is_dir()
    else _S1Path.cwd()
)
_s1_submission = _s1_work / "submission.csv"
_s1_backup = _s1_work / "submission_before_s1_shape.csv"
_s1_candidate = _s1_work / "submission_s1_candidate.csv"
_s1_manifest_path = _s1_work / "shape_probe_runtime_manifest.json"

if _s1_c != 1.0:
    raise RuntimeError("S1 fail-closed: preregistered c must be +1.0")
if not _s1_submission.is_file():
    raise RuntimeError("S1 fail-closed: base submission.csv is missing")
if _s1_backup.exists() or _s1_manifest_path.exists():
    raise RuntimeError("S1 fail-closed: shape cell is not re-entrant")

_s1_os.replace(_s1_submission, _s1_backup)

def _s1_find_data_root():
    candidates = []
    if "CFG" in globals() and hasattr(CFG, "dataset_path"):
        candidates.append(_S1Path(CFG.dataset_path))
    if "_safe_competition_data_root" in globals():
        try:
            candidates.append(_S1Path(_safe_competition_data_root()))
        except Exception:
            pass
    candidates.extend([
        _S1Path("/kaggle/input/competitions/rogii-wellbore-geology-prediction"),
        _S1Path("/kaggle/input/rogii-wellbore-geology-prediction"),
        _S1Path.cwd() / "data" / "raw",
    ])
    for candidate in candidates:
        if (candidate / "test").is_dir():
            return candidate
    raise RuntimeError("S1 fail-closed: competition test directory unavailable")

_s1_data_root = _s1_find_data_root()
_s1_sample_candidates = [
    _S1Path("/kaggle/input/competitions/rogii-wellbore-geology-prediction/sample_submission.csv"),
    _S1Path("/kaggle/input/rogii-wellbore-geology-prediction/sample_submission.csv"),
    _s1_data_root / "sample_submission.csv",
    _s1_work / "sample_submission.csv",
]
_s1_sample_path = next(
    (path for path in _s1_sample_candidates if path.is_file()),
    None,
)
if _s1_sample_path is None:
    raise RuntimeError("S1 fail-closed: sample_submission.csv unavailable")

_s1_base = _s1_pd.read_csv(_s1_backup)
_s1_sample = _s1_pd.read_csv(_s1_sample_path)
if list(_s1_base.columns) != ["id", "tvt"]:
    raise RuntimeError("S1 fail-closed: base columns must be id,tvt")
if list(_s1_sample.columns) != ["id", "tvt"]:
    raise RuntimeError("S1 fail-closed: sample columns must be id,tvt")
_s1_base["id"] = _s1_base["id"].astype(str)
_s1_sample_ids = _s1_sample["id"].astype(str).tolist()
if _s1_base["id"].duplicated().any():
    raise RuntimeError("S1 fail-closed: duplicate submission id")
if (
    len(_s1_base) != len(_s1_sample)
    or _s1_base["id"].tolist() != _s1_sample_ids
):
    raise RuntimeError("S1 fail-closed: row count or id order mismatch")

_s1_base_tvt = _s1_pd.to_numeric(
    _s1_base["tvt"],
    errors="coerce",
).to_numpy(dtype=float)
if not _s1_np.isfinite(_s1_base_tvt).all():
    raise RuntimeError("S1 fail-closed: base tvt contains NaN/Inf")

_s1_positions = {}
for position, rid in enumerate(_s1_sample_ids):
    try:
        wid, row_text = rid.rsplit("_", 1)
        row_index = int(row_text)
    except Exception as exc:
        raise RuntimeError(f"S1 fail-closed: invalid id {rid!r}") from exc
    if len(wid) != 8 or row_index < 0:
        raise RuntimeError(f"S1 fail-closed: invalid id {rid!r}")
    _s1_positions.setdefault(wid, []).append((position, row_index))

_s1_t = _s1_np.full(len(_s1_base), _s1_np.nan, dtype=float)
_s1_well_rows = {}
for wid, pairs in _s1_positions.items():
    hw_path = _s1_data_root / "test" / f"{wid}__horizontal_well.csv"
    if not hw_path.is_file():
        raise RuntimeError(f"S1 fail-closed: missing horizontal file for {wid}")
    hw = _s1_pd.read_csv(hw_path, usecols=["MD", "TVT_input"])
    positions = _s1_np.asarray([pair[0] for pair in pairs], dtype=int)
    row_indices = _s1_np.asarray([pair[1] for pair in pairs], dtype=int)
    if len(_s1_np.unique(row_indices)) != len(row_indices):
        raise RuntimeError(f"S1 fail-closed: duplicate row index for {wid}")
    if (
        row_indices.min(initial=0) < 0
        or row_indices.max(initial=-1) >= len(hw)
    ):
        raise RuntimeError(f"S1 fail-closed: row index outside {wid}")
    md = _s1_pd.to_numeric(
        hw.iloc[row_indices]["MD"],
        errors="coerce",
    ).to_numpy(dtype=float)
    tvt_input = _s1_pd.to_numeric(
        hw.iloc[row_indices]["TVT_input"],
        errors="coerce",
    ).to_numpy(dtype=float)
    if not _s1_np.isfinite(md).all():
        raise RuntimeError(f"S1 fail-closed: non-finite MD for {wid}")
    if _s1_np.isfinite(tvt_input).any():
        raise RuntimeError(
            f"S1 fail-closed: submitted rows are not all evaluation rows for {wid}"
        )
    md_min = float(_s1_np.min(md))
    md_max = float(_s1_np.max(md))
    if not _s1_np.isfinite(md_max - md_min) or md_max <= md_min:
        raise RuntimeError(f"S1 fail-closed: zero MD span for {wid}")
    _s1_t[positions] = (md - md_min) / (md_max - md_min)
    _s1_well_rows[wid] = int(len(positions))

if not _s1_np.isfinite(_s1_t).all():
    raise RuntimeError("S1 fail-closed: not every submission row received t")
_s1_u_raw = _s1_t - float(_s1_np.mean(_s1_t))
_s1_rms_raw = float(_s1_np.sqrt(_s1_np.mean(_s1_u_raw ** 2)))
if not _s1_np.isfinite(_s1_rms_raw) or _s1_rms_raw <= 0.0:
    raise RuntimeError("S1 fail-closed: raw shape RMS is invalid")
_s1_u = _s1_u_raw / _s1_rms_raw
_s1_mean_u = float(_s1_np.mean(_s1_u))
_s1_rms_u = float(_s1_np.sqrt(_s1_np.mean(_s1_u ** 2)))
if abs(_s1_rms_u - 1.0) >= 1e-9:
    raise RuntimeError(f"S1 fail-closed: rms(u)={_s1_rms_u!r}")
if abs(_s1_mean_u) >= 1e-9:
    raise RuntimeError(f"S1 fail-closed: mean(u)={_s1_mean_u!r}")

_s1_out = _s1_base.copy()
_s1_out["tvt"] = _s1_base_tvt + _s1_c * _s1_u
_s1_out_tvt = _s1_out["tvt"].to_numpy(dtype=float)
_s1_delta = _s1_out_tvt - _s1_base_tvt
if not _s1_np.isfinite(_s1_out_tvt).all():
    raise RuntimeError("S1 fail-closed: output contains NaN/Inf")
if not _s1_np.allclose(_s1_delta, _s1_c * _s1_u, rtol=0.0, atol=1e-9):
    raise RuntimeError("S1 fail-closed: shape was not applied to every row")
if (
    len(_s1_out) != len(_s1_sample)
    or _s1_out["id"].tolist() != _s1_sample_ids
):
    raise RuntimeError("S1 fail-closed: output row count or id order changed")
_s1_delta_rms = float(_s1_np.sqrt(_s1_np.mean(_s1_delta ** 2)))
if abs(_s1_delta_rms - abs(_s1_c)) >= 1e-9:
    raise RuntimeError(f"S1 fail-closed: delta RMS={_s1_delta_rms!r}")

_s1_out.to_csv(_s1_candidate, index=False)
_s1_bytes = _s1_candidate.read_bytes()
_s1_elapsed = float(_s1_time.perf_counter() - _s1_t0)
if _s1_elapsed >= 120.0:
    raise RuntimeError(f"S1 fail-closed: elapsed {_s1_elapsed:.3f}s >= 120s")

_s1_manifest = {
    "status": "ok",
    "shape": "S1_md_ramp",
    "c": float(_s1_c),
    "rms_u_raw": _s1_rms_raw,
    "mean_u": _s1_mean_u,
    "rms_u": _s1_rms_u,
    "delta_rms_ft": _s1_delta_rms,
    "rows": int(len(_s1_out)),
    "applied_rows": int(len(_s1_out)),
    "changed_rows": int(_s1_np.count_nonzero(_s1_delta != 0.0)),
    "wells": int(len(_s1_positions)),
    "well_rows": _s1_well_rows,
    "read_split": "test",
    "read_columns": ["MD", "TVT_input"],
    "truth_columns_read": [],
    "source_submission": str(_s1_backup),
    "output": str(_s1_submission),
    "sha256": _s1_hashlib.sha256(_s1_bytes).hexdigest(),
    "elapsed_seconds": _s1_elapsed,
    "pushed": False,
    "submitted": False,
}
_s1_manifest_path.write_text(
    _s1_json.dumps(_s1_manifest, indent=2, sort_keys=True) + "\n",
    encoding="utf-8",
)
_s1_os.replace(_s1_candidate, _s1_submission)
print("S1 shape probe OK", _s1_manifest, flush=True)
'''


S2_RUNTIME_CELL = r'''# 【我们的改动】S2 shell: bend shrinkage orthogonal to constant and S1.
# Sole appended cell. It reads only MD/TVT_input from hidden test inputs,
# fits the last K=min(200,n_known) prefix rows, then applies c=+1.0.
import hashlib as _s2_hashlib
import json as _s2_json
import os as _s2_os
import time as _s2_time
from pathlib import Path as _S2Path

import numpy as _s2_np
import pandas as _s2_pd

_s2_t0 = _s2_time.perf_counter()
_s2_c = 1.0
_s2_kaggle_work = _S2Path("/kaggle/working")
_s2_work = (
    _s2_kaggle_work
    if _s2_kaggle_work.is_dir() and _S2Path("/kaggle/input").is_dir()
    else _S2Path.cwd()
)
_s2_submission = _s2_work / "submission.csv"
_s2_backup = _s2_work / "submission_before_s2_shape.csv"
_s2_candidate = _s2_work / "submission_s2_candidate.csv"
_s2_manifest_path = _s2_work / "shape_probe_runtime_manifest.json"

if _s2_c != 1.0:
    raise RuntimeError("S2 fail-closed: preregistered c must be +1.0")
if not _s2_submission.is_file():
    raise RuntimeError("S2 fail-closed: base submission.csv is missing")
if _s2_backup.exists() or _s2_manifest_path.exists():
    raise RuntimeError("S2 fail-closed: shape cell is not re-entrant")

_s2_os.replace(_s2_submission, _s2_backup)

def _s2_find_data_root():
    candidates = []
    if "CFG" in globals() and hasattr(CFG, "dataset_path"):
        candidates.append(_S2Path(CFG.dataset_path))
    if "_safe_competition_data_root" in globals():
        try:
            candidates.append(_S2Path(_safe_competition_data_root()))
        except Exception:
            pass
    candidates.extend([
        _S2Path("/kaggle/input/competitions/rogii-wellbore-geology-prediction"),
        _S2Path("/kaggle/input/rogii-wellbore-geology-prediction"),
        _S2Path.cwd() / "data" / "raw",
    ])
    for candidate in candidates:
        if (candidate / "test").is_dir():
            return candidate
    raise RuntimeError("S2 fail-closed: competition test directory unavailable")

_s2_data_root = _s2_find_data_root()
_s2_sample_candidates = [
    _S2Path("/kaggle/input/competitions/rogii-wellbore-geology-prediction/sample_submission.csv"),
    _S2Path("/kaggle/input/rogii-wellbore-geology-prediction/sample_submission.csv"),
    _s2_data_root / "sample_submission.csv",
    _s2_work / "sample_submission.csv",
]
_s2_sample_path = next(
    (path for path in _s2_sample_candidates if path.is_file()),
    None,
)
if _s2_sample_path is None:
    raise RuntimeError("S2 fail-closed: sample_submission.csv unavailable")

_s2_base = _s2_pd.read_csv(_s2_backup)
_s2_sample = _s2_pd.read_csv(_s2_sample_path)
if list(_s2_base.columns) != ["id", "tvt"]:
    raise RuntimeError("S2 fail-closed: base columns must be id,tvt")
if list(_s2_sample.columns) != ["id", "tvt"]:
    raise RuntimeError("S2 fail-closed: sample columns must be id,tvt")
_s2_base["id"] = _s2_base["id"].astype(str)
_s2_sample_ids = _s2_sample["id"].astype(str).tolist()
if _s2_base["id"].duplicated().any():
    raise RuntimeError("S2 fail-closed: duplicate submission id")
if (
    len(_s2_base) != len(_s2_sample)
    or _s2_base["id"].tolist() != _s2_sample_ids
):
    raise RuntimeError("S2 fail-closed: row count or id order mismatch")

_s2_base_tvt = _s2_pd.to_numeric(
    _s2_base["tvt"],
    errors="coerce",
).to_numpy(dtype=float)
if not _s2_np.isfinite(_s2_base_tvt).all():
    raise RuntimeError("S2 fail-closed: base tvt contains NaN/Inf")

_s2_positions = {}
for position, rid in enumerate(_s2_sample_ids):
    try:
        wid, row_text = rid.rsplit("_", 1)
        row_index = int(row_text)
    except Exception as exc:
        raise RuntimeError(f"S2 fail-closed: invalid id {rid!r}") from exc
    if len(wid) != 8 or row_index < 0:
        raise RuntimeError(f"S2 fail-closed: invalid id {rid!r}")
    _s2_positions.setdefault(wid, []).append((position, row_index))

_s2_t = _s2_np.full(len(_s2_base), _s2_np.nan, dtype=float)
_s2_line = _s2_np.full(len(_s2_base), _s2_np.nan, dtype=float)
_s2_prefix_rows = {}
_s2_well_rows = {}
for wid, pairs in _s2_positions.items():
    hw_path = _s2_data_root / "test" / f"{wid}__horizontal_well.csv"
    if not hw_path.is_file():
        raise RuntimeError(f"S2 fail-closed: missing horizontal file for {wid}")
    hw = _s2_pd.read_csv(hw_path, usecols=["MD", "TVT_input"])
    all_md = _s2_pd.to_numeric(hw["MD"], errors="coerce").to_numpy(dtype=float)
    all_tvt_input = _s2_pd.to_numeric(
        hw["TVT_input"],
        errors="coerce",
    ).to_numpy(dtype=float)
    positions = _s2_np.asarray([pair[0] for pair in pairs], dtype=int)
    row_indices = _s2_np.asarray([pair[1] for pair in pairs], dtype=int)
    if len(_s2_np.unique(row_indices)) != len(row_indices):
        raise RuntimeError(f"S2 fail-closed: duplicate row index for {wid}")
    if (
        row_indices.min(initial=0) < 0
        or row_indices.max(initial=-1) >= len(hw)
    ):
        raise RuntimeError(f"S2 fail-closed: row index outside {wid}")
    md_eval = all_md[row_indices]
    tvt_eval = all_tvt_input[row_indices]
    if not _s2_np.isfinite(md_eval).all():
        raise RuntimeError(f"S2 fail-closed: non-finite evaluation MD for {wid}")
    if _s2_np.isfinite(tvt_eval).any():
        raise RuntimeError(
            f"S2 fail-closed: submitted rows are not all evaluation rows for {wid}"
        )

    md_min = float(_s2_np.min(md_eval))
    md_max = float(_s2_np.max(md_eval))
    if not _s2_np.isfinite(md_max - md_min) or md_max <= md_min:
        raise RuntimeError(f"S2 fail-closed: zero MD span for {wid}")
    _s2_t[positions] = (md_eval - md_min) / (md_max - md_min)

    known_positions = _s2_np.flatnonzero(
        _s2_np.isfinite(all_md) & _s2_np.isfinite(all_tvt_input)
    )
    k = min(200, int(len(known_positions)))
    if k < 2:
        raise RuntimeError(f"S2 fail-closed: fewer than 2 known rows for {wid}")
    known_positions = known_positions[-k:]
    x = all_md[known_positions]
    y = all_tvt_input[known_positions]
    x_mean = float(_s2_np.mean(x))
    y_mean = float(_s2_np.mean(y))
    x_centered = x - x_mean
    denom = float(_s2_np.dot(x_centered, x_centered))
    if not _s2_np.isfinite(denom) or denom <= 0.0:
        raise RuntimeError(f"S2 fail-closed: prefix MD rank failure for {wid}")
    slope = float(_s2_np.dot(x_centered, y - y_mean) / denom)
    line_eval = y_mean + slope * (md_eval - x_mean)
    if not _s2_np.isfinite(line_eval).all():
        raise RuntimeError(f"S2 fail-closed: non-finite prefix line for {wid}")
    _s2_line[positions] = line_eval
    _s2_prefix_rows[wid] = int(k)
    _s2_well_rows[wid] = int(len(positions))

if not _s2_np.isfinite(_s2_t).all():
    raise RuntimeError("S2 fail-closed: not every submission row received t")
if not _s2_np.isfinite(_s2_line).all():
    raise RuntimeError("S2 fail-closed: not every submission row received L_w")

# Reconstruct S1 exactly inside this cell for Gram-Schmidt.
_s2_s1_raw = _s2_t - float(_s2_np.mean(_s2_t))
_s2_s1_rms_raw = float(
    _s2_np.sqrt(_s2_np.mean(_s2_s1_raw ** 2))
)
if not _s2_np.isfinite(_s2_s1_rms_raw) or _s2_s1_rms_raw <= 0.0:
    raise RuntimeError("S2 fail-closed: S1 raw RMS is invalid")
_s2_u_s1 = _s2_s1_raw / _s2_s1_rms_raw

_s2_v_raw = _s2_base_tvt - _s2_line
_s2_v1 = _s2_v_raw - float(_s2_np.mean(_s2_v_raw))
_s2_projection = float(_s2_np.mean(_s2_v1 * _s2_u_s1))
_s2_v2 = _s2_v1 - _s2_projection * _s2_u_s1
_s2_rms_raw = float(_s2_np.sqrt(_s2_np.mean(_s2_v2 ** 2)))
if not _s2_np.isfinite(_s2_rms_raw) or _s2_rms_raw <= 0.0:
    raise RuntimeError("S2 fail-closed: orthogonal raw RMS is invalid")
_s2_u = _s2_v2 / _s2_rms_raw
_s2_mean_u = float(_s2_np.mean(_s2_u))
_s2_rms_u = float(_s2_np.sqrt(_s2_np.mean(_s2_u ** 2)))
_s2_dot_s1 = float(_s2_np.mean(_s2_u * _s2_u_s1))
if abs(_s2_rms_u - 1.0) >= 1e-9:
    raise RuntimeError(f"S2 fail-closed: rms(u)={_s2_rms_u!r}")
if abs(_s2_mean_u) >= 1e-9:
    raise RuntimeError(f"S2 fail-closed: mean(u)={_s2_mean_u!r}")
if abs(_s2_dot_s1) >= 1e-9:
    raise RuntimeError(f"S2 fail-closed: <u_S2,u_S1>/n={_s2_dot_s1!r}")

_s2_out = _s2_base.copy()
_s2_out["tvt"] = _s2_base_tvt + _s2_c * _s2_u
_s2_out_tvt = _s2_out["tvt"].to_numpy(dtype=float)
_s2_delta = _s2_out_tvt - _s2_base_tvt
if not _s2_np.isfinite(_s2_out_tvt).all():
    raise RuntimeError("S2 fail-closed: output contains NaN/Inf")
if not _s2_np.allclose(_s2_delta, _s2_c * _s2_u, rtol=0.0, atol=1e-9):
    raise RuntimeError("S2 fail-closed: shape was not applied to every row")
if (
    len(_s2_out) != len(_s2_sample)
    or _s2_out["id"].tolist() != _s2_sample_ids
):
    raise RuntimeError("S2 fail-closed: output row count or id order changed")
_s2_delta_rms = float(_s2_np.sqrt(_s2_np.mean(_s2_delta ** 2)))
if abs(_s2_delta_rms - abs(_s2_c)) >= 1e-9:
    raise RuntimeError(f"S2 fail-closed: delta RMS={_s2_delta_rms!r}")

_s2_out.to_csv(_s2_candidate, index=False)
_s2_bytes = _s2_candidate.read_bytes()
_s2_elapsed = float(_s2_time.perf_counter() - _s2_t0)
if _s2_elapsed >= 120.0:
    raise RuntimeError(f"S2 fail-closed: elapsed {_s2_elapsed:.3f}s >= 120s")

_s2_manifest = {
    "status": "ok",
    "shape": "S2_bend_shrink",
    "c": float(_s2_c),
    "prefix_k_rule": "K=min(200,n_known) using final known rows",
    "prefix_rows_by_well": _s2_prefix_rows,
    "rms_v_raw": float(_s2_np.sqrt(_s2_np.mean(_s2_v_raw ** 2))),
    "s1_rms_u_raw": _s2_s1_rms_raw,
    "projection_on_s1_before_removal": _s2_projection,
    "rms_u_raw": _s2_rms_raw,
    "mean_u": _s2_mean_u,
    "rms_u": _s2_rms_u,
    "dot_u_s1_over_n": _s2_dot_s1,
    "delta_rms_ft": _s2_delta_rms,
    "rows": int(len(_s2_out)),
    "applied_rows": int(len(_s2_out)),
    "changed_rows": int(_s2_np.count_nonzero(_s2_delta != 0.0)),
    "wells": int(len(_s2_positions)),
    "well_rows": _s2_well_rows,
    "read_split": "test",
    "read_columns": ["MD", "TVT_input"],
    "truth_columns_read": [],
    "source_submission": str(_s2_backup),
    "output": str(_s2_submission),
    "sha256": _s2_hashlib.sha256(_s2_bytes).hexdigest(),
    "elapsed_seconds": _s2_elapsed,
    "pushed": False,
    "submitted": False,
}
_s2_manifest_path.write_text(
    _s2_json.dumps(_s2_manifest, indent=2, sort_keys=True) + "\n",
    encoding="utf-8",
)
_s2_os.replace(_s2_candidate, _s2_submission)
print("S2 shape probe OK", _s2_manifest, flush=True)
'''


def smoke_test_runtime_cell(
    source: str,
    expected_manifest_name: str,
) -> dict[str, Any]:
    compile(source, "<round9-runtime-cell>", "exec")
    if not VISIBLE_BASE_SUBMISSION.is_file():
        raise RuntimeError("visible base submission is unavailable")
    if not VISIBLE_SAMPLE.is_file():
        raise RuntimeError("visible sample submission is unavailable")
    with tempfile.TemporaryDirectory(prefix="rogii-round9-smoke-") as tmp:
        tmp_path = Path(tmp)
        shutil.copy2(VISIBLE_BASE_SUBMISSION, tmp_path / "submission.csv")
        shutil.copy2(VISIBLE_SAMPLE, tmp_path / "sample_submission.csv")
        namespace: dict[str, Any] = {
            "CFG": SimpleNamespace(dataset_path=VISIBLE_DATA_ROOT),
        }
        previous_cwd = Path.cwd()
        try:
            os.chdir(tmp_path)
            exec(compile(source, "<round9-runtime-cell>", "exec"), namespace)
        finally:
            os.chdir(previous_cwd)
        manifest_path = tmp_path / expected_manifest_name
        if not manifest_path.is_file():
            raise RuntimeError(
                f"smoke test did not create {expected_manifest_name}"
            )
        if not (tmp_path / "submission.csv").is_file():
            raise RuntimeError("smoke test did not restore submission.csv")
        manifest = load_json(manifest_path)
        if manifest.get("status") != "ok":
            raise RuntimeError(f"smoke test failed: {manifest!r}")
        return manifest


def build_shift_draws(
    source_nb: dict[str, Any],
    source_meta: dict[str, Any],
    source_sha: str,
    preflight: dict[str, Any],
) -> list[dict[str, Any]]:
    source = shift_runtime_cell(SHIFT_FT)
    smoke = smoke_test_runtime_cell(
        source,
        "round9_global_shift_runtime_manifest.json",
    )
    if smoke["rows"] != smoke["applied_rows"]:
        raise RuntimeError("visible shift smoke test did not apply to all rows")
    if smoke["changed_rows"] != smoke["rows"]:
        raise RuntimeError("visible shift smoke test did not change all rows")
    if abs(smoke["delta_rms_ft"] - abs(SHIFT_FT)) >= 1e-12:
        raise RuntimeError("visible shift smoke test has wrong delta RMS")

    manifests: list[dict[str, Any]] = []
    for draw, kernel_id, title in SHIFT_KERNELS:
        output_dir = SHIFT_ROOT / f"draw_{draw}"
        notebook = copy.deepcopy(source_nb)
        notebook["cells"].append(code_cell(source))
        if notebook["cells"][:-1] != source_nb["cells"]:
            raise RuntimeError(f"shift draw {draw}: source cells changed")

        metadata = copy.deepcopy(source_meta)
        metadata["id"] = kernel_id
        metadata["title"] = title
        metadata["code_file"] = f"{kernel_id.split('/')[-1]}.ipynb"
        fidelity = fidelity_report(source_meta, metadata)
        notebook_path, metadata_path = write_kernel(
            output_dir,
            notebook,
            metadata,
        )
        manifest = {
            "arm": "global_shift_a=-0.55",
            "draw": draw,
            "independent_kernel_id": kernel_id,
            "source_kernel_ref": SOURCE_KERNEL_REF,
            "source_kernel_version": SOURCE_KERNEL_VERSION,
            "source_script_version_id": SOURCE_SCRIPT_VERSION_ID,
            "source_notebook": str(SOURCE_NOTEBOOK.relative_to(ROOT)),
            "source_notebook_sha256": source_sha,
            "source_cells": EXPECTED_SOURCE_CELLS,
            "source_code_cells": EXPECTED_SOURCE_CODE_CELLS,
            "source_cells_canonical_sha256": canonical_sha(
                source_nb["cells"]
            ),
            "source_cells_unchanged": notebook["cells"][:-1]
            == source_nb["cells"],
            "appended_cells": 1,
            "built_cells": len(notebook["cells"]),
            "built_code_cells": EXPECTED_SOURCE_CODE_CELLS + 1,
            "change_list": [
                "append one fail-closed vectorized postprocessor cell",
                "add -0.55 ft to every submission row",
            ],
            "global_shift_ft": SHIFT_FT,
            "preflight_gate": preflight,
            "visible_smoke_test": smoke,
            "built_notebook": str(notebook_path.relative_to(ROOT)),
            "built_notebook_sha256": sha256_bytes(
                notebook_path.read_bytes()
            ),
            "built_metadata": str(metadata_path.relative_to(ROOT)),
            "built_metadata_sha256": sha256_bytes(
                metadata_path.read_bytes()
            ),
            "metadata_fidelity": fidelity,
            "estimated_runtime_increment": (
                "<2 min; vectorized arithmetic only"
            ),
            "runtime_gate_seconds": RUNTIME_GATE_SECONDS,
            "pushed": False,
            "kernel_version": None,
            "script_version_id": None,
            "submitted": False,
            "submission_id": None,
            "submitted_at_utc": None,
            "public_score": None,
        }
        write_json(output_dir / "build-manifest.json", manifest)
        manifests.append(manifest)

    notebook_shas = {
        manifest["built_notebook_sha256"] for manifest in manifests
    }
    if len(notebook_shas) != 1:
        raise RuntimeError("four shift notebooks are not byte-identical")
    return manifests


def build_shape_shell(
    *,
    source_nb: dict[str, Any],
    source_meta: dict[str, Any],
    source_sha: str,
    shape: str,
    runtime_source: str,
    kernel_id: str,
    title: str,
    output_dir: Path,
) -> dict[str, Any]:
    smoke = smoke_test_runtime_cell(
        runtime_source,
        "shape_probe_runtime_manifest.json",
    )
    if smoke["rows"] != smoke["applied_rows"]:
        raise RuntimeError(f"{shape}: smoke test did not apply to all rows")
    if abs(smoke["rms_u"] - 1.0) >= 1e-9:
        raise RuntimeError(f"{shape}: smoke test unit-RMS gate failed")
    if abs(smoke["mean_u"]) >= 1e-9:
        raise RuntimeError(f"{shape}: smoke test mean gate failed")
    if shape == "S2_bend_shrink" and abs(smoke["dot_u_s1_over_n"]) >= 1e-9:
        raise RuntimeError(f"{shape}: smoke test S1 orthogonality failed")

    notebook = copy.deepcopy(source_nb)
    notebook["cells"].append(code_cell(runtime_source))
    if notebook["cells"][:-1] != source_nb["cells"]:
        raise RuntimeError(f"{shape}: source cells changed")

    metadata = copy.deepcopy(source_meta)
    metadata["id"] = kernel_id
    metadata["title"] = title
    metadata["code_file"] = f"{kernel_id.split('/')[-1]}.ipynb"
    fidelity = fidelity_report(source_meta, metadata)
    notebook_path, metadata_path = write_kernel(
        output_dir,
        notebook,
        metadata,
    )

    manifest = {
        "shape": shape,
        "c": SHAPE_C,
        "source_kernel_ref": SOURCE_KERNEL_REF,
        "source_kernel_version": SOURCE_KERNEL_VERSION,
        "source_script_version_id": SOURCE_SCRIPT_VERSION_ID,
        "source_notebook": str(SOURCE_NOTEBOOK.relative_to(ROOT)),
        "source_notebook_sha256": source_sha,
        "source_cells": EXPECTED_SOURCE_CELLS,
        "source_code_cells": EXPECTED_SOURCE_CODE_CELLS,
        "source_cells_unchanged": notebook["cells"][:-1]
        == source_nb["cells"],
        "appended_cells": 1,
        "built_cells": len(notebook["cells"]),
        "built_code_cells": EXPECTED_SOURCE_CODE_CELLS + 1,
        "normalization_scope": "all submission rows inside the kernel",
        "fail_closed_gates": {
            "abs_rms_u_minus_1_lt": 1e-9,
            "abs_mean_u_lt": 1e-9,
            "abs_dot_u_s2_s1_over_n_lt": (
                1e-9 if shape == "S2_bend_shrink" else None
            ),
            "sample_row_count_and_id_order": True,
            "finite_output": True,
            "applied_rows_equals_submission_rows": True,
            "truth_columns_read": [],
        },
        "runtime_manifest_fields": {
            "rms_u_raw": (
                "computed on the hidden submission rows at runtime"
            ),
            "applied_rows": (
                "computed and asserted equal to all submission rows"
            ),
            "elapsed_seconds": "computed at runtime and must be <120",
        },
        "visible_smoke_test": smoke,
        "built_notebook": str(notebook_path.relative_to(ROOT)),
        "built_notebook_sha256": sha256_bytes(notebook_path.read_bytes()),
        "built_metadata": str(metadata_path.relative_to(ROOT)),
        "built_metadata_sha256": sha256_bytes(metadata_path.read_bytes()),
        "metadata_fidelity": fidelity,
        "estimated_runtime_increment": (
            "<2 min; vectorized postprocessing and small per-well CSV reads"
        ),
        "runtime_gate_seconds": RUNTIME_GATE_SECONDS,
        "pushed": False,
        "kernel_version": None,
        "script_version_id": None,
        "submitted": False,
        "submission_id": None,
        "public_score": None,
        "confidence": ">0.999 for visible smoke-test invariants",
        "falsifier": (
            "A hidden run fails any unit-RMS/centering/orthogonality, "
            "row-order, finite-value, all-row-application, or runtime gate."
        ),
    }
    write_json(output_dir / "build-manifest.json", manifest)
    return manifest


def build_ledger(
    preflight: dict[str, Any],
    shift_manifests: list[dict[str, Any]],
) -> dict[str, Any]:
    draws: list[dict[str, Any]] = []
    for manifest in shift_manifests:
        draws.append(
            {
                "order": manifest["draw"],
                "arm": "global shift a=-0.55",
                "kernel_ref": manifest["independent_kernel_id"],
                "kernel_version": None,
                "script_version_id": None,
                "independent_run": True,
                "global_shift_ft": SHIFT_FT,
                "submission_confirmed": False,
                "submission_id": None,
                "submitted_at_utc": None,
                "confirmation": None,
                "official_status": None,
                "public_score": None,
                "score_readout_deferred": True,
            }
        )
    draws.append(
        {
            "order": 5,
            "arm": "exact-BYOD control unchanged",
            "kernel_ref": SOURCE_KERNEL_REF,
            "kernel_version": SOURCE_KERNEL_VERSION,
            "script_version_id": SOURCE_SCRIPT_VERSION_ID,
            "independent_hidden_rerun": True,
            "submission_confirmed": False,
            "submission_id": None,
            "submitted_at_utc": None,
            "confirmation": None,
            "official_status": None,
            "public_score": None,
            "score_readout_deferred": True,
        }
    )
    ledger = {
        "date_utc": "2026-07-31",
        "authorization": {
            "scope": (
                "exactly five Kaggle competition draws on 2026-07-31 UTC"
            ),
            "source": (
                "docs/HANDOFF_codex_round9_2026-07-31.md section 0 and "
                "the user's instruction to confirm submission without "
                "monitoring score completion"
            ),
            "composition": (
                "four independent a=-0.55 runs plus one unchanged "
                "exact-BYOD control rerun"
            ),
            "expires": "2026-07-31T23:59:59Z",
            "does_not_authorize": [
                "quota probing",
                "any later-day submission",
                "final-slot selection",
                "C-lockbox identity or label access",
                "public upload or publication",
            ],
        },
        "preflight_gate": preflight,
        "score_monitoring": False,
        "score_dependent_work": "DEFERRED_UNTIL_USER_REPORTS_SCORES_READY",
        "draws": draws,
        "shift_notebook_sha256": sorted(
            {
                manifest["built_notebook_sha256"]
                for manifest in shift_manifests
            }
        ),
        "metadata_fidelity_fields": list(METADATA_FIDELITY_FIELDS),
        "submissions_confirmed": 0,
        "public_scores_recorded": False,
        "final_slots_changed_on_kaggle": False,
    }
    write_json(LEDGER_PATH, ledger)
    return ledger


def main() -> None:
    source_nb, source_meta, source_sha = source_bundle()
    preflight = preflight_p1_all_rows()
    shift_manifests = build_shift_draws(
        source_nb,
        source_meta,
        source_sha,
        preflight,
    )
    s1_manifest = build_shape_shell(
        source_nb=source_nb,
        source_meta=source_meta,
        source_sha=source_sha,
        shape="S1_md_ramp",
        runtime_source=S1_RUNTIME_CELL,
        kernel_id=S1_KERNEL[0],
        title=S1_KERNEL[1],
        output_dir=SHAPE_ROOT / "s1_md_ramp",
    )
    s2_manifest = build_shape_shell(
        source_nb=source_nb,
        source_meta=source_meta,
        source_sha=source_sha,
        shape="S2_bend_shrink",
        runtime_source=S2_RUNTIME_CELL,
        kernel_id=S2_KERNEL[0],
        title=S2_KERNEL[1],
        output_dir=SHAPE_ROOT / "s2_bend_shrink",
    )
    ledger = build_ledger(preflight, shift_manifests)
    summary = {
        "preflight": preflight,
        "shift_draws": [
            {
                "draw": manifest["draw"],
                "kernel": manifest["independent_kernel_id"],
                "notebook_sha256": manifest["built_notebook_sha256"],
            }
            for manifest in shift_manifests
        ],
        "s1": {
            "notebook": s1_manifest["built_notebook"],
            "sha256": s1_manifest["built_notebook_sha256"],
            "pushed": s1_manifest["pushed"],
        },
        "s2": {
            "notebook": s2_manifest["built_notebook"],
            "sha256": s2_manifest["built_notebook_sha256"],
            "pushed": s2_manifest["pushed"],
        },
        "ledger": str(LEDGER_PATH.relative_to(ROOT)),
        "submissions_confirmed": ledger["submissions_confirmed"],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
