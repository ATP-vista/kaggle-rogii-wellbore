"""Verify C-lockbox split invariants without loading labels or predictions."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
TRAIN_DIR = ROOT / "data" / "raw" / "train"
BENCHMARK_CSV = (
    ROOT
    / "data"
    / "processed"
    / "gate2_features_w773_sample2026_p500_s8_benchmark_oof_per_well.csv"
)
LOCKBOX_MANIFEST = (
    ROOT / "data" / "processed" / "C_LOCKBOX_DO_NOT_PEEK.json"
)
DEVELOPMENT_MANIFEST = (
    ROOT / "data" / "processed" / "C_DEVELOPMENT_WELLS_593.json"
)
CHECKSUM_MANIFEST = (
    ROOT / "data" / "processed" / "C_LOCKBOX_SPLIT_SHA256SUMS.txt"
)


def _well_ids_sha256(wells: list[str]) -> str:
    payload = ("\n".join(wells) + "\n").encode()
    return hashlib.sha256(payload).hexdigest()


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_benchmark() -> tuple[list[str], dict[str, int]]:
    with BENCHMARK_CSV.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    wells = sorted(row["well"].strip() for row in rows)
    split_counts = {
        split: sum(row["split"].strip() == split for row in rows)
        for split in ("A-tune", "B-heldout")
    }
    return wells, split_counts


def _check(name: str, condition: bool, detail: str) -> None:
    status = "OK" if condition else "FAIL"
    print(f"{status} {name}: {detail}")
    if not condition:
        raise AssertionError(name)


def main() -> None:
    all_wells = sorted(
        path.name.replace("__horizontal_well.csv", "")
        for path in TRAIN_DIR.glob("*__horizontal_well.csv")
    )
    benchmark_wells, split_counts = _load_benchmark()
    lockbox = json.loads(LOCKBOX_MANIFEST.read_text(encoding="utf-8"))
    development = json.loads(DEVELOPMENT_MANIFEST.read_text(encoding="utf-8"))
    lockbox_wells = lockbox["well_ids"]
    development_wells = development["well_ids"]
    all_set = set(all_wells)
    benchmark_set = set(benchmark_wells)
    candidate_set = all_set - benchmark_set
    lockbox_set = set(lockbox_wells)
    development_set = set(development_wells)
    nonbenchmark_development = development_set - benchmark_set

    _check("training unique", len(all_wells) == len(all_set), f"{len(all_set)}")
    _check("training total", len(all_set) == 773, f"{len(all_set)} == 773")
    _check(
        "benchmark unique",
        len(benchmark_wells) == len(benchmark_set),
        f"{len(benchmark_set)}",
    )
    _check(
        "benchmark total",
        len(benchmark_set) == 150,
        f"{len(benchmark_set)} == 150",
    )
    _check(
        "benchmark split counts",
        split_counts == {"A-tune": 75, "B-heldout": 75},
        str(split_counts),
    )
    _check(
        "benchmark subset training",
        benchmark_set <= all_set,
        f"missing={len(benchmark_set - all_set)}",
    )
    _check(
        "candidate pool",
        len(candidate_set) == 623,
        f"{len(candidate_set)} == 623",
    )
    _check(
        "lockbox list sorted unique",
        lockbox_wells == sorted(lockbox_set),
        f"list={len(lockbox_wells)} unique={len(lockbox_set)}",
    )
    _check(
        "lockbox total",
        len(lockbox_set) == 180,
        f"{len(lockbox_set)} == 180",
    )
    _check(
        "lockbox benchmark overlap",
        not lockbox_set & benchmark_set,
        f"{len(lockbox_set & benchmark_set)} == 0",
    )
    _check(
        "lockbox subset candidate",
        lockbox_set <= candidate_set,
        f"outside={len(lockbox_set - candidate_set)}",
    )
    _check(
        "nonbenchmark development",
        len(nonbenchmark_development) == 443,
        f"{len(nonbenchmark_development)} == 443",
    )
    _check(
        "benchmark fully in development",
        benchmark_set <= development_set,
        f"missing={len(benchmark_set - development_set)}",
    )
    _check(
        "development list sorted unique",
        development_wells == sorted(development_set),
        f"list={len(development_wells)} unique={len(development_set)}",
    )
    _check(
        "development total",
        len(development_set) == 593,
        f"{len(development_set)} == 593",
    )
    _check(
        "lockbox development disjoint",
        not lockbox_set & development_set,
        f"{len(lockbox_set & development_set)} == 0",
    )
    _check(
        "full 773 union",
        lockbox_set | development_set == all_set,
        f"union={len(lockbox_set | development_set)}",
    )
    _check(
        "candidate partition",
        lockbox_set | nonbenchmark_development == candidate_set,
        f"union={len(lockbox_set | nonbenchmark_development)}",
    )
    expected_indices = np.sort(
        np.random.default_rng(lockbox["seed"]).choice(
            len(candidate_set),
            size=180,
            replace=False,
        )
    )
    candidate_wells = sorted(candidate_set)
    expected_lockbox = [
        candidate_wells[int(index)] for index in expected_indices
    ]
    _check(
        "deterministic redraw",
        expected_lockbox == lockbox_wells,
        f"seed={lockbox['seed']} exact_match={expected_lockbox == lockbox_wells}",
    )
    lockbox_ids_sha = _well_ids_sha256(lockbox_wells)
    development_ids_sha = _well_ids_sha256(development_wells)
    _check(
        "lockbox well_ids sha256",
        lockbox_ids_sha == lockbox["well_ids_sha256"],
        lockbox_ids_sha,
    )
    _check(
        "development well_ids sha256",
        development_ids_sha == development["well_ids_sha256"],
        development_ids_sha,
    )
    checksum_rows = {}
    for line in CHECKSUM_MANIFEST.read_text(encoding="utf-8").splitlines():
        digest, relative_path = line.split("  ", maxsplit=1)
        checksum_rows[relative_path] = digest
    for path in (LOCKBOX_MANIFEST, DEVELOPMENT_MANIFEST, BENCHMARK_CSV):
        relative_path = str(path.relative_to(ROOT))
        actual = _file_sha256(path)
        _check(
            f"artifact sha256 {relative_path}",
            checksum_rows.get(relative_path) == actual,
            actual,
        )
    print("RESULT: OK - sealed split invariants verified; no scores computed")


if __name__ == "__main__":
    main()
