#!/usr/bin/env python3
"""Audit every downloaded Round-5 private dev593 OOF cloud run."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RUN_ROOT = ROOT / "docs/control_runs/2026-07-29/round5_best_of_n_dev593"
OUT_DIR = RUN_ROOT / "cloud_exact"
EXPECTED_CODE_SHA256 = (
    "2ed4f9063bb804cb805b02d28f1172b0779e942e2a57921640b5ff3735332f8e"
)
EXPECTED_DEV_SHA256 = (
    "e7c6ed048b7f9e14f854c01bf978b8e7aee2bbc0673fbad448ac5e5d7d6463d0"
)
EXPECTED_RESOLVED_DOCKER = (
    "gcr.io/kaggle-private-byod/python@sha256:"
    "37c64f7dd9c54116ecd1bcc88817c5469b88387388fade02bfa8bf3fc647d461"
)
EXPECTED_DATASETS = [
    "phongnguyn23021656/koolbox-offline",
    "nina2025/rogii-03",
    "pilkwang/rogii-model-package",
    "thbdh5765/rogii-v10-fresh-artifacts",
    "yuki16/rogii-model-package",
    "fleongg/rogii-claude-models-pub",
    "needless090/rogii-tabicl-mirror",
    "ravaghi/wellbore-geology-prediction-artifacts",
]
EXPECTED_COLUMNS = {"well", "row_id", "ytrue", "control_tvt"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def code_text(notebook: dict) -> str:
    return "\n\n".join(
        f"# === CODE CELL {index} ===\n{''.join(cell.get('source', []))}"
        for index, cell in enumerate(notebook["cells"])
        if cell.get("cell_type") == "code"
    )


def main() -> None:
    valid_runs = []
    results = []
    mount_failures = []
    for run in range(1, 7):
        output_dir = RUN_ROOT / f"run{run}/kaggle_output_v1"
        parquet = output_dir / "control_oof_arnav.parquet"
        pulled = RUN_ROOT / f"run{run}/cloud_pull_v1"
        log_paths = list(output_dir.glob("*.log"))
        if not parquet.exists() and (not pulled.exists() or len(log_paths) != 1):
            continue
        notebook_paths = list(pulled.glob("*.ipynb"))
        if len(notebook_paths) != 1:
            raise RuntimeError(f"run {run}: expected one pulled notebook")
        notebook = json.loads(notebook_paths[0].read_text(encoding="utf-8"))
        metadata = json.loads((pulled / "kernel-metadata.json").read_text(encoding="utf-8"))
        code_sha = sha256_bytes(code_text(notebook).encode())
        if code_sha != EXPECTED_CODE_SHA256:
            raise RuntimeError(f"run {run}: code SHA mismatch {code_sha}")
        if metadata.get("docker_image") != EXPECTED_RESOLVED_DOCKER:
            raise RuntimeError(
                f"run {run}: unexpected resolved docker {metadata.get('docker_image')}"
            )
        expected_metadata = {
            "enable_gpu": True,
            "dataset_sources": EXPECTED_DATASETS,
            "kernel_sources": [],
        }
        observed_metadata = {key: metadata.get(key) for key in expected_metadata}
        if observed_metadata != expected_metadata:
            raise RuntimeError(f"run {run}: metadata mismatch {observed_metadata}")
        if metadata.get("is_private") is not True or metadata.get("enable_internet") is not False:
            raise RuntimeError(f"run {run}: privacy/internet boundary mismatch")

        if not parquet.exists():
            log = log_paths[0].read_text(encoding="utf-8")
            required = [
                "C1_DEV593_BOUNDARY",
                "C1 train_wids boundary mismatch: 0",
            ]
            forbidden = [
                "CONTROL_OOF_DUMP",
                "C1_MEASUREMENT_COMPLETE",
                "ROUND5_C1_PRIVATE_MEASUREMENT_COMPLETE_EXPECTED_STOP",
            ]
            if not all(marker in log for marker in required):
                raise RuntimeError(f"run {run}: unclassified no-output failure")
            if any(marker in log for marker in forbidden):
                raise RuntimeError(f"run {run}: contradictory mount-failure markers")
            mount_failures.append(
                {
                    "run": run,
                    "classification": "competition input mount absent",
                    "observed_train_wids": 0,
                    "code_sha256": code_sha,
                    "metadata_fidelity": {
                        "upload_docker_image_field": None,
                        "cloud_resolved_docker_image": metadata["docker_image"],
                        **observed_metadata,
                    },
                    "is_private": metadata["is_private"],
                    "enable_internet": metadata["enable_internet"],
                    "included_in_k": False,
                }
            )
            continue

        frame = pd.read_parquet(parquet)
        if set(frame.columns) != EXPECTED_COLUMNS:
            raise RuntimeError(f"run {run}: columns {list(frame.columns)}")
        frame["well"] = frame["well"].astype(str)
        wells = sorted(frame["well"].unique())
        well_sha = sha256_bytes(("\n".join(wells) + "\n").encode())
        duplicate_rows = int(frame.duplicated(["well", "row_id"]).sum())
        nan_values = int(frame[["row_id", "ytrue", "control_tvt"]].isna().sum().sum())
        if len(wells) != 593 or well_sha != EXPECTED_DEV_SHA256:
            raise RuntimeError(f"run {run}: dev593 mismatch count={len(wells)} sha={well_sha}")
        if len(frame) != 2_900_305 or duplicate_rows or nan_values:
            raise RuntimeError(
                f"run {run}: output invalid rows={len(frame)} "
                f"duplicates={duplicate_rows} nan={nan_values}"
            )
        if len(log_paths) != 1:
            raise RuntimeError(f"run {run}: expected one kernel log")
        log = log_paths[0].read_text(encoding="utf-8")
        markers = [
            "C1_DEV593_BOUNDARY",
            "CONTROL_OOF_DUMP",
            "C1_MEASUREMENT_COMPLETE",
            "ROUND5_C1_PRIVATE_MEASUREMENT_COMPLETE_EXPECTED_STOP",
        ]
        marker_offsets = [log.find(marker) for marker in markers]
        if -1 in marker_offsets or marker_offsets != sorted(marker_offsets):
            raise RuntimeError(f"run {run}: missing/out-of-order terminal markers {marker_offsets}")
        scores = json.loads((output_dir / "control_oof_arnav_scores.json").read_text())
        if (
            scores.get("rows") != 2_900_305
            or scores.get("wells") != 593
            or scores.get("nan_ytrue") != 0
            or scores.get("nan_control_tvt") != 0
        ):
            raise RuntimeError(f"run {run}: score-summary integrity mismatch")

        valid_runs.append(run)
        results.append(
            {
                "run": run,
                "parquet_sha256": sha256_path(parquet),
                "parquet_bytes": parquet.stat().st_size,
                "code_sha256": code_sha,
                "development_wells": len(wells),
                "development_well_ids_sha256": well_sha,
                "rows": len(frame),
                "duplicate_rows": duplicate_rows,
                "nan_values": nan_values,
                "terminal_markers_in_order": True,
                "scores": scores,
                "metadata_fidelity": {
                    "upload_docker_image_field": None,
                    "cloud_resolved_docker_image": metadata["docker_image"],
                    **observed_metadata,
                },
                "is_private": metadata["is_private"],
                "enable_internet": metadata["enable_internet"],
            }
        )

    if not valid_runs:
        raise RuntimeError("no downloaded OOF runs found")
    report = {
        "status": "PASS",
        "valid_downloaded_runs": valid_runs,
        "mount_failed_runs": [item["run"] for item in mount_failures],
        "mount_failures": mount_failures,
        "expected_run_count": 6,
        "all_six_present": len(valid_runs) == 6,
        "competition_submission": "none",
        "c_lockbox_access": "none",
        "runs": results,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "round5_exact_oof_audit.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
