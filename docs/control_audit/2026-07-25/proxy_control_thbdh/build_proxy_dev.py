"""Build a development-only proxy-control artifact without inspecting C metrics.

The source NPZ is always opened with ``allow_pickle=False``.  CSV record batches
are classified against the sealed lockbox immediately after parsing; target and
prediction arrays are accessed only for development rows.
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pacsv
import pyarrow.parquet as pq


ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
LOCKBOX_PATH = ROOT / "data/processed/C_LOCKBOX_DO_NOT_PEEK.json"
TRAIN_DIR = ROOT / "data/raw/train"
NPZ_PATH = HERE / "oof_val_predictions.npz"
META_PATH = HERE / "oof_val_meta.csv"
PARQUET_PATH = HERE / "proxy_control_thbdh_dev593.parquet"
SUMMARY_PATH = HERE / "proxy_control_thbdh_summary.json"

SOURCE_LABEL = "[公开][代理]"
SOURCE_DATE = "2026-05-11"
PROXY_NOTE = "Mechanical row mean of 8 unidentified OOF prediction columns."


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_record(path: Path) -> dict[str, object]:
    stat = path.stat()
    return {
        "name": path.name,
        "bytes": stat.st_size,
        "sha256": sha256(path),
        "mtime_utc": datetime.fromtimestamp(
            stat.st_mtime, tz=timezone.utc
        ).isoformat(),
    }


def finite_rmse(sum_squared_error: float, count: int, nan_count: int) -> float | None:
    if count == 0 or nan_count:
        return None
    return math.sqrt(sum_squared_error / count)


def main() -> None:
    lockbox = json.loads(LOCKBOX_PATH.read_text())
    if lockbox["status"] != "sealed":
        raise RuntimeError("C lockbox is not sealed")
    lockbox_wells = frozenset(str(value) for value in lockbox["well_ids"])
    if len(lockbox_wells) != int(lockbox["lockbox_wells"]):
        raise RuntimeError("C lockbox well count does not match its manifest")

    train_wells = frozenset(
        path.name.split("__", 1)[0]
        for path in TRAIN_DIR.glob("*__horizontal_well.csv")
    )
    expected_development_wells = train_wells - lockbox_wells
    if len(train_wells) != int(lockbox["total_wells"]):
        raise RuntimeError("Training filename count does not match lockbox manifest")
    if len(expected_development_wells) != int(lockbox["development_wells"]):
        raise RuntimeError("Development filename count does not match lockbox manifest")

    source_files = [file_record(NPZ_PATH), file_record(META_PATH)]

    with np.load(NPZ_PATH, allow_pickle=False) as archive:
        npz_keys = list(archive.files)
        if npz_keys != ["predictions", "target", "val_indices"]:
            raise RuntimeError(f"Unexpected NPZ keys: {npz_keys}")
        predictions = archive["predictions"]
        npz_target = archive["target"]
        val_indices = archive["val_indices"]

        if predictions.dtype != np.float32 or predictions.ndim != 2:
            raise RuntimeError(
                f"Unexpected predictions shape/dtype: {predictions.shape}/{predictions.dtype}"
            )
        row_count, prediction_count = predictions.shape
        if npz_target.shape != (row_count,) or val_indices.shape != (row_count,):
            raise RuntimeError("NPZ arrays have inconsistent row counts")

        reader = pacsv.open_csv(
            META_PATH,
            read_options=pacsv.ReadOptions(block_size=16 * 1024 * 1024),
            convert_options=pacsv.ConvertOptions(
                column_types={
                    "well": pa.string(),
                    "id": pa.string(),
                    "target": pa.float32(),
                    "last_known_tvt": pa.float32(),
                    "md_since": pa.float32(),
                    "pf_ancc": pa.float32(),
                    "aug_k": pa.float32(),
                }
            ),
        )

        lockbox_values = pa.array(sorted(lockbox_wells), type=pa.string())
        prediction_names = [f"prediction_{index}" for index in range(prediction_count)]
        sse = np.zeros(prediction_count + 1, dtype=np.float64)
        finite_counts = np.zeros(prediction_count + 1, dtype=np.int64)
        nan_counts = np.zeros(prediction_count + 1, dtype=np.int64)
        dev_wells_seen: set[str] = set()
        all_wells_seen: set[str] = set()
        dev_ids_seen: set[str] = set()
        dev_rows = 0
        offset = 0
        target_max_abs_diff = 0.0
        writer: pq.ParquetWriter | None = None
        temp_parquet = PARQUET_PATH.with_suffix(".tmp.parquet")

        if temp_parquet.exists():
            temp_parquet.unlink()

        try:
            for batch in reader:
                batch_rows = batch.num_rows
                well_array = batch.column(batch.schema.get_field_index("well"))

                # Mandatory first operation on each Arrow batch: classify and exclude C.
                is_lockbox = pc.is_in(well_array, value_set=lockbox_values)
                is_development = pc.invert(is_lockbox)
                development_batch = batch.filter(is_development)
                relative_development_rows = np.flatnonzero(
                    np.asarray(is_development, dtype=bool)
                )

                # Overall well coverage is structural only and is inspected after
                # the exclusion mask exists. No C target/prediction is accessed.
                all_wells_seen.update(
                    value.as_py() for value in pc.unique(well_array) if value.is_valid
                )

                absolute_rows = offset + relative_development_rows
                development_predictions = predictions[absolute_rows]
                development_npz_target = npz_target[absolute_rows]
                development_val_indices = val_indices[absolute_rows]

                development_meta_target = (
                    development_batch.column(
                        development_batch.schema.get_field_index("target")
                    )
                    .to_numpy(zero_copy_only=False)
                    .astype(np.float32, copy=False)
                )
                finite_target_pair = np.isfinite(development_meta_target) & np.isfinite(
                    development_npz_target
                )
                if finite_target_pair.any():
                    batch_max_abs_diff = float(
                        np.max(
                            np.abs(
                                development_meta_target[finite_target_pair]
                                - development_npz_target[finite_target_pair]
                            )
                        )
                    )
                    target_max_abs_diff = max(target_max_abs_diff, batch_max_abs_diff)

                proxy_mean = np.mean(
                    development_predictions, axis=1, dtype=np.float32
                )
                metric_predictions = np.column_stack(
                    [development_predictions, proxy_mean]
                )
                for column_index in range(prediction_count + 1):
                    column = metric_predictions[:, column_index]
                    finite = np.isfinite(column) & np.isfinite(development_npz_target)
                    finite_counts[column_index] += int(finite.sum())
                    nan_counts[column_index] += int((~finite).sum())
                    if finite.any():
                        errors = (
                            column[finite].astype(np.float64)
                            - development_npz_target[finite].astype(np.float64)
                        )
                        sse[column_index] += float(np.dot(errors, errors))

                development_wells = development_batch.column(
                    development_batch.schema.get_field_index("well")
                )
                development_ids = development_batch.column(
                    development_batch.schema.get_field_index("id")
                )
                dev_wells_seen.update(
                    value.as_py()
                    for value in pc.unique(development_wells)
                    if value.is_valid
                )
                dev_ids_seen.update(
                    str(value.as_py())
                    for value in pc.unique(development_ids)
                    if value.is_valid
                )

                arrays: list[pa.Array | pa.ChunkedArray] = [
                    development_wells,
                    development_ids,
                    pa.array(development_npz_target, type=pa.float32()),
                    pa.array(development_val_indices, type=pa.int64()),
                ]
                names = ["well", "id", "target", "val_index"]
                for prediction_index, prediction_name in enumerate(prediction_names):
                    arrays.append(
                        pa.array(
                            development_predictions[:, prediction_index],
                            type=pa.float32(),
                        )
                    )
                    names.append(prediction_name)
                arrays.append(pa.array(proxy_mean, type=pa.float32()))
                names.append("proxy_prediction_mean")
                output_table = pa.Table.from_arrays(arrays, names=names)
                if writer is None:
                    metadata = dict(output_table.schema.metadata or {})
                    metadata.update(
                        {
                            b"source_label": SOURCE_LABEL.encode(),
                            b"source_date": SOURCE_DATE.encode(),
                            b"proxy_status": b"not formal rho",
                            b"proxy_note": PROXY_NOTE.encode(),
                            b"lockbox_policy": b"C excluded before target/prediction access",
                        }
                    )
                    output_table = output_table.replace_schema_metadata(metadata)
                    writer = pq.ParquetWriter(
                        temp_parquet,
                        output_table.schema,
                        compression="zstd",
                        compression_level=6,
                        use_dictionary=["well"],
                    )
                writer.write_table(output_table)
                dev_rows += development_batch.num_rows
                offset += batch_rows
        finally:
            if writer is not None:
                writer.close()

        if offset != row_count:
            raise RuntimeError(f"CSV/NPZ row mismatch: csv={offset}, npz={row_count}")
        if dev_wells_seen != expected_development_wells:
            missing = sorted(expected_development_wells - dev_wells_seen)
            unexpected = sorted(dev_wells_seen - expected_development_wells)
            raise RuntimeError(
                f"Development well mismatch: missing={missing}, unexpected={unexpected}"
            )
        if all_wells_seen != train_wells:
            raise RuntimeError(
                "Source metadata does not structurally cover the 773 training wells"
            )
        if target_max_abs_diff != 0.0:
            raise RuntimeError(
                f"Development target alignment mismatch: max_abs_diff={target_max_abs_diff}"
            )
        if dev_rows != len(dev_ids_seen):
            raise RuntimeError(
                f"Development IDs are not unique: rows={dev_rows}, ids={len(dev_ids_seen)}"
            )

        temp_parquet.replace(PARQUET_PATH)

        metric_names = prediction_names + ["proxy_prediction_mean"]
        development_metrics = {}
        for index, name in enumerate(metric_names):
            development_metrics[name] = {
                "rows": int(finite_counts[index]),
                "nan_or_nonfinite_rows": int(nan_counts[index]),
                "pooled_rmse": finite_rmse(
                    float(sse[index]),
                    int(finite_counts[index]),
                    int(nan_counts[index]),
                ),
            }

        summary = {
            "source_label": SOURCE_LABEL,
            "source_date": SOURCE_DATE,
            "status": "proxy only; must not be treated as formal rho",
            "proxy_definition": PROXY_NOTE,
            "safety": {
                "np_load_allow_pickle": False,
                "third_party_pickle_or_torch_loaded_locally": False,
                "lockbox_status": lockbox["status"],
                "lockbox_wells_in_output": 0,
                "lockbox_exclusion": (
                    "Applied as the first operation on every Arrow record batch; "
                    "targets and predictions were accessed only at development indices."
                ),
            },
            "source_files": source_files,
            "npz": {
                "keys": npz_keys,
                "arrays": {
                    key: {
                        "shape": list(archive[key].shape),
                        "dtype": str(archive[key].dtype),
                    }
                    for key in npz_keys
                },
            },
            "metadata_csv": {
                "columns": reader.schema.names,
                "rows": row_count,
                "unique_wells_structural_only": len(all_wells_seen),
                "covers_all_773_training_wells": True,
            },
            "development_only": {
                "wells": len(dev_wells_seen),
                "rows": dev_rows,
                "unique_ids": len(dev_ids_seen),
                "target_alignment_max_abs_diff": target_max_abs_diff,
                "metrics": development_metrics,
            },
            "output_parquet": file_record(PARQUET_PATH),
        }
        SUMMARY_PATH.write_text(
            json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
