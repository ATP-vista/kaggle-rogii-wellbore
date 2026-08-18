"""Validate the downloaded arnav control OOF without scanning C-lockbox rows."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow.dataset as ds
import pyarrow.parquet as pq


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OOF = (
    ROOT / "docs" / "control_audit" / "2026-07-25" / "control_oof_arnav.parquet"
)
DEFAULT_SCORES = (
    ROOT
    / "docs"
    / "control_audit"
    / "2026-07-25"
    / "control_oof_arnav_scores.json"
)
DEFAULT_LOCKBOX = (
    ROOT / "data" / "processed" / "C_LOCKBOX_DO_NOT_PEEK.json"
)
DEFAULT_DEV_OUTPUT = (
    ROOT
    / "docs"
    / "control_audit"
    / "2026-07-25"
    / "control_oof_arnav_dev593.parquet"
)
DEFAULT_REPORT = (
    ROOT
    / "docs"
    / "control_audit"
    / "2026-07-25"
    / "control_oof_arnav_report.json"
)
EXPECTED_COLUMNS = ["well", "row_id", "ytrue", "control_tvt"]


def _load_manifest(path: Path) -> dict[str, Any]:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("status") != "sealed":
        raise RuntimeError(f"C-lockbox is not sealed: {path}")
    if len(manifest.get("well_ids", [])) != manifest.get("lockbox_wells"):
        raise RuntimeError("C-lockbox manifest count mismatch")
    return manifest


def analyze_control_oof(
    oof_path: Path,
    scores_path: Path,
    lockbox_path: Path,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Return only the 593-well development rows plus an audit report."""

    scores = json.loads(scores_path.read_text(encoding="utf-8"))
    manifest = _load_manifest(lockbox_path)
    lockbox_wells = [str(well) for well in manifest["well_ids"]]

    parquet_file = pq.ParquetFile(oof_path)
    metadata = parquet_file.metadata
    schema_names = parquet_file.schema_arrow.names
    if schema_names != EXPECTED_COLUMNS:
        raise RuntimeError(
            f"unexpected OOF columns: {schema_names}; expected {EXPECTED_COLUMNS}"
        )
    if metadata.num_rows != int(scores["rows"]):
        raise RuntimeError(
            f"row count mismatch: parquet={metadata.num_rows} scores={scores['rows']}"
        )
    if int(scores["nan_ytrue"]) != 0 or int(scores["nan_control_tvt"]) != 0:
        raise RuntimeError(f"Kaggle-side OOF dump reports NaN: {scores}")

    # Predicate pushdown excludes C wells before a pandas DataFrame is created.
    dataset = ds.dataset(oof_path, format="parquet")
    development_table = dataset.to_table(
        filter=~ds.field("well").isin(lockbox_wells),
        columns=EXPECTED_COLUMNS,
    )
    development = development_table.to_pandas()
    development["well"] = development["well"].astype(str)
    expected_development_wells = int(manifest["development_wells"])
    actual_development_wells = int(development["well"].nunique())
    if actual_development_wells != expected_development_wells:
        raise RuntimeError(
            "development well count mismatch: "
            f"{actual_development_wells} != {expected_development_wells}"
        )
    if development["well"].isin(lockbox_wells).any():
        raise RuntimeError("predicate pushdown leaked C-lockbox rows")
    if development.duplicated(["well", "row_id"]).any():
        raise RuntimeError("development OOF contains duplicate well/row_id")
    if development[["ytrue", "control_tvt"]].isna().any().any():
        raise RuntimeError("development OOF contains NaN")
    truth = development["ytrue"].to_numpy(dtype=float)
    prediction = development["control_tvt"].to_numpy(dtype=float)
    development_rmse = float(np.sqrt(np.mean((truth - prediction) ** 2)))

    report = {
        "source_labels": ["[公开]", "[自测]"],
        "control": "arnavsalkade/rogii-public-6-451-base@v1",
        "public_page_score": 6.504,
        "full_oof": {
            "rows_from_parquet_metadata": int(metadata.num_rows),
            "wells_from_kaggle_scores": int(scores["wells"]),
            "nan_ytrue_from_kaggle_scores": int(scores["nan_ytrue"]),
            "nan_control_tvt_from_kaggle_scores": int(
                scores["nan_control_tvt"]
            ),
            "pooled_rmse_from_kaggle_dump": float(
                scores["pooled_rmse_recomputed"]
            ),
            "overall_scores_from_kaggle": scores["overall_scores"],
            "fold_scores_from_kaggle": scores["fold_scores"],
            "local_performance_scan": (
                "not performed; C rows were excluded at Arrow scan time"
            ),
        },
        "development_only": {
            "wells": actual_development_wells,
            "rows": int(len(development)),
            "pooled_rmse": development_rmse,
            "nan_ytrue": int(development["ytrue"].isna().sum()),
            "nan_control_tvt": int(
                development["control_tvt"].isna().sum()
            ),
            "duplicate_well_row_id": int(
                development.duplicated(["well", "row_id"]).sum()
            ),
        },
        "c_lockbox": {
            "status": "SEALED",
            "wells": int(manifest["lockbox_wells"]),
            "performance_numbers_computed_locally": False,
        },
    }
    return development, report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oof", type=Path, default=DEFAULT_OOF)
    parser.add_argument("--scores", type=Path, default=DEFAULT_SCORES)
    parser.add_argument("--lockbox", type=Path, default=DEFAULT_LOCKBOX)
    parser.add_argument("--dev-output", type=Path, default=DEFAULT_DEV_OUTPUT)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    development, report = analyze_control_oof(
        args.oof,
        args.scores,
        args.lockbox,
    )
    args.dev_output.parent.mkdir(parents=True, exist_ok=True)
    development.to_parquet(
        args.dev_output,
        index=False,
        compression="zstd",
    )
    args.report.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    print(f"wrote {args.dev_output}")
    print(f"wrote {args.report}")


if __name__ == "__main__":
    main()
