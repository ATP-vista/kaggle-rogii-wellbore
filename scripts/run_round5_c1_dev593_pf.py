#!/usr/bin/env python3
"""Replay the stochastic R8/arnav PF core on dev593 for Round-5 C1/C2.

This is a local, zero-submission diagnostic.  It uses the project's clean
NumPy reproduction of the public U=TVT+Z particle-filter core, assigns six
explicit independent run seeds, and writes row-level predictions for the
authoritative 593-well development set only.  No sealed-well manifest, raw
file, prediction, or truth is opened.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from particle_filter import predict_well_pf  # noqa: E402
from residual_gbm import HW_INFERENCE_COLUMNS, TW_INFERENCE_COLUMNS  # noqa: E402


SOURCE_NOTEBOOK = (
    ROOT
    / "docs/control_audit/2026-07-25/private_kernel_control_oof_arnav"
    / "rogii-control-oof-arnav-private.ipynb"
)
DEV_MANIFEST = ROOT / "data/processed/C_DEVELOPMENT_WELLS_593.json"
TRAIN_DIR = ROOT / "data/raw/train"
OUT_DIR = (
    ROOT
    / "docs/control_runs/2026-07-29/round5_best_of_n_dev593/local_pf"
)
DEFAULT_OUTPUT = OUT_DIR / "round5_c1_dev593_pf_predictions.parquet"
DEFAULT_REPORT = OUT_DIR / "round5_c1_pf_replay_manifest.json"
DEFAULT_RUN_SEEDS = (
    2026072901,
    2026072902,
    2026072903,
    2026072904,
    2026072905,
    2026072906,
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _source_cell() -> tuple[int, str]:
    notebook = json.loads(SOURCE_NOTEBOOK.read_text(encoding="utf-8"))
    hits = []
    for index, cell in enumerate(notebook["cells"]):
        source = "".join(cell.get("source", []))
        if cell.get("cell_type") == "code" and "def run_pf_ancc(" in source:
            hits.append((index, source))
    if not hits:
        raise RuntimeError("run_pf_ancc source cell was not found")
    index, source = hits[0]
    stop = source.find("class FormationPlaneKNN")
    if stop < 0:
        raise RuntimeError("could not isolate PF source prefix")
    return index, source[:stop]


def _well_seed(run_seed: int, well: str) -> int:
    payload = f"{run_seed}:{well}".encode()
    # Numba accepts signed 32-bit seeds.  Stable hashing avoids Python's
    # process-randomized hash().
    return int.from_bytes(hashlib.sha256(payload).digest()[:4], "little") & 0x7FFFFFFF


def predict_one(well: str, run_seeds: tuple[int, ...]) -> pd.DataFrame:
    hw = pd.read_csv(TRAIN_DIR / f"{well}__horizontal_well.csv")
    tw = pd.read_csv(TRAIN_DIR / f"{well}__typewell.csv").sort_values("TVT")
    model_input = hw.loc[:, HW_INFERENCE_COLUMNS].copy()
    typewell_input = tw.loc[:, TW_INFERENCE_COLUMNS].copy()
    hidden = hw["TVT_input"].isna().to_numpy()
    if int(hidden.sum()) < 1:
        raise RuntimeError(f"{well}: no evaluation rows")
    truth = pd.to_numeric(hw.loc[hidden, "TVT"], errors="coerce").to_numpy(float)
    if not np.isfinite(truth).all():
        raise RuntimeError(f"{well}: non-finite truth in development rows")
    tw_tvt = pd.to_numeric(tw["TVT"], errors="coerce").to_numpy(np.float32)
    tw_gr = pd.to_numeric(tw["GR"], errors="coerce").to_numpy(np.float32)
    if not np.isfinite(tw_tvt).all() or not np.isfinite(tw_gr).all():
        raise RuntimeError(f"{well}: non-finite typewell reference")

    frame = pd.DataFrame(
        {
            "well": well,
            "row_id": hw.index[hidden].to_numpy(np.int32),
            "truth": truth.astype(np.float32),
        }
    )
    for run_number, run_seed in enumerate(run_seeds, start=1):
        prediction = predict_well_pf(
            model_input,
            typewell_input,
            seed=_well_seed(run_seed, well),
            n_particles=500,
            sigma_t0=0.3,
            sigma_v0=0.01,
            sigma_t=0.005,
            sigma_v=0.002,
            rho=0.998,
            ess_fraction=0.5,
            roughen_t=0.1,
            roughen_v=0.001,
            reference_core=True,
        )
        values = np.asarray(prediction, dtype=np.float32)[hidden]
        if len(values) != len(frame) or not np.isfinite(values).all():
            raise RuntimeError(
                f"{well}: invalid PF output for run {run_number}: {len(values)}"
            )
        frame[f"run_{run_number:02d}"] = values
    return frame


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument(
        "--run-seeds",
        type=int,
        nargs="+",
        default=list(DEFAULT_RUN_SEEDS),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if len(args.run_seeds) < 6 or len(set(args.run_seeds)) != len(args.run_seeds):
        raise ValueError("C1 requires at least six unique run seeds")
    run_seeds = tuple(int(value) for value in args.run_seeds)
    dev_manifest = json.loads(DEV_MANIFEST.read_text(encoding="utf-8"))
    wells = [str(value) for value in dev_manifest["well_ids"]]
    if len(wells) != 593 or len(set(wells)) != 593:
        raise RuntimeError("development manifest must contain 593 unique wells")
    for well in wells:
        if not (TRAIN_DIR / f"{well}__horizontal_well.csv").exists():
            raise FileNotFoundError(f"missing development horizontal well: {well}")
        if not (TRAIN_DIR / f"{well}__typewell.csv").exists():
            raise FileNotFoundError(f"missing development typewell: {well}")

    source_cell_index, source_prefix = _source_cell()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    print(
        json.dumps(
            {
                "scope_wells": len(wells),
                "run_count": len(run_seeds),
                "run_seeds": run_seeds,
                "n_particles": 500,
                "jobs": args.jobs,
                "batch_size": args.batch_size,
                "development_well_ids_sha256": dev_manifest["well_ids_sha256"],
                "source_notebook_sha256": sha256(SOURCE_NOTEBOOK),
                "source_cell_index": source_cell_index,
                "source_pf_prefix_sha256": hashlib.sha256(
                    source_prefix.encode()
                ).hexdigest(),
                "c_lockbox_access": "none",
                "competition_submit_authorized": False,
            },
            sort_keys=True,
        ),
        flush=True,
    )

    started = time.time()
    parts: list[pd.DataFrame] = []
    for offset in range(0, len(wells), args.batch_size):
        batch = wells[offset : offset + args.batch_size]
        batch_parts = Parallel(
            n_jobs=args.jobs,
            prefer="threads",
            verbose=5,
        )(delayed(predict_one)(well, run_seeds) for well in batch)
        parts.extend(batch_parts)
        elapsed = time.time() - started
        complete = offset + len(batch)
        print(
            json.dumps(
                {
                    "wells_complete": complete,
                    "wells_total": len(wells),
                    "elapsed_seconds": elapsed,
                    "rate_wells_per_second": complete / max(elapsed, 1e-12),
                },
                sort_keys=True,
            ),
            flush=True,
        )

    output = pd.concat(parts, ignore_index=True)
    run_columns = [f"run_{index:02d}" for index in range(1, len(run_seeds) + 1)]
    if output["well"].nunique() != 593:
        raise RuntimeError("PF replay does not cover exact dev593")
    if set(output["well"].astype(str).unique()) != set(wells):
        raise RuntimeError("PF replay membership differs from dev593")
    if output.duplicated(["well", "row_id"]).any():
        raise RuntimeError("PF replay contains duplicate row keys")
    if output[["truth", *run_columns]].isna().any().any():
        raise RuntimeError("PF replay contains NaN")
    output.to_parquet(args.output, index=False, compression="zstd")
    report = {
        "scope": (
            "clean NumPy reproduction of the public U=TVT+Z PF core, using "
            "R8 run_pf_ancc motion/roughening parameters and explicit "
            "independent run seeds on authoritative dev593"
        ),
        "development_wells": 593,
        "rows": int(len(output)),
        "run_count": len(run_seeds),
        "run_seeds": list(run_seeds),
        "n_particles": 500,
        "well_seed_rule": "sha256(run_seed:well) first uint32 masked to signed int",
        "jobs": args.jobs,
        "elapsed_seconds": time.time() - started,
        "source_notebook": str(SOURCE_NOTEBOOK.relative_to(ROOT)),
        "source_notebook_sha256": sha256(SOURCE_NOTEBOOK),
        "source_cell_index": source_cell_index,
        "source_pf_prefix_sha256": hashlib.sha256(
            source_prefix.encode()
        ).hexdigest(),
        "development_manifest": str(DEV_MANIFEST.relative_to(ROOT)),
        "development_well_ids_sha256": dev_manifest["well_ids_sha256"],
        "output": str(args.output.relative_to(ROOT)),
        "output_sha256": sha256(args.output),
        "c_lockbox_access": "none",
        "competition_submit_authorized": False,
        "interpretation_limit": (
            "PF-component proxy: the NumPy reference core clips at the public "
            "reference boundary and does not reproduce every notebook detail "
            "or every A1-noGold branch; it is not a hidden-LB submission"
        ),
    }
    args.report.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
