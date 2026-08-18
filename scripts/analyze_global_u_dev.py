"""Build the Track-B nine-item report on the 593-well development set.

The arnav ``base + d`` OOF requested by the control-audit protocol is included
as an error-correlation diagnostic.  It is explicitly not represented as OOF
for the notebook's final 6.504 public-score stack.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from candidate_report import report_candidate  # noqa: E402


DEFAULT_GLOBAL = ROOT / "data" / "processed" / "global_u_align_dev593_rows.parquet"
DEFAULT_RUN = ROOT / "data" / "processed" / "global_u_align_dev593_summary.json"
DEFAULT_CONTROL = (
    ROOT
    / "docs"
    / "control_audit"
    / "2026-07-25"
    / "control_oof_arnav_dev593.parquet"
)
DEFAULT_PROXY = (
    ROOT
    / "docs"
    / "control_audit"
    / "2026-07-25"
    / "proxy_control_thbdh"
    / "proxy_control_thbdh_dev593.parquet"
)
DEFAULT_OUTPUT = (
    ROOT / "data" / "processed" / "global_u_align_dev593_candidate_report.json"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--global-rows", type=Path, default=DEFAULT_GLOBAL)
    parser.add_argument("--run-summary", type=Path, default=DEFAULT_RUN)
    parser.add_argument("--control", type=Path, default=DEFAULT_CONTROL)
    parser.add_argument("--proxy", type=Path, default=DEFAULT_PROXY)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def error_correlation(
    truth: np.ndarray, left: np.ndarray, right: np.ndarray
) -> float:
    left_error = np.asarray(truth, dtype=float) - np.asarray(left, dtype=float)
    right_error = np.asarray(truth, dtype=float) - np.asarray(right, dtype=float)
    return float(np.corrcoef(left_error, right_error)[0, 1])


def main() -> None:
    args = parse_args()
    if args.output.exists():
        raise FileExistsError("refusing to overwrite the existing Track-B report")

    global_rows = pd.read_parquet(args.global_rows)
    control = pd.read_parquet(args.control).rename(
        columns={"ytrue": "control_truth", "control_tvt": "arnav_base_d"}
    )
    merged = global_rows.merge(
        control,
        on=["well", "row_id"],
        how="inner",
        validate="one_to_one",
    )
    if len(merged) != len(global_rows) or len(merged) != len(control):
        raise RuntimeError(
            f"row-key mismatch: global={len(global_rows)}, "
            f"control={len(control)}, merged={len(merged)}"
        )
    target_delta = np.abs(
        merged["truth"].to_numpy(dtype=float)
        - merged["control_truth"].to_numpy(dtype=float)
    )
    if float(target_delta.max(initial=0.0)) > 1e-5:
        raise RuntimeError(f"target mismatch; max_abs_delta={target_delta.max()}")
    if merged[["truth", "carry", "global_u", "arnav_base_d"]].isna().any().any():
        raise RuntimeError("non-finite values found in aligned development frame")

    run = json.loads(args.run_summary.read_text())
    runtime = {
        "runtime_seconds": run["elapsed_seconds"],
        "peak_memory_mb": run["peak_memory_mb"],
        "failed_wells": run["failed_wells"],
        "fallback_count": run["fallback_count"],
        "within_kaggle_9h": run["within_kaggle_9h_projected_from_local_run"],
    }
    report = report_candidate(
        merged,
        candidate_name="Track B bounded noncausal global U aligner",
        candidate_col="global_u",
        baseline_col="carry",
        truth_col="truth",
        control_col="arnav_base_d",
        bootstrap_iterations=2_000,
        seed=20260725,
        runtime=runtime,
        hyperparameter_sources={
            "point_beta=0.10": "selected on fixed 8-well development tune sample, seed 20260725",
            "acceleration_sigma=0.010": "selected on fixed 8-well development tune sample, seed 20260725",
            "posterior_temperature=0.20": "selected on fixed 8-well development tune sample, seed 20260725",
            "half_span=60/grid_res=0.5/knot_spacing=20": (
                "preregistered structural constraints/default discretization; "
                "not retuned on the 593-well run"
            ),
        },
    )
    report["control_validity"] = {
        "requested_dump": "arnavsalkade base+d immediately after apply_pp",
        "public_page_score": 6.504,
        "full_773_base_d_oof_rmse": 10.372239566515947,
        "status": (
            "DIAGNOSTIC PROXY ONLY: base+d is an early Ridge/PF branch and is "
            "not OOF for the notebook's final 6.504 submission stack"
        ),
        "formal_final_control_rho_available": False,
    }
    report["6_control_error_correlation"]["status"] = (
        "diagnostic only; not the final-stack control rho"
    )
    report["retention_gates"]["control_correlation_pass"] = None
    report["retention_gates"]["ready_for_one_time_lockbox"] = False
    report["retention_gates"]["blocking_reason"] = (
        "final 6.504-stack OOF is unavailable; requested base+d dump is only "
        "an early Ridge/PF branch"
    )
    report["3_c_lockbox"]["ready_to_open"] = False
    report["row_alignment"] = {
        "rows": int(len(merged)),
        "wells": int(merged["well"].nunique()),
        "max_abs_target_delta": float(target_delta.max(initial=0.0)),
        "duplicate_keys": int(merged.duplicated(["well", "row_id"]).sum()),
        "nan_counts": {
            column: int(merged[column].isna().sum())
            for column in ["truth", "carry", "global_u", "arnav_base_d"]
        },
    }

    if args.proxy.exists():
        proxy = pd.read_parquet(
            args.proxy,
            columns=["well", "id", "target", "proxy_prediction_mean"],
        )
        proxy["row_id"] = (
            proxy["id"].astype(str).str.rsplit("_", n=1).str[-1].astype(np.int32)
        )
        proxy = proxy.drop(columns=["id"])
        proxy_aligned = global_rows.merge(
            proxy,
            on=["well", "row_id"],
            how="inner",
            validate="one_to_one",
        )
        if len(proxy_aligned) != len(global_rows) or len(proxy_aligned) != len(proxy):
            raise RuntimeError("proxy row-key mismatch")
        # The proxy artifact stores target and predictions as deltas from the
        # final visible TVT, while the Track-B frame stores absolute TVT.
        proxy_truth = (
            proxy_aligned["carry"].to_numpy(dtype=float)
            + proxy_aligned["target"].to_numpy(dtype=float)
        )
        proxy_prediction = (
            proxy_aligned["carry"].to_numpy(dtype=float)
            + proxy_aligned["proxy_prediction_mean"].to_numpy(dtype=float)
        )
        proxy_target_delta = np.abs(
            proxy_aligned["truth"].to_numpy(dtype=float) - proxy_truth
        )
        report["proxy_control_2026_05_11"] = {
            "source_label": "[公开][代理]",
            "definition": "mechanical mean of 8 unidentified OOF prediction columns",
            "rows": int(len(proxy_aligned)),
            "wells": int(proxy_aligned["well"].nunique()),
            "max_abs_target_delta": float(proxy_target_delta.max(initial=0.0)),
            "global_u_error_correlation": error_correlation(
                proxy_aligned["truth"].to_numpy(dtype=float),
                proxy_aligned["global_u"].to_numpy(dtype=float),
                proxy_prediction,
            ),
            "not_formal_control": True,
        }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(report, indent=2, sort_keys=True)
    args.output.write_text(rendered + "\n")
    print(rendered)
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
