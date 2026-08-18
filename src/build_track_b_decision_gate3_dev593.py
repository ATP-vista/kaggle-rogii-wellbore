"""Build a strict dev593-only G3.2 OOF artifact for the Track-B decision.

The authoritative development manifest is resolved from file names before any
raw horizontal/typewell CSV is opened.  No C-lockbox well is loaded, scored, or
persisted.  The feature cache produced here is project-generated and contains
only the 593 development wells.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from neighbors import NEIGHBOR_FEATURE_GROUPS
from residual_gbm import (
    HW_INFERENCE_COLUMNS,
    assert_no_leakage,
    build_well_features,
    infer_feature_columns,
    predict_pf_with_diagnostics,
    residual_to_tvt,
)
from validate_p1_p2 import _random_splits, train_variant_oof


ROOT = Path(__file__).resolve().parents[1]
TRAIN_DIR = ROOT / "data" / "raw" / "train"
DEV_MANIFEST = ROOT / "data" / "processed" / "C_DEVELOPMENT_WELLS_593.json"
LOCKBOX_MANIFEST = ROOT / "data" / "processed" / "C_LOCKBOX_DO_NOT_PEEK.json"
EXPECTED_DEV_SHA256 = (
    "e7c6ed048b7f9e14f854c01bf978b8e7aee2bbc0673fbad448ac5e5d7d6463d0"
)
EXPECTED_LOCKBOX_SHA256 = (
    "3e7d5e6b218178f7fd40d16e517ac220467f099cfc60b64f8e44696b2bacb2c5"
)


def _well_ids_sha256(wells: list[str]) -> str:
    return hashlib.sha256(("\n".join(wells) + "\n").encode()).hexdigest()


def _load_split() -> tuple[list[str], set[str]]:
    development = json.loads(DEV_MANIFEST.read_text(encoding="utf-8"))
    lockbox = json.loads(LOCKBOX_MANIFEST.read_text(encoding="utf-8"))
    dev_wells = [str(well) for well in development["well_ids"]]
    lockbox_wells = {str(well) for well in lockbox["well_ids"]}
    checks = {
        "development_status": development.get("status") == "development_only",
        "lockbox_status": lockbox.get("status") == "sealed",
        "development_count": len(dev_wells) == 593 == len(set(dev_wells)),
        "lockbox_count": len(lockbox_wells) == 180,
        "disjoint": not (set(dev_wells) & lockbox_wells),
        "development_sha": (
            _well_ids_sha256(dev_wells)
            == development.get("well_ids_sha256")
            == EXPECTED_DEV_SHA256
        ),
        "lockbox_sha": (
            _well_ids_sha256(sorted(lockbox_wells))
            == lockbox.get("well_ids_sha256")
            == EXPECTED_LOCKBOX_SHA256
        ),
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise RuntimeError(f"authoritative split verification failed: {failed}")
    all_wells = {
        path.name.replace("__horizontal_well.csv", "")
        for path in TRAIN_DIR.glob("*__horizontal_well.csv")
    }
    if len(all_wells) != 773 or set(dev_wells) | lockbox_wells != all_wells:
        raise RuntimeError("773 = dev593 + lockbox180 invariant failed")
    print(
        json.dumps(
            {
                "source_label": "[自测]",
                "development_wells": len(dev_wells),
                "development_well_ids_sha256": EXPECTED_DEV_SHA256,
                "lockbox_wells": len(lockbox_wells),
                "lockbox_well_ids_sha256": EXPECTED_LOCKBOX_SHA256,
                "development_lockbox_overlap": 0,
                "total_wells": len(all_wells),
            },
            sort_keys=True,
        ),
        flush=True,
    )
    return dev_wells, lockbox_wells


def _build_one(path: Path, *, particles: int, seeds: int) -> pd.DataFrame:
    well = path.name.replace("__horizontal_well.csv", "")
    hw = pd.read_csv(path)
    tw = pd.read_csv(path.with_name(f"{well}__typewell.csv"))
    pf = predict_pf_with_diagnostics(
        hw.loc[:, HW_INFERENCE_COLUMNS].copy(),
        tw,
        n_seeds=seeds,
        likelihood_scale=5.0,
        n_particles=particles,
        reference_core=True,
    )
    return build_well_features(well, hw, tw, pf=pf, include_target=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--feature-cache",
        type=Path,
        default=ROOT
        / "data"
        / "processed"
        / "track_b_decision_20260725_dev593_features.parquet",
    )
    parser.add_argument(
        "--rows",
        type=Path,
        default=ROOT
        / "data"
        / "processed"
        / "track_b_decision_20260725_gate3_rows.parquet",
    )
    parser.add_argument(
        "--summary",
        type=Path,
        default=ROOT
        / "data"
        / "processed"
        / "track_b_decision_20260725_gate3_summary.json",
    )
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--particles", type=int, default=500)
    parser.add_argument("--seeds", type=int, default=8)
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--train-stride", type=int, default=5)
    parser.add_argument(
        "--reuse-feature-cache",
        action="store_true",
        help=(
            "Reuse the project-generated dev593-only Parquet after validating "
            "its exact membership; never permits an all-773 or pickle cache."
        ),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    for output in (args.rows, args.summary):
        if output.exists():
            raise FileExistsError(f"refusing to overwrite: {output}")
        output.parent.mkdir(parents=True, exist_ok=True)
    if args.feature_cache.exists() and not args.reuse_feature_cache:
        raise FileExistsError(f"refusing to overwrite: {args.feature_cache}")
    args.feature_cache.parent.mkdir(parents=True, exist_ok=True)

    dev_wells, lockbox_wells = _load_split()
    raw_paths = {
        well: TRAIN_DIR / f"{well}__horizontal_well.csv" for well in dev_wells
    }
    if set(raw_paths) & lockbox_wells:
        raise RuntimeError("lockbox path resolved before feature build")
    missing = [str(path) for path in raw_paths.values() if not path.exists()]
    if missing:
        raise FileNotFoundError(f"missing development raw paths: {missing[:3]}")

    started = time.time()
    if args.reuse_feature_cache:
        print(
            json.dumps(
                {
                    "stage": "reuse_project_dev593_feature_parquet",
                    "feature_cache": str(args.feature_cache),
                    "third_party_pickle_loaded": False,
                },
                sort_keys=True,
            ),
            flush=True,
        )
        frame = pd.read_parquet(args.feature_cache)
        feature_seconds = 0.0
    else:
        print(
            json.dumps(
                {
                    "stage": "build_dev593_features_from_raw",
                    "particles": args.particles,
                    "seeds": args.seeds,
                    "jobs": args.jobs,
                    "project_generated_cache": str(args.feature_cache),
                    "third_party_pickle_loaded": False,
                },
                sort_keys=True,
            ),
            flush=True,
        )
        parts = Parallel(n_jobs=args.jobs, prefer="threads", verbose=10)(
            delayed(_build_one)(
                raw_paths[well],
                particles=args.particles,
                seeds=args.seeds,
            )
            for well in dev_wells
        )
        frame = pd.concat(parts, ignore_index=True)
        feature_seconds = time.time() - started
    actual_wells = set(frame["well"].astype(str))
    if actual_wells != set(dev_wells) or actual_wells & lockbox_wells:
        raise RuntimeError("feature frame membership differs from authoritative dev593")
    if frame.duplicated(["well", "row_index"]).any():
        raise RuntimeError("duplicate dev593 feature row keys")
    if not args.reuse_feature_cache:
        frame.to_parquet(args.feature_cache, index=False, compression="zstd")
    print(
        json.dumps(
            {
                "stage": "dev593_features_complete",
                "rows": len(frame),
                "wells": int(frame["well"].nunique()),
                "columns": len(frame.columns),
                "elapsed_seconds": feature_seconds,
            },
            sort_keys=True,
        ),
        flush=True,
    )

    expected_base_neighbor_columns = (
        "nb_tvt",
        "nb_delta",
        "nb_pf_diff",
        "nb_dip",
        "nb_dU_min",
        "nb_dU_max",
    )
    actual_base_neighbor_columns = tuple(NEIGHBOR_FEATURE_GROUPS["base"])
    if actual_base_neighbor_columns != expected_base_neighbor_columns:
        raise RuntimeError(
            "G3.2 base neighbor contract changed: "
            f"{actual_base_neighbor_columns}"
        )
    base_feature_columns = infer_feature_columns(frame)
    feature_columns = [
        *base_feature_columns,
        *actual_base_neighbor_columns,
    ]
    assert_no_leakage(feature_columns)
    if len(base_feature_columns) != 76 or len(feature_columns) != 82:
        raise RuntimeError(
            "G3.2 feature count mismatch: "
            f"base={len(base_feature_columns)} total={len(feature_columns)}"
        )
    print(
        json.dumps(
            {
                "stage": "g32base82_contract_verified",
                "base_feature_count": len(base_feature_columns),
                "neighbor_feature_columns": actual_base_neighbor_columns,
                "neighbor_feature_count": len(actual_base_neighbor_columns),
                "feature_count": len(feature_columns),
                "leakage_audit": "OK",
            },
            sort_keys=True,
        ),
        flush=True,
    )
    splits = _random_splits(frame, n_splits=args.folds, seed=args.seed)
    raw_predictions, report_map = train_variant_oof(
        frame,
        raw_paths={well: str(path) for well, path in raw_paths.items()},
        splits=splits,
        variants={"gate3_g32": ("base",)},
        seed=args.seed,
        train_stride=args.train_stride,
        neighbor_stride=5,
        n_neighbors=8,
        local_points=8,
        smoothing_ft=25.0,
        dip_window=21,
        jobs=args.jobs,
    )
    raw_oof = raw_predictions["gate3_g32"]
    fold_reports = report_map["gate3_g32"]
    gate3_tvt = residual_to_tvt(
        frame.loc[:, ["baseline", "md_since"]],
        raw_oof,
        tau=85.0,
    )
    truth = frame["truth"].to_numpy(dtype=float)
    if not np.isfinite(gate3_tvt).all() or not np.isfinite(truth).all():
        raise RuntimeError("non-finite G3.2 OOF output")
    rows = pd.DataFrame(
        {
            "well": frame["well"].astype(str),
            "row_id": frame["row_index"].to_numpy(dtype=np.int32),
            "truth": truth.astype(np.float32),
            "gate3": gate3_tvt.astype(np.float32),
        }
    )
    rows.to_parquet(args.rows, index=False, compression="zstd")
    rmse = float(np.sqrt(np.mean((truth - gate3_tvt) ** 2)))
    summary = {
        "source_label": "[自测]",
        "candidate": "gate3 G3.2 bias-invariant neighbor residual GBM",
        "scope": "authoritative dev593 only; C-lockbox excluded before raw data load",
        "development_manifest": str(DEV_MANIFEST.relative_to(ROOT)),
        "development_well_ids_sha256": EXPECTED_DEV_SHA256,
        "lockbox_well_ids_sha256": EXPECTED_LOCKBOX_SHA256,
        "development_wells": int(rows["well"].nunique()),
        "development_rows": int(len(rows)),
        "lockbox_wells_loaded": 0,
        "lockbox_rows_loaded": 0,
        "duplicate_keys": int(rows.duplicated(["well", "row_id"]).sum()),
        "nan_counts": {
            column: int(rows[column].isna().sum())
            for column in ("truth", "gate3")
        },
        "pooled_rmse": rmse,
        "feature_count": len(feature_columns),
        "feature_columns": feature_columns,
        "base_feature_count": len(base_feature_columns),
        "neighbor_feature_columns": list(actual_base_neighbor_columns),
        "neighbor_feature_group": "base (original G3.2 six features only)",
        "feature_cache": str(args.feature_cache),
        "feature_cache_boundary": (
            "project-generated in this run from authoritative dev593 raw files; "
            "no third-party pickle and no all-773 pickle loaded"
        ),
        "parameters": {
            "particles": args.particles,
            "pf_seeds": args.seeds,
            "folds": args.folds,
            "groupkfold_seed": args.seed,
            "train_stride": args.train_stride,
            "neighbor_stride": 5,
            "neighbors": 8,
            "local_points": 8,
            "smoothing_ft": 25.0,
            "dip_window": 21,
            "tau": 85.0,
        },
        "fold_reports": fold_reports,
        "feature_build_seconds": feature_seconds,
        "elapsed_seconds": time.time() - started,
        "rows_path": str(args.rows),
    }
    args.summary.write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            summary,
            indent=2,
            sort_keys=True,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
