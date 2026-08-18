#!/usr/bin/env python3
"""Build the Round-8 D-4 post-hoc well-correction notebook shell.

The builder preserves every source notebook cell and appends exactly one
vectorized, fail-closed correction cell.  It never pushes or submits anything.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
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
ALLOWED_FEATURES = {"delta_rmse_vs_base", "delta_p95_vs_base"}
METADATA_FIDELITY_FIELDS = (
    "docker_image",
    "enable_gpu",
    "dataset_sources",
    "kernel_sources",
)

DEFAULT_OUTPUT_DIR = (
    ROOT / "docs" / "control_runs" / "2026-07-30" / "d4_well_correction_shell"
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


def validate_coefficients(payload: dict[str, Any]) -> str:
    status = str(payload.get("status", ""))
    if status == "PENDING_CLAUDE_LOOCV":
        return "shell_only_pending_coefficients"
    if status == "GATE_FAILED":
        return "shell_only_gate_failed_do_not_push"
    if status != "APPROVED_LOOCV":
        raise ValueError(f"unsupported coefficient status: {status!r}")

    features = payload.get("feature_names")
    beta = payload.get("beta")
    if not isinstance(features, list) or not features:
        raise ValueError("APPROVED_LOOCV requires non-empty feature_names")
    if len(features) != len(set(features)):
        raise ValueError("feature_names must be unique")
    if not set(features).issubset(ALLOWED_FEATURES):
        raise ValueError(f"feature_names must be a subset of {sorted(ALLOWED_FEATURES)}")
    if not isinstance(beta, list) or len(beta) != len(features):
        raise ValueError("beta length must equal feature_names length")
    if not all(isinstance(x, (int, float)) and math.isfinite(float(x)) for x in beta):
        raise ValueError("beta must contain only finite numeric values")
    clip = payload.get("clip_abs_ft")
    if not isinstance(clip, (int, float)) or not math.isfinite(float(clip)) or clip <= 0:
        raise ValueError("clip_abs_ft must be a positive finite number")
    gain = payload.get("loo_cv_gain_ft")
    if not isinstance(gain, (int, float)) or float(gain) < 0.08:
        raise ValueError("loo_cv_gain_ft must be >= 0.08")
    if payload.get("beta_sign_bidirectional_stable") is not True:
        raise ValueError("beta_sign_bidirectional_stable must be true")
    if payload.get("truth_free_features") is not True:
        raise ValueError("truth_free_features must be true")
    return "approved_candidate_not_pushed"


def make_runtime_cell(payload: dict[str, Any]) -> str:
    embedded = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    allowed = json.dumps(sorted(ALLOWED_FEATURES))
    return f'''# 【我们的改动】Round 8 D-4: preregistered vectorized well correction.
# This is the sole appended cell. It must fail closed before leaving submission.csv
# whenever coefficients, features, ids, runtime, or output invariants are invalid.
import hashlib as _d4_hashlib
import json as _d4_json
import os as _d4_os
import time as _d4_time
from pathlib import Path as _D4Path

import numpy as _d4_np
import pandas as _d4_pd

_d4_t0 = _d4_time.perf_counter()
_d4_work = _D4Path("/kaggle/working") if _D4Path("/kaggle/working").exists() else _D4Path.cwd()
_d4_submission = _d4_work / "submission.csv"
_d4_backup = _d4_work / "submission_before_well_correction.csv"
_d4_candidate = _d4_work / "submission_well_corrected_candidate.csv"
_d4_coeff_path = _d4_work / "preregistered_well_correction_coefficients.json"
_d4_runtime_manifest = _d4_work / "well_correction_runtime_manifest.json"

if not _d4_submission.is_file():
    raise RuntimeError("D4 fail-closed: base submission.csv is missing")
if _d4_backup.exists() or _d4_runtime_manifest.exists():
    raise RuntimeError("D4 fail-closed: correction cell is not re-entrant")

# Remove the scorable filename first. Any later failure leaves no submission.csv.
_d4_os.replace(_d4_submission, _d4_backup)

_D4_EMBEDDED_COEFFICIENTS = {embedded!r}
_d4_coeff_path.write_text(_D4_EMBEDDED_COEFFICIENTS + "\\n", encoding="utf-8")
_d4_coeff = _d4_json.loads(_d4_coeff_path.read_text(encoding="utf-8"))
if _d4_coeff.get("status") != "APPROVED_LOOCV":
    raise RuntimeError(
        "D4 fail-closed: coefficients are not APPROVED_LOOCV "
        f"(status={{_d4_coeff.get('status')!r}})"
    )

_d4_allowed = set({allowed})
_d4_features = list(_d4_coeff.get("feature_names", []))
_d4_beta = _d4_np.asarray(_d4_coeff.get("beta", []), dtype=float)
_d4_clip = float(_d4_coeff.get("clip_abs_ft", _d4_np.nan))
if not _d4_features or len(_d4_features) != len(set(_d4_features)):
    raise RuntimeError("D4 fail-closed: feature_names must be non-empty and unique")
if not set(_d4_features).issubset(_d4_allowed):
    raise RuntimeError("D4 fail-closed: unregistered feature name")
if _d4_beta.shape != (len(_d4_features),) or not _d4_np.isfinite(_d4_beta).all():
    raise RuntimeError("D4 fail-closed: beta shape/finite assertion failed")
if not _d4_np.isfinite(_d4_clip) or _d4_clip <= 0:
    raise RuntimeError("D4 fail-closed: clip_abs_ft must be positive and finite")
if float(_d4_coeff.get("loo_cv_gain_ft", -_d4_np.inf)) < 0.08:
    raise RuntimeError("D4 fail-closed: preregistered LOO gain is below 0.08 ft")
if _d4_coeff.get("beta_sign_bidirectional_stable") is not True:
    raise RuntimeError("D4 fail-closed: beta sign stability gate did not pass")
if _d4_coeff.get("truth_free_features") is not True:
    raise RuntimeError("D4 fail-closed: truth-free feature declaration is absent")

_d4_feature_path = _d4_work / "gold_prefix_moves_balanced.csv"
if not _d4_feature_path.is_file():
    raise RuntimeError("D4 fail-closed: gold_prefix_moves_balanced.csv is missing")
_d4_feature_table = _d4_pd.read_csv(_d4_feature_path)
_d4_required = ["well", *_d4_features]
if any(c not in _d4_feature_table.columns for c in _d4_required):
    raise RuntimeError("D4 fail-closed: required well-level feature column is missing")
_d4_feature_table = _d4_feature_table[_d4_required].copy()
_d4_feature_table["well"] = _d4_feature_table["well"].astype(str)
if _d4_feature_table["well"].duplicated().any():
    raise RuntimeError("D4 fail-closed: duplicate well in feature table")
for _d4_col in _d4_features:
    _d4_feature_table[_d4_col] = _d4_pd.to_numeric(
        _d4_feature_table[_d4_col], errors="coerce"
    )
if not _d4_np.isfinite(_d4_feature_table[_d4_features].to_numpy(dtype=float)).all():
    raise RuntimeError("D4 fail-closed: non-finite well-level feature")

_d4_base = _d4_pd.read_csv(_d4_backup)
if list(_d4_base.columns) != ["id", "tvt"]:
    raise RuntimeError("D4 fail-closed: base submission columns must be exactly id,tvt")
if _d4_base["id"].duplicated().any():
    raise RuntimeError("D4 fail-closed: duplicate submission id")
_d4_base["id"] = _d4_base["id"].astype(str)
_d4_base["tvt"] = _d4_pd.to_numeric(_d4_base["tvt"], errors="coerce")
if not _d4_np.isfinite(_d4_base["tvt"].to_numpy(dtype=float)).all():
    raise RuntimeError("D4 fail-closed: base tvt contains NaN/Inf")

_d4_sample_candidates = [
    _D4Path("/kaggle/input/rogii-wellbore-geology-prediction/sample_submission.csv"),
    _d4_work / "sample_submission.csv",
]
_d4_sample_path = next((p for p in _d4_sample_candidates if p.is_file()), None)
if _d4_sample_path is None:
    raise RuntimeError("D4 fail-closed: sample_submission.csv is unavailable")
_d4_sample = _d4_pd.read_csv(_d4_sample_path)
if list(_d4_sample.columns) != ["id", "tvt"]:
    raise RuntimeError("D4 fail-closed: sample columns must be exactly id,tvt")
_d4_sample_ids = _d4_sample["id"].astype(str).tolist()
if len(_d4_base) != len(_d4_sample) or _d4_base["id"].tolist() != _d4_sample_ids:
    raise RuntimeError("D4 fail-closed: row count or id order differs from sample")

_d4_wells = _d4_base["id"].str.rsplit("_", n=1).str[0]
_d4_submission_wells = set(_d4_wells.unique())
_d4_feature_wells = set(_d4_feature_table["well"].unique())
if _d4_submission_wells != _d4_feature_wells:
    raise RuntimeError("D4 fail-closed: feature wells do not exactly match submission wells")

_d4_X = _d4_feature_table[_d4_features].to_numpy(dtype=float)
_d4_raw = _d4_X @ _d4_beta
_d4_clipped = _d4_np.clip(_d4_raw, -_d4_clip, _d4_clip)
_d4_delta_by_well = dict(zip(_d4_feature_table["well"], _d4_clipped))
_d4_row_delta = _d4_wells.map(_d4_delta_by_well).to_numpy(dtype=float)
if not _d4_np.isfinite(_d4_row_delta).all():
    raise RuntimeError("D4 fail-closed: row correction contains NaN/Inf")

_d4_out = _d4_base.copy()
_d4_out["tvt"] = _d4_out["tvt"].to_numpy(dtype=float) + _d4_row_delta
if len(_d4_out) != len(_d4_sample) or _d4_out["id"].tolist() != _d4_sample_ids:
    raise RuntimeError("D4 fail-closed: corrected row count or id order changed")
if not _d4_np.isfinite(_d4_out["tvt"].to_numpy(dtype=float)).all():
    raise RuntimeError("D4 fail-closed: corrected tvt contains NaN/Inf")

_d4_out.to_csv(_d4_candidate, index=False)
_d4_bytes = _d4_candidate.read_bytes()
_d4_elapsed = float(_d4_time.perf_counter() - _d4_t0)
if _d4_elapsed >= 120.0:
    raise RuntimeError(
        f"D4 fail-closed: vectorized correction took {{_d4_elapsed:.3f}}s >= 120s"
    )

_d4_changed_mask = _d4_np.abs(_d4_clipped) > 0.0
_d4_clip_mask = _d4_np.abs(_d4_raw) > _d4_clip
_d4_manifest = {{
    "status": "ok",
    "source_submission": str(_d4_backup),
    "output": str(_d4_submission),
    "sha256": _d4_hashlib.sha256(_d4_bytes).hexdigest(),
    "rows": int(len(_d4_out)),
    "feature_names": _d4_features,
    "beta": [float(x) for x in _d4_beta],
    "clip_abs_ft": float(_d4_clip),
    "changed_wells": int(_d4_changed_mask.sum()),
    "clipped_wells": int(_d4_clip_mask.sum()),
    "max_abs_delta_ft": float(_d4_np.max(_d4_np.abs(_d4_clipped)))
        if len(_d4_clipped) else 0.0,
    "elapsed_seconds": _d4_elapsed,
    "pushed": False,
    "submitted": False,
}}
_d4_runtime_manifest.write_text(
    _d4_json.dumps(_d4_manifest, indent=2, sort_keys=True) + "\\n",
    encoding="utf-8",
)
_d4_os.replace(_d4_candidate, _d4_submission)
print("D4 well correction OK", _d4_manifest, flush=True)
'''


def build(args: argparse.Namespace) -> None:
    source_bytes = SOURCE_NOTEBOOK.read_bytes()
    source_sha = sha256_bytes(source_bytes)
    if source_sha != EXPECTED_SOURCE_NOTEBOOK_SHA256:
        raise RuntimeError(
            f"source notebook SHA drift: {source_sha} != "
            f"{EXPECTED_SOURCE_NOTEBOOK_SHA256}"
        )

    source_nb = json.loads(source_bytes)
    source_meta = load_json(SOURCE_METADATA)
    if len(source_nb["cells"]) != EXPECTED_SOURCE_CELLS:
        raise RuntimeError("source cell count drift")
    source_code_cells = sum(
        cell.get("cell_type") == "code" for cell in source_nb["cells"]
    )
    if source_code_cells != EXPECTED_SOURCE_CODE_CELLS:
        raise RuntimeError("source code-cell count drift")

    coeff_path = args.coefficients.resolve()
    coeff = load_json(coeff_path)
    build_status = validate_coefficients(coeff)

    output_dir = args.output_dir.resolve()
    upload_dir = output_dir / "kernel_upload_v1"
    upload_dir.mkdir(parents=True, exist_ok=True)

    built_nb = copy.deepcopy(source_nb)
    built_nb["cells"].append(
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": make_runtime_cell(coeff),
        }
    )
    if built_nb["cells"][:-1] != source_nb["cells"]:
        raise RuntimeError("source cells changed before append")

    built_meta = copy.deepcopy(source_meta)
    built_meta["id"] = "jinzhouli/rogii-exact-byod-well-correction-shell-20260730"
    built_meta["title"] = "ROGII exact BYOD well correction shell 20260730"
    built_meta["code_file"] = "rogii-exact-byod-well-correction-shell.ipynb"
    fidelity = {
        field: {
            "source": source_meta.get(field),
            "built": built_meta.get(field),
            "equal": source_meta.get(field) == built_meta.get(field),
        }
        for field in METADATA_FIDELITY_FIELDS
    }
    if not all(item["equal"] for item in fidelity.values()):
        raise RuntimeError("metadata fidelity field drift")

    nb_path = upload_dir / built_meta["code_file"]
    meta_path = upload_dir / "kernel-metadata.json"
    nb_path.write_text(
        json.dumps(built_nb, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )
    meta_path.write_text(
        json.dumps(built_meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    manifest = {
        "build_status": build_status,
        "source_kernel_version": 338352660,
        "source_notebook": str(SOURCE_NOTEBOOK.relative_to(ROOT)),
        "source_notebook_sha256": source_sha,
        "source_metadata": str(SOURCE_METADATA.relative_to(ROOT)),
        "source_cells": EXPECTED_SOURCE_CELLS,
        "source_code_cells": EXPECTED_SOURCE_CODE_CELLS,
        "source_cells_canonical_sha256": canonical_sha(source_nb["cells"]),
        "built_notebook": str(nb_path.relative_to(ROOT)),
        "built_notebook_sha256": sha256_bytes(nb_path.read_bytes()),
        "built_metadata": str(meta_path.relative_to(ROOT)),
        "built_metadata_sha256": sha256_bytes(meta_path.read_bytes()),
        "built_cells": len(built_nb["cells"]),
        "built_code_cells": source_code_cells + 1,
        "source_cells_unchanged": built_nb["cells"][:-1] == source_nb["cells"],
        "appended_cells": 1,
        "appended_cell_kind": "vectorized_well_level_post_arithmetic",
        "coefficient_file": str(coeff_path.relative_to(ROOT)),
        "coefficient_sha256": sha256_bytes(coeff_path.read_bytes()),
        "coefficient_status": coeff.get("status"),
        "feature_names": coeff.get("feature_names"),
        "beta": coeff.get("beta"),
        "clip_abs_ft": coeff.get("clip_abs_ft"),
        "changed_wells": None,
        "clipped_wells": None,
        "runtime_counts_source": "well_correction_runtime_manifest.json after an approved run",
        "metadata_fidelity": fidelity,
        "runtime_increment_gate_seconds": 120,
        "pushed": False,
        "submitted": False,
    }
    (output_dir / "build-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--coefficients",
        type=Path,
        default=DEFAULT_OUTPUT_DIR
        / "preregistered_well_correction_coefficients.json",
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    return parser.parse_args()


if __name__ == "__main__":
    build(parse_args())
