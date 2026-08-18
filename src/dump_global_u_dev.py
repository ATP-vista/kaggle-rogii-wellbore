"""Run the fixed Track-B global U aligner on the 593-well development set.

The sealed C-lockbox manifest is applied to file names before any horizontal
well CSV (and therefore before any target) is opened.  Row predictions are
streamed to Parquet so the full development run does not accumulate millions
of rows in memory.
"""

from __future__ import annotations

import argparse
import json
import os
import resource
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from global_u_align import predict_well_global_u
from validate_global_u_align import INFERENCE_COLUMNS, load_lockbox, select_development_files


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ROWS = ROOT / "data" / "processed" / "global_u_align_dev593_rows.parquet"
DEFAULT_SUMMARY = ROOT / "data" / "processed" / "global_u_align_dev593_summary.json"
FIXED_GLOBAL_PARAMS = {
    "point_beta": 0.10,
    "acceleration_sigma": 0.010,
    "posterior_temperature": 0.20,
}
ROW_SCHEMA = pa.schema(
    [
        pa.field("well", pa.string(), nullable=False),
        pa.field("row_id", pa.int32(), nullable=False),
        pa.field("truth", pa.float32(), nullable=False),
        pa.field("carry", pa.float32(), nullable=False),
        pa.field("global_u", pa.float32(), nullable=False),
    ]
)


def development_files() -> list[str]:
    """Return all 593 development files after name-only lockbox exclusion."""

    lockbox = load_lockbox()
    files = sorted(select_development_files(593, 20260725, lockbox=lockbox))
    wells = {Path(path).name.split("__", maxsplit=1)[0] for path in files}
    if len(files) != 593 or len(wells) != 593 or wells & lockbox:
        raise RuntimeError("development file selection failed lockbox isolation")
    return files


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=Path, default=DEFAULT_ROWS)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.rows.exists() or args.summary.exists():
        raise FileExistsError(
            "refusing to overwrite an existing Track-B result; choose new output paths"
        )
    args.rows.parent.mkdir(parents=True, exist_ok=True)
    args.summary.parent.mkdir(parents=True, exist_ok=True)

    files = development_files()
    started = time.time()
    total_rows = 0
    total_sse = 0.0
    carry_sse = 0.0
    fallback_count = 0
    per_well: list[dict[str, object]] = []
    writer = pq.ParquetWriter(
        args.rows,
        ROW_SCHEMA,
        compression="zstd",
        compression_level=9,
        use_dictionary=["well"],
    )
    try:
        for position, path in enumerate(files, start=1):
            well = Path(path).name.split("__", maxsplit=1)[0]
            # The well has already passed name-only lockbox exclusion.
            hw = pd.read_csv(path)
            tw = pd.read_csv(path.replace("__horizontal_well.csv", "__typewell.csv"))
            known = np.isfinite(hw["TVT_input"].to_numpy(dtype=float))
            if not known.any():
                raise RuntimeError(f"development well has no PS anchor: {well}")
            row_ids = np.arange(len(hw), dtype=np.int32)
            ps_index = int(np.flatnonzero(known)[-1])
            mask = ~known & (row_ids > ps_index)
            truth = hw["TVT"].to_numpy(dtype=float)[mask]
            if len(truth) < 1 or not np.isfinite(truth).all():
                raise RuntimeError(f"invalid development target rows: {well}")

            result = predict_well_global_u(
                hw.loc[:, INFERENCE_COLUMNS].copy(),
                tw,
                **FIXED_GLOBAL_PARAMS,
            )
            prediction = np.asarray(result.posterior_mean[mask], dtype=float)
            carry = np.full(len(truth), float(hw.loc[known, "TVT_input"].iloc[-1]))
            if not np.isfinite(prediction).all():
                raise RuntimeError(f"non-finite Track-B prediction: {well}")

            error = truth - prediction
            baseline_error = truth - carry
            well_sse = float(np.sum(error**2))
            well_carry_sse = float(np.sum(baseline_error**2))
            batch = pa.Table.from_arrays(
                [
                    pa.array([well] * len(truth), type=pa.string()),
                    pa.array(row_ids[mask], type=pa.int32()),
                    pa.array(truth.astype(np.float32), type=pa.float32()),
                    pa.array(carry.astype(np.float32), type=pa.float32()),
                    pa.array(prediction.astype(np.float32), type=pa.float32()),
                ],
                schema=ROW_SCHEMA,
            )
            writer.write_table(batch)

            total_rows += len(truth)
            total_sse += well_sse
            carry_sse += well_carry_sse
            fallback_count += int(result.fallback_used)
            per_well.append(
                {
                    "well": well,
                    "rows": int(len(truth)),
                    "global_u_sse": well_sse,
                    "carry_sse": well_carry_sse,
                    "global_u_rmse": float(np.sqrt(well_sse / len(truth))),
                    "carry_rmse": float(np.sqrt(well_carry_sse / len(truth))),
                    "mode_distance": float(result.mode_distance),
                    "mode_weight": float(result.mode_weight),
                    "best_path_cost": float(result.best_path_cost),
                    "second_path_cost": float(result.second_path_cost),
                    "fallback_used": bool(result.fallback_used),
                    "fallback_reason": result.fallback_reason,
                }
            )
            if position == 1 or position % 10 == 0 or position == len(files):
                pooled = float(np.sqrt(total_sse / total_rows))
                print(
                    f"[development {position:03d}/{len(files):03d}] "
                    f"{well} rows={len(truth)} global_u_pooled={pooled:.6f}",
                    flush=True,
                )
    finally:
        writer.close()

    elapsed = time.time() - started
    max_rss = float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    # macOS reports bytes; Linux reports KiB.
    peak_memory_mb = max_rss / (1024.0**2) if os.uname().sysname == "Darwin" else max_rss / 1024.0
    summary = {
        "source_label": "[自测]",
        "scope": "593-well development set; C-lockbox excluded by filename before truth load",
        "development_wells": len(per_well),
        "development_rows": int(total_rows),
        "sealed_lockbox_wells": 180,
        "lockbox_truth_rows_loaded": 0,
        "global_params": FIXED_GLOBAL_PARAMS,
        "global_u_pooled_rmse": float(np.sqrt(total_sse / total_rows)),
        "carry_pooled_rmse": float(np.sqrt(carry_sse / total_rows)),
        "fallback_count": int(fallback_count),
        "failed_wells": 0,
        "elapsed_seconds": float(elapsed),
        "peak_memory_mb": peak_memory_mb,
        "within_kaggle_9h_projected_from_local_run": bool(elapsed <= 9 * 3600),
        "rows_path": str(args.rows),
        "per_well": per_well,
    }
    args.summary.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: value for key, value in summary.items() if key != "per_well"}, indent=2))


if __name__ == "__main__":
    main()
