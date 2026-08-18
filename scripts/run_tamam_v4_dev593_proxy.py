#!/usr/bin/env python3
"""Strict well-level 5-fold Tamam V4 proxy on the explicit arnav dev593 rows."""

from __future__ import annotations

import json
import math
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold


ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "docs/control_runs/2026-07-27/tamam_v4_runtime_probe/kernel_upload_v1/rogii-tamam-v4-runtime-model-route.ipynb"
ARNAV = ROOT / "docs/control_audit/2026-07-25/control_oof_arnav_dev593.parquet"
OUT_DIR = ROOT / "docs/control_runs/2026-07-27/tamam_v4_dev593_proxy"
OUT_PARQUET = OUT_DIR / "tamam_v4_vs_arnav_base_d_dev593.parquet"
OUT_REPORT = OUT_DIR / "tamam_v4_vs_arnav_base_d_dev593_report.json"


def rmse(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(p - y))))


def blend_closed_form(s1: float, s2: float, rho: float) -> dict[str, float]:
    denom = s1 * s1 + s2 * s2 - 2.0 * rho * s1 * s2
    raw_w = (s1 * s1 - rho * s1 * s2) / denom if denom > 0 else 0.0
    w = float(np.clip(raw_w, 0.0, 1.0))
    score = math.sqrt(
        (1.0 - w) ** 2 * s1 * s1
        + w * w * s2 * s2
        + 2.0 * w * (1.0 - w) * rho * s1 * s2
    )
    return {"tamam_weight": w, "blended_rmse": score, "improvement_vs_base": s1 - score}


def load_upstream_namespace() -> dict:
    nb = json.loads(UPSTREAM.read_text())
    code = max(
        (c for c in nb["cells"] if c.get("cell_type") == "code"),
        key=lambda c: len(c.get("source", "")),
    )["source"]
    if isinstance(code, list):
        code = "".join(code)
    code = code.split("# ---- write submission.csv ----", 1)[0]
    ns: dict = {"__name__": "tamam_v4_proxy"}
    exec(compile(code, str(UPSTREAM), "exec"), ns)
    return ns


def main() -> None:
    warnings.filterwarnings("ignore", message="X does not have valid feature names")
    started = time.perf_counter()
    base = pd.read_parquet(ARNAV).copy()
    required = {"well", "row_id", "ytrue", "control_tvt"}
    if set(base.columns) != required:
        raise RuntimeError(f"unexpected proxy columns: {base.columns.tolist()}")
    wells = np.array(sorted(base["well"].astype(str).unique()))
    if len(wells) != 593:
        raise RuntimeError(f"expected exactly 593 explicit development wells, got {len(wells)}")
    if base.duplicated(["well", "row_id"]).any():
        raise RuntimeError("duplicate proxy keys")

    ns = load_upstream_namespace()
    build_assets = ns["build_assets"]
    train_discriminator = ns["train_discriminator"]
    predict_well = ns["predict_well"]
    load_h = ns["load_h"]
    load_t = ns["load_t"]
    data_dir = str(ROOT / "data/raw")

    predictions: list[pd.DataFrame] = []
    fold_reports: list[dict] = []
    splitter = KFold(n_splits=5, shuffle=True, random_state=20260727)
    for fold, (fit_idx, val_idx) in enumerate(splitter.split(wells)):
        fold_start = time.perf_counter()
        fit_wells = wells[fit_idx].tolist()
        val_wells = wells[val_idx].tolist()
        assets_start = time.perf_counter()
        udb, mdb, _fp2wid, gmods = build_assets(data_dir, fit_wells)
        assets_seconds = time.perf_counter() - assets_start
        disc_start = time.perf_counter()
        disc = train_discriminator(data_dir, fit_wells, exclude=(), verbose=True)
        disc_seconds = time.perf_counter() - disc_start
        pred_start = time.perf_counter()
        fold_frames: list[pd.DataFrame] = []
        for n_done, wid in enumerate(val_wells, 1):
            h = load_h(data_dir, "train", wid)
            tw = load_t(data_dir, "train", wid)
            full = predict_well(h, tw, udb, mdb, gmods, disc, exwi=-1)
            wanted = base.loc[base["well"] == wid, ["well", "row_id", "ytrue", "control_tvt"]].copy()
            rows = wanted["row_id"].to_numpy(dtype=int)
            if len(rows) == 0 or rows.min() < 0 or rows.max() >= len(full):
                raise RuntimeError(f"invalid evaluation rows for {wid}")
            truth_from_file = h["TVT"].to_numpy(dtype=float)[rows]
            if not np.allclose(truth_from_file, wanted["ytrue"].to_numpy(dtype=float), atol=2e-3):
                raise RuntimeError(f"proxy truth mismatch for {wid}")
            wanted["tamam_tvt"] = np.asarray(full, dtype=float)[rows]
            wanted["fold"] = fold
            fold_frames.append(wanted)
            if n_done % 25 == 0 or n_done == len(val_wells):
                print(f"FOLD_PROGRESS fold={fold} wells={n_done}/{len(val_wells)}", flush=True)
        pred_seconds = time.perf_counter() - pred_start
        fold_df = pd.concat(fold_frames, ignore_index=True)
        predictions.append(fold_df)
        fold_report = {
            "fold": fold,
            "fit_wells": len(fit_wells),
            "validation_wells": len(val_wells),
            "rows": len(fold_df),
            "build_assets_seconds": assets_seconds,
            "train_discriminator_seconds": disc_seconds,
            "predict_seconds": pred_seconds,
            "total_seconds": time.perf_counter() - fold_start,
            "tamam_rmse": rmse(fold_df["ytrue"].to_numpy(), fold_df["tamam_tvt"].to_numpy()),
        }
        fold_reports.append(fold_report)
        print("FOLD_COMPLETE", json.dumps(fold_report, sort_keys=True), flush=True)

    out = pd.concat(predictions, ignore_index=True).sort_values(["well", "row_id"]).reset_index(drop=True)
    if len(out) != len(base) or out.duplicated(["well", "row_id"]).any():
        raise RuntimeError("OOF coverage mismatch")
    if not np.isfinite(out[["ytrue", "control_tvt", "tamam_tvt"]].to_numpy()).all():
        raise RuntimeError("non-finite OOF values")

    y = out["ytrue"].to_numpy(dtype=float)
    e1 = out["control_tvt"].to_numpy(dtype=float) - y
    e2 = out["tamam_tvt"].to_numpy(dtype=float) - y
    sigma1 = rmse(y, out["control_tvt"].to_numpy(dtype=float))
    sigma2 = rmse(y, out["tamam_tvt"].to_numpy(dtype=float))
    rho = float(np.corrcoef(e1, e2)[0, 1])
    proxy_sensitivity = {}
    deployment_public_sensitivity = {}
    for label, delta in (("measured", 0.0), ("rho_plus_0_10", 0.10), ("rho_plus_0_15", 0.15)):
        rr = min(1.0, rho + delta)
        proxy_sensitivity[label] = {"rho": rr, **blend_closed_form(sigma1, sigma2, rr)}
        deployment_public_sensitivity[label] = {
            "rho": rr,
            **blend_closed_form(6.439, 13.190, rr),
        }

    report = {
        "scope": "strict 5-fold well-level OOF on explicit arnav dev593 wells only",
        "c_lockbox_access": "none; well universe came only from control_oof_arnav_dev593.parquet",
        "rows": len(out),
        "wells": int(out["well"].nunique()),
        "folds": fold_reports,
        "arnav_base_d_proxy_sigma1": sigma1,
        "tamam_v4_proxy_sigma2": sigma2,
        "error_correlation_rho": rho,
        "rho_warning": (
            "This rho is measured against the known-optimistic arnav base+d proxy, not the final 6.439 stack. "
            "Track B measured about 0.385 on this proxy but inferred about 0.48 on LB."
        ),
        "proxy_scale_sensitivity": proxy_sensitivity,
        "deployment_scale_using_public_scores_6_439_and_13_190": deployment_public_sensitivity,
        "elapsed_seconds": time.perf_counter() - started,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out.to_parquet(OUT_PARQUET, index=False)
    OUT_REPORT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print("DEV593_COMPLETE", json.dumps(report, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
