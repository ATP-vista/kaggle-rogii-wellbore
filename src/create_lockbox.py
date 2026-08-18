"""Create the benchmark-excluded C-lockbox and development manifests once.

Selection reads training file names plus the historical benchmark's ``well`` and
``split`` columns.  It never loads TVT, features, predictions, or pickle files.
The resulting manifests must not be regenerated after candidate development.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TRAIN_DIR = ROOT / "data" / "raw" / "train"
DEFAULT_BENCHMARK_CSV = (
    ROOT
    / "data"
    / "processed"
    / "gate2_features_w773_sample2026_p500_s8_benchmark_oof_per_well.csv"
)
DEFAULT_LOCKBOX_OUTPUT = (
    ROOT / "data" / "processed" / "C_LOCKBOX_DO_NOT_PEEK.json"
)
DEFAULT_DEVELOPMENT_OUTPUT = (
    ROOT / "data" / "processed" / "C_DEVELOPMENT_WELLS_593.json"
)
DEFAULT_CHECKSUM_OUTPUT = (
    ROOT / "data" / "processed" / "C_LOCKBOX_SPLIT_SHA256SUMS.txt"
)
BENCHMARK_SPLITS = {"A-tune", "B-heldout"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-dir", type=Path, default=DEFAULT_TRAIN_DIR)
    parser.add_argument(
        "--benchmark-csv",
        type=Path,
        default=DEFAULT_BENCHMARK_CSV,
    )
    parser.add_argument(
        "--lockbox-output",
        type=Path,
        default=DEFAULT_LOCKBOX_OUTPUT,
    )
    parser.add_argument(
        "--development-output",
        type=Path,
        default=DEFAULT_DEVELOPMENT_OUTPUT,
    )
    parser.add_argument(
        "--checksum-output",
        type=Path,
        default=DEFAULT_CHECKSUM_OUTPUT,
    )
    parser.add_argument("--seed", type=int, default=2026072501)
    parser.add_argument("--lockbox-wells", type=int, default=180)
    return parser.parse_args()


def _sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _sha256_well_ids(well_ids: list[str]) -> str:
    return _sha256_bytes(("\n".join(well_ids) + "\n").encode())


def _read_benchmark_wells(path: Path) -> tuple[list[str], dict[str, list[str]]]:
    split_wells = {split: [] for split in sorted(BENCHMARK_SPLITS)}
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {"well", "split"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError(
                f"{path} must contain columns {sorted(required)}; "
                f"found {reader.fieldnames}"
            )
        for row in reader:
            well = row["well"].strip()
            split = row["split"].strip()
            if split not in BENCHMARK_SPLITS:
                raise ValueError(f"unexpected benchmark split {split!r} for {well}")
            split_wells[split].append(well)
    for split, wells in split_wells.items():
        if len(wells) != len(set(wells)):
            raise ValueError(f"duplicate wells in benchmark split {split}")
        split_wells[split] = sorted(wells)
    benchmark_wells = sorted(
        well for wells in split_wells.values() for well in wells
    )
    if len(benchmark_wells) != len(set(benchmark_wells)):
        raise ValueError("a benchmark well occurs in more than one split")
    return benchmark_wells, split_wells


def _write_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    args = parse_args()
    outputs = (
        args.lockbox_output,
        args.development_output,
        args.checksum_output,
    )
    existing = [str(path) for path in outputs if path.exists()]
    if existing:
        raise FileExistsError(
            "refusing to overwrite split artifacts: " + ", ".join(existing)
        )
    well_ids = sorted(
        path.name.replace("__horizontal_well.csv", "")
        for path in args.train_dir.glob("*__horizontal_well.csv")
    )
    if not well_ids:
        raise FileNotFoundError(f"no training wells found under {args.train_dir}")
    if len(well_ids) != len(set(well_ids)):
        raise ValueError("duplicate training well IDs")
    benchmark_wells, split_wells = _read_benchmark_wells(args.benchmark_csv)
    benchmark_set = set(benchmark_wells)
    missing_benchmark = sorted(benchmark_set - set(well_ids))
    if missing_benchmark:
        raise ValueError(
            f"{len(missing_benchmark)} benchmark wells are absent from training"
        )
    candidate_wells = sorted(set(well_ids) - benchmark_set)
    if args.lockbox_wells <= 0 or args.lockbox_wells >= len(candidate_wells):
        raise ValueError(
            "--lockbox-wells must be positive and smaller than the candidate pool"
        )
    rng = np.random.default_rng(args.seed)
    selected_indices = np.sort(
        rng.choice(
            len(candidate_wells),
            size=args.lockbox_wells,
            replace=False,
        )
    )
    lockbox_wells = [candidate_wells[int(index)] for index in selected_indices]
    nonbenchmark_development = sorted(
        set(candidate_wells) - set(lockbox_wells)
    )
    development_wells = sorted(benchmark_set | set(nonbenchmark_development))
    created_at = datetime.now(timezone.utc).isoformat()
    benchmark_source = str(args.benchmark_csv.relative_to(ROOT))
    selection = (
        "Uniform random sample without replacement from the sorted 623-well "
        "candidate pool after removing all 150 historical benchmark wells; "
        "selection reads training file names and benchmark well/split columns "
        "only, with no labels/features/predictions/pickle loaded."
    )
    lockbox_manifest = {
        "name": "C_LOCKBOX_DO_NOT_PEEK",
        "status": "sealed",
        "source_label": "[自测]",
        "created_at_utc": created_at,
        "seed": int(args.seed),
        "selection": selection,
        "benchmark_source": benchmark_source,
        "benchmark_source_sha256": _sha256_file(args.benchmark_csv),
        "total_wells": len(well_ids),
        "historical_benchmark_wells": len(benchmark_wells),
        "candidate_pool_wells": len(candidate_wells),
        "lockbox_wells": len(lockbox_wells),
        "nonbenchmark_development_wells": len(nonbenchmark_development),
        "development_wells": len(development_wells),
        "benchmark_overlap": len(set(lockbox_wells) & benchmark_set),
        "well_ids_sha256": _sha256_well_ids(lockbox_wells),
        "well_ids": lockbox_wells,
        "statistical_limit": (
            "Procedural lockbox from 2026-07-25 onward, not a pristine unseen "
            "set: earlier experiments already reported aggregate OOF results "
            "over the same 773-well pool."
        ),
        "opening_condition": (
            "Open once only after the candidate passes every preregistered "
            "development gate without using these wells for selection."
        ),
        "retired_sets": (
            "B-heldout is retired to development after five peeks: Gate2 blend, "
            "seed sweep, selector, G3.2, and P1."
        ),
        "supersedes": (
            "The earlier seed-20260725 C manifest is retired because 31 of its "
            "180 wells overlapped the historical 150-well benchmark."
        ),
    }
    development_manifest = {
        "name": "C_DEVELOPMENT_WELLS_593",
        "status": "development_only",
        "source_label": "[自测]",
        "created_at_utc": created_at,
        "seed": int(args.seed),
        "authoritative_for": (
            "All Track B/Track C development-only evaluation after the C-lockbox "
            "redraw; exclude C lockbox IDs before loading any truth or predictions."
        ),
        "benchmark_source": benchmark_source,
        "benchmark_source_sha256": _sha256_file(args.benchmark_csv),
        "total_wells": len(well_ids),
        "historical_benchmark_wells": len(benchmark_wells),
        "historical_benchmark_split_counts": {
            split: len(wells) for split, wells in split_wells.items()
        },
        "nonbenchmark_development_wells": len(nonbenchmark_development),
        "development_wells": len(development_wells),
        "lockbox_wells": len(lockbox_wells),
        "well_ids_sha256": _sha256_well_ids(development_wells),
        "well_ids": development_wells,
    }
    _write_json(args.lockbox_output, lockbox_manifest)
    _write_json(args.development_output, development_manifest)
    checksum_lines = [
        f"{_sha256_file(args.lockbox_output)}  "
        f"{args.lockbox_output.relative_to(ROOT)}",
        f"{_sha256_file(args.development_output)}  "
        f"{args.development_output.relative_to(ROOT)}",
        f"{_sha256_file(args.benchmark_csv)}  "
        f"{args.benchmark_csv.relative_to(ROOT)}",
    ]
    args.checksum_output.parent.mkdir(parents=True, exist_ok=True)
    args.checksum_output.write_text(
        "\n".join(checksum_lines) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({key: lockbox_manifest[key] for key in (
        "name",
        "status",
        "seed",
        "total_wells",
        "historical_benchmark_wells",
        "candidate_pool_wells",
        "lockbox_wells",
        "nonbenchmark_development_wells",
        "development_wells",
        "benchmark_overlap",
        "well_ids_sha256",
        "statistical_limit",
        "opening_condition",
        "retired_sets",
        "supersedes",
    )}, indent=2, sort_keys=True))
    print(
        json.dumps(
            {
                "development_manifest": str(args.development_output),
                "development_wells": len(development_wells),
                "development_well_ids_sha256": _sha256_well_ids(
                    development_wells
                ),
                "lockbox_manifest": str(args.lockbox_output),
                "checksum_manifest": str(args.checksum_output),
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
