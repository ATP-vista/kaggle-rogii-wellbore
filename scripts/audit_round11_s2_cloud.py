#!/usr/bin/env python3
"""Fail-closed audit of one completed Round 11 S2 a=-0.55 cloud run."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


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
CANONICAL_DIR = (
    ROOT
    / "docs"
    / "control_runs"
    / "2026-08-01"
    / "shape_probe_shells"
    / "s2_bend_shrink"
    / "kernel_upload_v1"
)
CANONICAL_NOTEBOOK = (
    CANONICAL_DIR / "rogii-round10-s2-neg055-shell-20260801.ipynb"
)
SAMPLE = ROOT / "data" / "raw" / "sample_submission.csv"
TEST_DIR = ROOT / "data" / "raw" / "test"
EXPECTED_SOURCE_SHA256 = (
    "d3f8258e24effe67d29c5ea79b97ef6a981fda04c2e67cd33fd711d06688cb90"
)
EXPECTED_CANONICAL_SHA256 = (
    "692091fcb33ed5fecd511ab8d6df746b1ac8454772a8cd6dbd0d0acf351f3378"
)
EXPECTED_SOURCE_CELLS = 58
EXPECTED_ROWS = 14_151
EXPECTED_A = -0.55
EXPECTED_C = 1.0
METADATA_FIELDS = (
    "docker_image",
    "enable_gpu",
    "dataset_sources",
    "kernel_sources",
)


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def one_file(directory: Path, pattern: str) -> Path:
    matches = sorted(directory.glob(pattern))
    if len(matches) != 1:
        raise RuntimeError(
            f"expected one {pattern} in {directory}, found {len(matches)}"
        )
    return matches[0]


def source_text(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def expected_s2(ids: pd.Series, base_tvt: np.ndarray) -> dict[str, Any]:
    id_text = ids.astype(str)
    positions: dict[str, list[tuple[int, int]]] = {}
    for position, rid in enumerate(id_text.tolist()):
        well, row_text = rid.rsplit("_", 1)
        row_index = int(row_text)
        if len(well) != 8 or row_index < 0:
            raise RuntimeError(f"invalid submission id {rid!r}")
        positions.setdefault(well, []).append((position, row_index))

    t = np.full(len(ids), np.nan, dtype=float)
    line = np.full(len(ids), np.nan, dtype=float)
    prefix_rows: dict[str, int] = {}
    well_rows: dict[str, int] = {}
    for well, pairs in positions.items():
        path = TEST_DIR / f"{well}__horizontal_well.csv"
        frame = pd.read_csv(path, usecols=["MD", "TVT_input"])
        all_md = pd.to_numeric(frame["MD"], errors="coerce").to_numpy(float)
        all_tvt_input = pd.to_numeric(
            frame["TVT_input"], errors="coerce"
        ).to_numpy(float)
        output_positions = np.asarray([p for p, _ in pairs], dtype=int)
        row_indices = np.asarray([r for _, r in pairs], dtype=int)
        if len(np.unique(row_indices)) != len(row_indices):
            raise RuntimeError(f"{well}: duplicate row index")
        if row_indices.min(initial=0) < 0 or row_indices.max(initial=-1) >= len(frame):
            raise RuntimeError(f"{well}: row index outside horizontal file")

        md_eval = all_md[row_indices]
        tvt_eval = all_tvt_input[row_indices]
        if not np.isfinite(md_eval).all():
            raise RuntimeError(f"{well}: non-finite evaluation MD")
        if np.isfinite(tvt_eval).any():
            raise RuntimeError(f"{well}: submitted rows are not all evaluation rows")
        md_min = float(np.min(md_eval))
        md_max = float(np.max(md_eval))
        if not np.isfinite(md_max - md_min) or md_max <= md_min:
            raise RuntimeError(f"{well}: invalid evaluation MD span")
        t[output_positions] = (md_eval - md_min) / (md_max - md_min)

        known = np.flatnonzero(np.isfinite(all_md) & np.isfinite(all_tvt_input))
        k = min(200, int(len(known)))
        if k < 2:
            raise RuntimeError(f"{well}: fewer than two known rows")
        known = known[-k:]
        x = all_md[known]
        y = all_tvt_input[known]
        x_mean = float(np.mean(x))
        y_mean = float(np.mean(y))
        x_centered = x - x_mean
        denominator = float(np.dot(x_centered, x_centered))
        if not np.isfinite(denominator) or denominator <= 0:
            raise RuntimeError(f"{well}: prefix MD rank failure")
        slope = float(np.dot(x_centered, y - y_mean) / denominator)
        line_eval = y_mean + slope * (md_eval - x_mean)
        if not np.isfinite(line_eval).all():
            raise RuntimeError(f"{well}: non-finite prefix line")
        line[output_positions] = line_eval
        prefix_rows[well] = int(k)
        well_rows[well] = int(len(output_positions))

    if not np.isfinite(t).all() or not np.isfinite(line).all():
        raise RuntimeError("not every submission row was reconstructed")

    s1_raw = t - float(np.mean(t))
    s1_rms_raw = float(np.sqrt(np.mean(s1_raw**2)))
    if not np.isfinite(s1_rms_raw) or s1_rms_raw <= 0:
        raise RuntimeError("invalid S1 raw RMS")
    u_s1 = s1_raw / s1_rms_raw

    shifted_base = base_tvt + EXPECTED_A
    v_raw = shifted_base - line
    v1 = v_raw - float(np.mean(v_raw))
    projection = float(np.mean(v1 * u_s1))
    v2 = v1 - projection * u_s1
    rms_raw = float(np.sqrt(np.mean(v2**2)))
    if not np.isfinite(rms_raw) or rms_raw <= 0:
        raise RuntimeError("invalid orthogonal raw RMS")
    u = v2 / rms_raw

    return {
        "u": u,
        "u_s1": u_s1,
        "prefix_rows_by_well": prefix_rows,
        "well_rows": well_rows,
        "wells": len(positions),
        "rms_v_raw": float(np.sqrt(np.mean(v_raw**2))),
        "s1_rms_u_raw": s1_rms_raw,
        "projection_on_s1_before_removal": projection,
        "rms_u_raw": rms_raw,
        "mean_u": float(np.mean(u)),
        "rms_u": float(np.sqrt(np.mean(u**2))),
        "dot_u_s1_over_n": float(np.mean(u * u_s1)),
    }


def audit(run_dir: Path) -> dict[str, Any]:
    built_dir = run_dir / "kernel_upload_v1"
    output_dir = run_dir / "kaggle_output_v1"
    cloud_dir = run_dir / "cloud_source_v1"
    built_notebook_path = one_file(built_dir, "*.ipynb")
    built_metadata_path = built_dir / "kernel-metadata.json"
    cloud_notebook_path = one_file(cloud_dir, "*.ipynb")
    cloud_metadata_path = cloud_dir / "kernel-metadata.json"
    manifest_path = output_dir / "shape_probe_runtime_manifest.json"
    before_path = output_dir / "submission_before_s2_shape.csv"
    submission_path = output_dir / "submission.csv"
    log_path = one_file(output_dir, "*.log")

    source_nb = load_json(SOURCE_NOTEBOOK)
    source_meta = load_json(SOURCE_METADATA)
    built_nb = load_json(built_notebook_path)
    built_meta = load_json(built_metadata_path)
    cloud_nb = load_json(cloud_notebook_path)
    cloud_meta = load_json(cloud_metadata_path)
    runtime = load_json(manifest_path)

    if sha256(SOURCE_NOTEBOOK) != EXPECTED_SOURCE_SHA256:
        raise RuntimeError("exact-BYOD source SHA drift")
    if sha256(CANONICAL_NOTEBOOK) != EXPECTED_CANONICAL_SHA256:
        raise RuntimeError("frozen Round 10 S2 canonical SHA drift")
    if built_notebook_path.read_bytes() != CANONICAL_NOTEBOOK.read_bytes():
        raise RuntimeError("Round 11 carrier bytes differ from the frozen S2 shell")
    if len(source_nb["cells"]) != EXPECTED_SOURCE_CELLS:
        raise RuntimeError("exact-BYOD source cell count drift")
    if len(built_nb["cells"]) != EXPECTED_SOURCE_CELLS + 1:
        raise RuntimeError("local S2 carrier does not have one appended cell")
    if len(cloud_nb["cells"]) != EXPECTED_SOURCE_CELLS + 1:
        raise RuntimeError("cloud S2 carrier does not have one appended cell")

    source_sources = [source_text(cell) for cell in source_nb["cells"]]
    built_sources = [source_text(cell) for cell in built_nb["cells"]]
    cloud_sources = [source_text(cell) for cell in cloud_nb["cells"]]
    if built_sources[:EXPECTED_SOURCE_CELLS] != source_sources:
        raise RuntimeError("local carrier changes an exact-BYOD source cell")
    if cloud_sources != built_sources:
        raise RuntimeError("cloud source differs from the locally audited carrier")

    required_final_fragments = (
        "_s2_a = -0.55",
        "_s2_c = 1.0",
        "_s2_expected_delta = _s2_a + _s2_c * _s2_u",
        "rtol=0.0, atol=1e-12",
        "dot_u_s1_over_n",
        "shape_probe_runtime_manifest.json",
    )
    missing_fragments = [
        item for item in required_final_fragments if item not in cloud_sources[-1]
    ]
    if missing_fragments:
        raise RuntimeError(f"cloud appended cell missing {missing_fragments}")

    metadata_equal = {
        field: (
            built_meta.get(field) == source_meta.get(field)
            and cloud_meta.get(field) == source_meta.get(field)
        )
        for field in METADATA_FIELDS
    }
    if not all(metadata_equal.values()):
        raise RuntimeError(f"cloud metadata fidelity drift: {metadata_equal}")

    sample = pd.read_csv(SAMPLE)
    before = pd.read_csv(before_path)
    after = pd.read_csv(submission_path)
    for label, frame in (("before", before), ("after", after)):
        if list(frame.columns) != ["id", "tvt"]:
            raise RuntimeError(f"{label}: wrong columns")
        if len(frame) != EXPECTED_ROWS:
            raise RuntimeError(f"{label}: wrong row count")
        if frame["id"].astype(str).tolist() != sample["id"].astype(str).tolist():
            raise RuntimeError(f"{label}: sample id order mismatch")
        values = pd.to_numeric(frame["tvt"], errors="coerce").to_numpy(float)
        if not np.isfinite(values).all():
            raise RuntimeError(f"{label}: non-finite TVT")

    base = pd.to_numeric(before["tvt"], errors="coerce").to_numpy(float)
    out = pd.to_numeric(after["tvt"], errors="coerce").to_numpy(float)
    delta = out - base
    reconstruction = expected_s2(after["id"], base)
    u = reconstruction["u"]
    expected_delta = EXPECTED_A + EXPECTED_C * u
    max_abs_error = float(np.max(np.abs(delta - expected_delta)))
    if not np.allclose(delta, expected_delta, rtol=0.0, atol=1e-9):
        raise RuntimeError(f"cloud CSV S2 delta mismatch: max error {max_abs_error}")

    expected_runtime = {
        "status": "ok",
        "shape": "S2_bend_shrink",
        "a": EXPECTED_A,
        "c": EXPECTED_C,
        "operation_order": "base_unshifted + a + c*u",
        "prefix_k_rule": "K=min(200,n_known) using final known rows",
        "rows": EXPECTED_ROWS,
        "applied_rows": EXPECTED_ROWS,
        "combined_allclose_atol": 1e-12,
        "prefix_rows_by_well": reconstruction["prefix_rows_by_well"],
        "well_rows": reconstruction["well_rows"],
        "wells": reconstruction["wells"],
        "read_split": "test",
        "read_columns": ["MD", "TVT_input"],
        "truth_columns_read": [],
        "pushed": False,
        "submitted": False,
    }
    for key, expected in expected_runtime.items():
        if runtime.get(key) != expected:
            raise RuntimeError(
                f"runtime manifest {key}={runtime.get(key)!r}, expected {expected!r}"
            )

    numeric_expected = {
        "rms_v_raw": reconstruction["rms_v_raw"],
        "s1_rms_u_raw": reconstruction["s1_rms_u_raw"],
        "projection_on_s1_before_removal": reconstruction[
            "projection_on_s1_before_removal"
        ],
        "rms_u_raw": reconstruction["rms_u_raw"],
        "mean_u": reconstruction["mean_u"],
        "rms_u": reconstruction["rms_u"],
        "dot_u_s1_over_n": reconstruction["dot_u_s1_over_n"],
        "shape_delta_rms_ft": 1.0,
        "mean_output_delta_ft": EXPECTED_A,
    }
    for key, expected in numeric_expected.items():
        if abs(float(runtime[key]) - float(expected)) >= 1e-9:
            raise RuntimeError(
                f"runtime manifest {key}={runtime[key]!r}, expected {expected!r}"
            )
    actual_changed = int(np.count_nonzero(delta != 0.0))
    if runtime.get("changed_rows") != actual_changed:
        raise RuntimeError("runtime manifest changed_rows mismatch")
    if runtime.get("sha256") != sha256(submission_path):
        raise RuntimeError("runtime manifest submission SHA mismatch")
    if float(runtime["elapsed_seconds"]) >= 120.0:
        raise RuntimeError("postprocessor exceeded 120-second gate")

    log_text = log_path.read_text(encoding="utf-8", errors="replace")
    if re.search(r"Traceback|NameError|RuntimeError", log_text):
        raise RuntimeError("cloud log contains a fatal exception marker")
    fingerprint_lines = [
        line.strip()
        for line in log_text.splitlines()
        if re.search(
            r"(Fold [0-4].*(RMSE|root_mean_squared_error)|"
            r"Overall (RMSE|root_mean_squared_error)|"
            r"Loaded (lightgbm|catboost).+RMSE)",
            line,
            flags=re.IGNORECASE,
        )
    ]
    if len(fingerprint_lines) < 11:
        raise RuntimeError(
            f"insufficient deterministic fingerprint lines: {len(fingerprint_lines)}"
        )

    return {
        "status": "PASS",
        "run_dir": str(run_dir.relative_to(ROOT)),
        "cloud_kernel_ref": cloud_meta.get("id"),
        "cloud_title": cloud_meta.get("title"),
        "source_cells_unchanged": True,
        "cloud_source_equals_local_carrier": True,
        "carrier_bytes_equal_to_frozen_round10_s2": True,
        "metadata_fidelity": metadata_equal,
        "rows": int(len(after)),
        "applied_rows": int(runtime["applied_rows"]),
        "changed_rows": int(runtime["changed_rows"]),
        "prefix_rows_by_well": runtime["prefix_rows_by_well"],
        "rms_v_raw": float(runtime["rms_v_raw"]),
        "s1_rms_u_raw": float(runtime["s1_rms_u_raw"]),
        "projection_on_s1_before_removal": float(
            runtime["projection_on_s1_before_removal"]
        ),
        "rms_u_raw": float(runtime["rms_u_raw"]),
        "mean_u": float(runtime["mean_u"]),
        "rms_u": float(runtime["rms_u"]),
        "dot_u_s1_over_n": float(runtime["dot_u_s1_over_n"]),
        "shape_delta_rms_ft": float(runtime["shape_delta_rms_ft"]),
        "mean_output_delta_ft": float(runtime["mean_output_delta_ft"]),
        "csv_delta_max_abs_error_ft": max_abs_error,
        "runtime_combined_allclose_atol": float(
            runtime["combined_allclose_atol"]
        ),
        "postprocessor_elapsed_seconds": float(runtime["elapsed_seconds"]),
        "submission_sha256": sha256(submission_path),
        "before_sha256": sha256(before_path),
        "cloud_notebook_sha256": sha256(cloud_notebook_path),
        "cloud_metadata_sha256": sha256(cloud_metadata_path),
        "log_sha256": sha256(log_path),
        "deterministic_fingerprint_lines": fingerprint_lines,
        "confidence": ">0.999",
        "falsifier": (
            "Any exact source cell or fidelity field differs, output IDs/rows "
            "change, reconstructed S2 differs, orthogonality fails, or a "
            "runtime/log gate fails."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rendered = json.dumps(
        audit(args.run_dir.resolve()), indent=2, sort_keys=True
    ) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
