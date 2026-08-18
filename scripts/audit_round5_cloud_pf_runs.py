#!/usr/bin/env python3
"""Audit the six valid private cloud PF-component replays for Round 5."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RUN_ROOT = (
    ROOT
    / "docs/control_runs/2026-07-29/round5_best_of_n_dev593/private_pf_replays"
)
RUN_NUMBERS = (2, 3, 4, 5, 6, 7)
EXPECTED_CODE_SHA256 = (
    "6607ace44871a7718c95647f058849755f83072339b5eb4ed31a563f3c311f48"
)
EXPECTED_DEV_SHA256 = (
    "e7c6ed048b7f9e14f854c01bf978b8e7aee2bbc0673fbad448ac5e5d7d6463d0"
)
EXPECTED_DOCKER = (
    "gcr.io/kaggle-images/python@sha256:"
    "dafd4ce5668bbf1ad422e4c109e0f18c9623c3a7c7f48b0235f13142755c40b9"
)
EXPECTED_DATASETS = [
    "phongnguyn23021656/koolbox-offline",
    "nina2025/rogii-03",
    "pilkwang/rogii-model-package",
    "thbdh5765/rogii-v10-fresh-artifacts",
    "fleongg/rogii-claude-models-pub",
    "needless090/rogii-tabicl-mirror",
    "ravaghi/wellbore-geology-prediction-artifacts",
]
EXPECTED_KERNELS = ["AmgedAlfaqih/7-091-public"]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def code_text(notebook: dict) -> str:
    return "\n\n".join(
        "".join(cell.get("source", []))
        for cell in notebook["cells"]
        if cell.get("cell_type") == "code"
    )


def main() -> None:
    results = []
    for run in RUN_NUMBERS:
        pulled = RUN_ROOT / f"run{run}/cloud_pull_v1"
        notebook_paths = list(pulled.glob("*.ipynb"))
        if len(notebook_paths) != 1:
            raise RuntimeError(f"run {run}: expected one pulled notebook")
        notebook = json.loads(notebook_paths[0].read_text(encoding="utf-8"))
        metadata = json.loads((pulled / "kernel-metadata.json").read_text(encoding="utf-8"))
        code_sha = sha256_bytes(code_text(notebook).encode())
        if code_sha != EXPECTED_CODE_SHA256:
            raise RuntimeError(f"run {run}: code SHA mismatch {code_sha}")
        expected_metadata = {
            "docker_image": EXPECTED_DOCKER,
            "enable_gpu": False,
            "dataset_sources": EXPECTED_DATASETS,
            "kernel_sources": EXPECTED_KERNELS,
        }
        observed_metadata = {key: metadata.get(key) for key in expected_metadata}
        if observed_metadata != expected_metadata:
            raise RuntimeError(
                f"run {run}: four-field metadata mismatch {observed_metadata}"
            )
        if metadata.get("is_private") is not True or metadata.get("enable_internet") is not False:
            raise RuntimeError(f"run {run}: privacy/internet boundary mismatch")

        parquet = RUN_ROOT / f"run{run}/kaggle_output_v1/round5_c1_pf_predictions.parquet"
        frame = pd.read_parquet(parquet, columns=["well", "row_id", "truth", "pf_ancc", "pf_z"])
        well_ids = sorted(frame["well"].astype(str).unique())
        well_sha = sha256_bytes(("\n".join(well_ids) + "\n").encode())
        duplicate_rows = int(frame.duplicated(["well", "row_id"]).sum())
        nan_values = int(frame.drop(columns=["well"]).isna().sum().sum())
        if len(well_ids) != 593 or well_sha != EXPECTED_DEV_SHA256:
            raise RuntimeError(
                f"run {run}: dev593 mismatch count={len(well_ids)} sha={well_sha}"
            )
        if len(frame) != 2_900_305 or duplicate_rows or nan_values:
            raise RuntimeError(
                f"run {run}: output invalid rows={len(frame)} "
                f"duplicates={duplicate_rows} nan={nan_values}"
            )
        results.append(
            {
                "run": run,
                "code_sha256": code_sha,
                "development_wells": len(well_ids),
                "development_well_ids_sha256": well_sha,
                "rows": len(frame),
                "duplicate_rows": duplicate_rows,
                "nan_values": nan_values,
                "metadata_fidelity": observed_metadata,
                "is_private": metadata["is_private"],
                "enable_internet": metadata["enable_internet"],
            }
        )

    report = {
        "status": "PASS",
        "valid_runs": list(RUN_NUMBERS),
        "rejected_run": 1,
        "rejected_run_reason": "three input-mount failures; not included in analysis",
        "competition_submission": "none",
        "c_lockbox_access": "none",
        "runs": results,
    }
    output = RUN_ROOT / "cloud_analysis/round5_cloud_pf_audit.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
