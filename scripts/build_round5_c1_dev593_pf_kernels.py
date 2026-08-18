#!/usr/bin/env python3
"""Build six lightweight private R8 PF replays for Round-5 C1/C2."""

from __future__ import annotations

import ast
import difflib
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (
    ROOT
    / "docs/control_runs/2026-07-28/v41_runtime_cut_ablation/ablate-gold"
    / "kernel_upload_v1/rogii-v41-runtime-cut-ablate-gold-20260728a.ipynb"
)
DEV_MANIFEST = ROOT / "data/processed/C_DEVELOPMENT_WELLS_593.json"
OUT_ROOT = (
    ROOT
    / "docs/control_runs/2026-07-29/round5_best_of_n_dev593"
    / "private_pf_replays"
)
RUN_COUNT = 6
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
KERNEL_SOURCES = ["AmgedAlfaqih/7-091-public"]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def code_text(notebook: dict) -> str:
    return "\n\n".join(
        "".join(cell.get("source", []))
        for cell in notebook["cells"]
        if cell.get("cell_type") == "code"
    )


def source_pf_prefix() -> tuple[int, str]:
    notebook = json.loads(SOURCE.read_text(encoding="utf-8"))
    hits = []
    for index, cell in enumerate(notebook["cells"]):
        source = "".join(cell.get("source", []))
        if cell.get("cell_type") == "code" and "def run_pf_ancc(" in source:
            hits.append((index, source))
    if not hits:
        raise RuntimeError("exact R8 PF source cell was not found")
    # The public notebook repeats this implementation in its later learned
    # branch.  The first definition is the scoring-path source used by R8.
    index, source = hits[0]
    start = source.find("SEED=42")
    stop = source.find("class FormationPlaneKNN")
    if start < 0 or stop <= start:
        raise RuntimeError("could not isolate exact R8 PF source prefix")
    prefix = source[start:stop]
    ast.parse(prefix, filename=f"{SOURCE}:cell{index}:pf-prefix")
    return index, prefix


def make_notebook(wells: list[str], prefix: str, manifest: dict) -> dict:
    setup = """# OUR ROUND5 C1 MEASUREMENT: imports and exact dev593 boundary.
import hashlib
import json
import multiprocessing
import time
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from numba import njit
from scipy.signal import savgol_filter
from scipy.spatial import cKDTree

DATA_ROOT = Path("/kaggle/input/competitions/rogii-wellbore-geology-prediction")
TRAIN_DIR = DATA_ROOT / "train"
DEV_WELLS = frozenset(__DEV_WELLS__)
EXPECTED_DEV_COUNT = 593
DEV_WELL_IDS_SHA256 = __DEV_SHA__
if len(DEV_WELLS) != EXPECTED_DEV_COUNT:
    raise RuntimeError("dev593 count mismatch")
print("ROUND5_C1_BOUNDARY", {
    "development_wells": len(DEV_WELLS),
    "development_well_ids_sha256": DEV_WELL_IDS_SHA256,
    "c_lockbox_access": "none",
    "competition_submit_authorized": False,
}, flush=True)
"""
    setup = setup.replace("__DEV_WELLS__", repr(wells)).replace(
        "__DEV_SHA__", repr(manifest["well_ids_sha256"])
    )
    replay = """# OUR ROUND5 C1 MEASUREMENT: exact R8 unseeded PF replay on dev593.
def _round5_predict_one(well):
    hw = pd.read_csv(TRAIN_DIR / f"{well}__horizontal_well.csv")
    tw = pd.read_csv(TRAIN_DIR / f"{well}__typewell.csv").sort_values("TVT")
    hidden = hw["TVT_input"].isna().to_numpy()
    if int(hidden.sum()) < 1:
        raise RuntimeError(f"{well}: no evaluation rows")
    truth = pd.to_numeric(hw.loc[hidden, "TVT"], errors="coerce").to_numpy(float)
    tw_tvt = pd.to_numeric(tw["TVT"], errors="coerce").to_numpy(np.float32)
    tw_gr = pd.to_numeric(tw["GR"], errors="coerce").to_numpy(np.float32)
    if not np.isfinite(truth).all():
        raise RuntimeError(f"{well}: non-finite truth")
    if not np.isfinite(tw_tvt).all() or not np.isfinite(tw_gr).all():
        raise RuntimeError(f"{well}: non-finite typewell")
    pf_ancc, _ = run_pf_ancc(hw, tw_tvt, tw_gr)
    pf_z, _ = run_pf_z(hw, tw_tvt, tw_gr)
    pf_ancc = np.asarray(pf_ancc, dtype=np.float32)
    pf_z = np.asarray(pf_z, dtype=np.float32)
    if len(pf_ancc) != int(hidden.sum()) or not np.isfinite(pf_ancc).all():
        raise RuntimeError(f"{well}: invalid pf_ancc output")
    if len(pf_z) != int(hidden.sum()) or not np.isfinite(pf_z).all():
        raise RuntimeError(f"{well}: invalid pf_z output")
    last_known = float(
        pd.to_numeric(hw.loc[~hidden, "TVT_input"], errors="coerce").dropna().iloc[-1]
    )
    first_hidden = int(np.flatnonzero(hidden)[0])
    last_known_md = float(pd.to_numeric(hw.loc[first_hidden - 1, "MD"], errors="raise"))
    return pd.DataFrame({
        "well": well,
        "row_id": hw.index[hidden].to_numpy(np.int32),
        "truth": truth.astype(np.float32),
        "pf_ancc": pf_ancc,
        "pf_z": pf_z,
        "last_known_tvt": np.float32(last_known),
        "md_since": (
            pd.to_numeric(hw.loc[hidden, "MD"], errors="coerce").to_numpy(float)
            - last_known_md
        ).astype(np.float32),
    })

_round5_started = time.time()
_round5_wells = sorted(DEV_WELLS)
_round5_parts = Parallel(n_jobs=4, prefer="threads", verbose=5)(
    delayed(_round5_predict_one)(well) for well in _round5_wells
)
_round5_output = pd.concat(_round5_parts, ignore_index=True)
if _round5_output["well"].nunique() != EXPECTED_DEV_COUNT:
    raise RuntimeError("PF replay well coverage is not exact dev593")
if set(_round5_output["well"].astype(str).unique()) != set(DEV_WELLS):
    raise RuntimeError("PF replay membership differs from dev593")
if _round5_output.duplicated(["well", "row_id"]).any():
    raise RuntimeError("PF replay has duplicate row keys")
if _round5_output.drop(columns=["well"]).isna().any().any():
    raise RuntimeError("PF replay has NaN")
_round5_path = Path("/kaggle/working/round5_c1_pf_predictions.parquet")
_round5_output.to_parquet(_round5_path, index=False, compression="zstd")
_round5_summary = {
    "development_wells": int(_round5_output["well"].nunique()),
    "rows": int(len(_round5_output)),
    "elapsed_seconds": float(time.time() - _round5_started),
    "pf_ancc_rmse_to_truth": float(np.sqrt(np.mean(
        (_round5_output["pf_ancc"].to_numpy(float) - _round5_output["truth"].to_numpy(float)) ** 2
    ))),
    "pf_z_rmse_to_truth": float(np.sqrt(np.mean(
        (_round5_output["pf_z"].to_numpy(float) - _round5_output["truth"].to_numpy(float)) ** 2
    ))),
    "c_lockbox_access": "none",
    "competition_submit_authorized": False,
}
Path("/kaggle/working/round5_c1_pf_summary.json").write_text(
    json.dumps(_round5_summary, indent=2, sort_keys=True) + "\\n",
    encoding="utf-8",
)
print("ROUND5_C1_MEASUREMENT_COMPLETE", _round5_summary, flush=True)
"""
    notebook = {
        "cells": [
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": [
                    "# Round 5 C1 — dev593 private PF replay\n",
                    "\n",
                    "Private diagnostic only; no competition submission artifact is created.\n",
                ],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {"tags": ["our-round5-c1-boundary"]},
                "outputs": [],
                "source": setup.splitlines(keepends=True),
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {"tags": ["exact-r8-pf-source-prefix"]},
                "outputs": [],
                "source": prefix.splitlines(keepends=True),
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {"tags": ["our-round5-c1-replay"]},
                "outputs": [],
                "source": replay.splitlines(keepends=True),
            },
        ],
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python", "version": "3.11"},
            "our_round5_c1_change": {
                "purpose": "private dev593 best-of-N transfer audit",
                "development_wells": 593,
                "development_well_ids_sha256": manifest["well_ids_sha256"],
                "source_notebook_sha256": sha256_bytes(SOURCE.read_bytes()),
                "c_lockbox_access": "none",
                "competition_submit_authorized": False,
            },
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    for index, cell in enumerate(notebook["cells"]):
        if cell["cell_type"] == "code":
            ast.parse("".join(cell["source"]), filename=f"round5_c1_cell_{index}")
    return notebook


def main() -> None:
    manifest = json.loads(DEV_MANIFEST.read_text(encoding="utf-8"))
    wells = [str(value) for value in manifest["well_ids"]]
    if len(wells) != 593 or len(set(wells)) != 593:
        raise RuntimeError("development manifest must contain 593 unique wells")
    source_cell_index, prefix = source_pf_prefix()
    notebook = make_notebook(wells, prefix, manifest)
    OUT_ROOT.mkdir(parents=True, exist_ok=True)

    source_notebook = json.loads(SOURCE.read_text(encoding="utf-8"))
    diff = difflib.unified_diff(
        code_text(source_notebook).splitlines(keepends=True),
        code_text(notebook).splitlines(keepends=True),
        fromfile=str(SOURCE.relative_to(ROOT)),
        tofile="ROUND5_C1_LIGHTWEIGHT_DEV593_PF_REPLAY",
    )
    diff_path = OUT_ROOT / "notebook_code.diff"
    diff_path.write_text("".join(diff), encoding="utf-8")
    built_code_sha = sha256_bytes(code_text(notebook).encode())
    common = {
        "source_notebook": str(SOURCE.relative_to(ROOT)),
        "source_notebook_sha256": sha256_bytes(SOURCE.read_bytes()),
        "source_cell_index": source_cell_index,
        "source_pf_prefix_sha256": sha256_bytes(prefix.encode()),
        "built_code_sha256": built_code_sha,
        "diff": str(diff_path.relative_to(ROOT)),
        "diff_sha256": sha256_bytes(diff_path.read_bytes()),
        "development_wells": 593,
        "development_well_ids_sha256": manifest["well_ids_sha256"],
        "run_count": RUN_COUNT,
        "metadata_fidelity": {
            "docker_image": DOCKER,
            "enable_gpu": False,
            "dataset_sources": DATASETS,
            "kernel_sources": KERNEL_SOURCES,
        },
        "measurement_change": (
            "execute exact R8 unseeded run_pf_ancc/run_pf_z core on dev593 "
            "and stop after row-level diagnostic output"
        ),
        "c_lockbox_access": "none",
        "competition_submit_authorized": False,
    }

    runs = []
    for run_number in range(1, RUN_COUNT + 1):
        slug_tail = f"rogii-round5-c1-pf-dev593-r{run_number}-20260729"
        run_dir = OUT_ROOT / f"run{run_number}" / "kernel_upload_v1"
        run_dir.mkdir(parents=True, exist_ok=True)
        notebook_path = run_dir / f"{slug_tail}.ipynb"
        notebook_path.write_text(
            json.dumps(notebook, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8",
        )
        metadata = {
            "id": f"jinzhouli/{slug_tail}",
            "title": slug_tail,
            "code_file": notebook_path.name,
            "language": "python",
            "kernel_type": "notebook",
            "is_private": True,
            "enable_gpu": False,
            "enable_tpu": False,
            "enable_internet": False,
            "docker_image": DOCKER,
            "keywords": [
                "private-diagnostic",
                "round5-c1",
                "dev593-only",
                "zero-submission",
            ],
            "dataset_sources": DATASETS,
            "kernel_sources": KERNEL_SOURCES,
            "competition_sources": ["rogii-wellbore-geology-prediction"],
            "model_sources": [],
        }
        (run_dir / "kernel-metadata.json").write_text(
            json.dumps(metadata, indent=2) + "\n",
            encoding="utf-8",
        )
        run = {
            "run": run_number,
            "slug": metadata["id"],
            "upload_dir": str(run_dir.relative_to(ROOT)),
            "notebook_sha256": sha256_bytes(notebook_path.read_bytes()),
            "code_sha256": built_code_sha,
            "metadata": metadata,
        }
        runs.append(run)
        (run_dir.parent / "build-manifest.json").write_text(
            json.dumps({**common, **run}, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    summary = {**common, "runs": runs}
    (OUT_ROOT / "build-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
