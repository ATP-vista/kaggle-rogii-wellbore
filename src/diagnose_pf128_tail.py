#!/usr/bin/env python3
"""Strict OOF tail-well detector from public-engine PF seed disagreement.

Only the authoritative 593-well development set is processed.  Feature
extraction consumes inference-time columns only; hidden TVT is loaded later,
with a parquet row filter, solely to create the OOF disaster label.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

from particle_filter import predict_well_pf
from residual_gbm import HW_INFERENCE_COLUMNS, TW_INFERENCE_COLUMNS


ROOT = Path(__file__).resolve().parents[1]
TRAIN_DIR = ROOT / "data/raw/train"
DEV_PATH = ROOT / "data/processed/C_DEVELOPMENT_WELLS_593.json"
CONTROL_PATH = ROOT / "docs/control_audit/2026-07-25/control_oof_arnav.parquet"
DEFAULT_FEATURES = ROOT / "data/processed/pf128_tail_dev593_features.csv"
DEFAULT_REPORT_DIR = ROOT / "docs/control_audit/2026-07-26/pf128_tail_dev593"
SCALES = (3.0, 5.0, 8.0, 12.0)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def summarize(values: np.ndarray, prefix: str) -> dict[str, float]:
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if len(values) == 0:
        return {f"{prefix}_{key}": np.nan for key in ("mean", "std", "p50", "p75", "p90", "p95", "max")}
    return {
        f"{prefix}_mean": float(np.mean(values)),
        f"{prefix}_std": float(np.std(values)),
        f"{prefix}_p50": float(np.quantile(values, 0.50)),
        f"{prefix}_p75": float(np.quantile(values, 0.75)),
        f"{prefix}_p90": float(np.quantile(values, 0.90)),
        f"{prefix}_p95": float(np.quantile(values, 0.95)),
        f"{prefix}_max": float(np.max(values)),
    }


def weights_from_logs(logs: np.ndarray, scale: float) -> np.ndarray:
    finite = np.where(np.isfinite(logs), logs, -1e300)
    scaled = (finite - np.max(finite)) / float(scale)
    weights = np.exp(np.clip(scaled, -700.0, 0.0))
    if not np.isfinite(weights).all() or weights.sum() <= 0:
        weights = np.ones(len(logs), dtype=float)
    return weights / weights.sum()


def branch_split(levels: np.ndarray, weights: np.ndarray) -> dict[str, float]:
    order = np.argsort(levels)
    x = np.asarray(levels, dtype=float)[order]
    w = np.asarray(weights, dtype=float)[order]
    w = w / max(float(w.sum()), 1e-12)
    cw = np.cumsum(w)
    cx = np.cumsum(w * x)
    cx2 = np.cumsum(w * x * x)
    total_w, total_x, total_x2 = float(cw[-1]), float(cx[-1]), float(cx2[-1])
    total_sse = max(total_x2 - total_x * total_x / total_w, 0.0)
    best: tuple[float, float, float, float, float] | None = None
    for cut in range(1, len(x)):
        wl = float(cw[cut - 1])
        wr = total_w - wl
        if wl < 0.05 or wr < 0.05:
            continue
        xl = float(cx[cut - 1])
        xr = total_x - xl
        ssel = max(float(cx2[cut - 1] - xl * xl / wl), 0.0)
        sser = max(float(total_x2 - cx2[cut - 1] - xr * xr / wr), 0.0)
        score = ssel + sser
        if best is None or score < best[0]:
            best = (score, wl, wr, xl / wl, xr / wr)
    if best is None:
        return {
            "branch_separation": 0.0,
            "branch_min_mass": 0.0,
            "branch_balance": 0.0,
            "branch_within_ratio": 1.0,
        }
    score, wl, wr, cl, cr = best
    return {
        "branch_separation": float(abs(cr - cl)),
        "branch_min_mass": float(min(wl, wr)),
        "branch_balance": float(1.0 - abs(wl - wr)),
        "branch_within_ratio": float(score / max(total_sse, 1e-12)),
    }


def prefix_features(paths: np.ndarray, logs: np.ndarray, count: int) -> dict[str, float]:
    paths = np.asarray(paths[:count], dtype=float)
    logs = np.asarray(logs[:count], dtype=float)
    prefix = f"s{count}"
    result: dict[str, float] = {}
    raw_point_std = np.std(paths, axis=0)
    result.update(summarize(raw_point_std, f"{prefix}_point_std"))
    levels = np.median(paths, axis=1)
    endpoints = paths[:, -1]
    drifts = paths[:, -1] - paths[:, 0]
    centered = paths - levels[:, None]
    shape_point_std = np.std(centered, axis=0)
    result.update(summarize(levels, f"{prefix}_seed_level"))
    result.update(summarize(endpoints, f"{prefix}_seed_endpoint"))
    result.update(summarize(drifts, f"{prefix}_seed_drift"))
    result.update(summarize(shape_point_std, f"{prefix}_shape_point_std"))
    result[f"{prefix}_pairwise_rmse"] = float(np.sqrt(2.0 * np.mean(raw_point_std**2)))

    eval_steps = max(paths.shape[1], 1)
    finite_logs = np.where(np.isfinite(logs), logs, -1e300)
    result[f"{prefix}_best_loglik_step"] = float(np.max(finite_logs) / eval_steps)
    result[f"{prefix}_mean_loglik_step"] = float(np.mean(finite_logs) / eval_steps)
    result[f"{prefix}_spread_loglik_step"] = float(np.std(finite_logs) / eval_steps)
    for scale in SCALES:
        weights = weights_from_logs(logs, scale)
        ensemble = np.average(paths, axis=0, weights=weights)
        weighted_std = np.sqrt(np.average((paths - ensemble[None, :]) ** 2, axis=0, weights=weights))
        label = f"{prefix}_wstd_sc{scale:g}"
        result.update(summarize(weighted_std, label))
        entropy = -float(np.sum(weights * np.log(np.maximum(weights, 1e-300))))
        result[f"{prefix}_weighted_loglik_step_sc{scale:g}"] = float(
            np.sum(weights * finite_logs) / eval_steps
        )
        result[f"{prefix}_entropy_sc{scale:g}"] = float(entropy / np.log(count)) if count > 1 else 1.0
        result[f"{prefix}_effective_sc{scale:g}"] = float(1.0 / np.sum(weights**2))
        result[f"{prefix}_top_weight_sc{scale:g}"] = float(np.max(weights))
        result[f"{prefix}_top4_mass_sc{scale:g}"] = float(np.sort(weights)[-min(4, count) :].sum())
        weighted_level_mean = float(np.sum(weights * levels))
        result[f"{prefix}_level_wstd_sc{scale:g}"] = float(
            np.sqrt(np.sum(weights * (levels - weighted_level_mean) ** 2))
        )
        if scale == 5.0:
            result.update({f"{prefix}_{key}": value for key, value in branch_split(levels, weights).items()})
    return result


def extract_one(well: str, particles: int, seeds: int) -> dict[str, Any]:
    hw = pd.read_csv(TRAIN_DIR / f"{well}__horizontal_well.csv")
    tw = pd.read_csv(TRAIN_DIR / f"{well}__typewell.csv")
    model_input = hw.loc[:, HW_INFERENCE_COLUMNS].copy()
    typewell_input = tw.loc[:, TW_INFERENCE_COLUMNS].copy()
    hidden = ~np.isfinite(model_input["TVT_input"].to_numpy(dtype=float))
    if int(hidden.sum()) < 1:
        raise RuntimeError(f"{well}: no hidden rows")
    paths: list[np.ndarray] = []
    logs: list[float] = []
    for seed in range(seeds):
        prediction, log_likelihood = predict_well_pf(
            model_input,
            typewell_input,
            seed=seed,
            n_particles=particles,
            reference_core=True,
            _return_log_likelihood=True,
        )
        paths.append(np.asarray(prediction, dtype=float)[hidden])
        logs.append(float(log_likelihood))
    stack = np.stack(paths)
    log_array = np.asarray(logs, dtype=float)
    result: dict[str, Any] = {"well": well, "eval_rows": int(hidden.sum())}
    result.update(prefix_features(stack, log_array, 8))
    result.update(prefix_features(stack, log_array, seeds))
    if not all(np.isfinite(v) for k, v in result.items() if k != "well"):
        raise RuntimeError(f"{well}: non-finite feature")
    return result


def make_classifier(name: str, seed: int):
    if name == "logistic":
        return make_pipeline(
            SimpleImputer(strategy="median"),
            RobustScaler(),
            LogisticRegression(C=0.1, class_weight="balanced", max_iter=5000, random_state=seed),
        )
    if name == "hgb":
        return make_pipeline(
            SimpleImputer(strategy="median"),
            HistGradientBoostingClassifier(
                learning_rate=0.04,
                max_iter=140,
                max_leaf_nodes=7,
                min_samples_leaf=20,
                l2_regularization=2.0,
                random_state=seed,
            ),
        )
    if name == "extra_trees":
        return make_pipeline(
            SimpleImputer(strategy="median"),
            ExtraTreesClassifier(
                n_estimators=400,
                max_features="sqrt",
                min_samples_leaf=10,
                class_weight="balanced",
                random_state=seed,
                n_jobs=1,
            ),
        )
    raise KeyError(name)


def detector_oof(x: np.ndarray, y: np.ndarray, k: int) -> dict[str, Any]:
    model_names = ("logistic", "hgb", "extra_trees")
    repeat_seeds = tuple(2026072600 + i for i in range(10))
    score_runs: dict[str, list[np.ndarray]] = {name: [] for name in (*model_names, "rank_ensemble")}
    for seed in repeat_seeds:
        splitter = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
        per_model: dict[str, np.ndarray] = {}
        for name in model_names:
            scores = np.full(len(y), np.nan, dtype=float)
            for train_idx, valid_idx in splitter.split(x, y):
                model = make_classifier(name, seed)
                if name == "hgb":
                    train_y = y[train_idx]
                    pos_w = len(train_y) / (2.0 * max(int(train_y.sum()), 1))
                    neg_w = len(train_y) / (2.0 * max(int((1 - train_y).sum()), 1))
                    sample_weight = np.where(train_y == 1, pos_w, neg_w)
                    model.fit(x[train_idx], train_y, histgradientboostingclassifier__sample_weight=sample_weight)
                else:
                    model.fit(x[train_idx], y[train_idx])
                scores[valid_idx] = model.predict_proba(x[valid_idx])[:, 1]
            if not np.isfinite(scores).all():
                raise RuntimeError(f"non-finite OOF scores: {name}, repeat={seed}")
            per_model[name] = scores
            score_runs[name].append(scores)
        ranks = [pd.Series(per_model[name]).rank(method="average", pct=True).to_numpy() for name in model_names]
        score_runs["rank_ensemble"].append(np.mean(ranks, axis=0))

    result: dict[str, Any] = {}
    for name, runs in score_runs.items():
        mean_score = np.mean(np.stack(runs), axis=0)
        order = np.lexsort((np.arange(len(mean_score)), -mean_score))
        selected = order[:k]
        tp = int(y[selected].sum())
        repeated_pr = np.asarray([average_precision_score(y, score) for score in runs])
        repeated_precision = np.asarray([float(y[np.lexsort((np.arange(len(score)), -score))[:k]].mean()) for score in runs])
        result[name] = {
            "pr_auc_repeated_oof_ensemble": float(average_precision_score(y, mean_score)),
            "roc_auc_repeated_oof_ensemble": float(roc_auc_score(y, mean_score)),
            "precision_at_k": float(tp / k),
            "recall_at_k": float(tp / max(int(y.sum()), 1)),
            "true_positives_at_k": tp,
            "pr_auc_repeat_mean": float(repeated_pr.mean()),
            "pr_auc_repeat_p10": float(np.quantile(repeated_pr, 0.10)),
            "precision_at_k_repeat_mean": float(repeated_precision.mean()),
            "precision_at_k_repeat_p10": float(np.quantile(repeated_precision, 0.10)),
        }
    return result


def is_disagreement_feature(column: str, prefix: str) -> bool:
    """Exclude absolute PF path level; retain uncertainty/quality only."""
    if not column.startswith(prefix):
        return False
    suffix = column[len(prefix) :]
    return (
        suffix.startswith((
            "point_std_",
            "shape_point_std_",
            "wstd_sc",
            "best_loglik_step",
            "mean_loglik_step",
            "spread_loglik_step",
            "weighted_loglik_step_",
            "entropy_",
            "effective_",
            "top_weight_",
            "top4_mass_",
            "level_wstd_",
            "branch_",
        ))
        or suffix in {
            "pairwise_rmse",
            "seed_level_std",
            "seed_endpoint_std",
            "seed_drift_std",
        }
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--particles", type=int, default=500)
    parser.add_argument("--seeds", type=int, default=128)
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--batch-size", type=int, default=24)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--features-path", type=Path, default=DEFAULT_FEATURES)
    parser.add_argument("--report-dir", type=Path, default=DEFAULT_REPORT_DIR)
    parser.add_argument("--extract-only", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.seeds < 128:
        raise ValueError("strict diagnostic requires at least 128 seeds")
    dev_manifest = json.loads(DEV_PATH.read_text(encoding="utf-8"))
    wells = [str(well) for well in dev_manifest["well_ids"]]
    if len(wells) != 593 or len(set(wells)) != 593:
        raise RuntimeError("development manifest must contain 593 unique wells")
    if args.limit:
        wells = wells[: args.limit]
    args.features_path.parent.mkdir(parents=True, exist_ok=True)
    existing = pd.read_csv(args.features_path) if args.features_path.exists() else pd.DataFrame()
    completed = set(existing["well"].astype(str)) if not existing.empty else set()
    remaining = [well for well in wells if well not in completed]
    print(json.dumps({
        "scope_wells": len(wells),
        "already_complete": len(completed & set(wells)),
        "remaining": len(remaining),
        "particles": args.particles,
        "seeds": args.seeds,
        "jobs": args.jobs,
        "features_path": str(args.features_path),
        "lockbox_file_read": False,
    }, sort_keys=True), flush=True)

    started = time.time()
    for offset in range(0, len(remaining), args.batch_size):
        batch = remaining[offset : offset + args.batch_size]
        rows = Parallel(n_jobs=args.jobs, prefer="threads", verbose=5)(
            delayed(extract_one)(well, args.particles, args.seeds) for well in batch
        )
        existing = pd.concat([existing, pd.DataFrame(rows)], ignore_index=True)
        existing = existing.drop_duplicates("well", keep="last").sort_values("well")
        existing.to_csv(args.features_path, index=False)
        elapsed = time.time() - started
        done_now = min(offset + len(batch), len(remaining))
        print(json.dumps({
            "batch_complete": done_now,
            "remaining_at_start": len(remaining),
            "elapsed_seconds": elapsed,
            "rate_wells_per_second": done_now / max(elapsed, 1e-9),
        }, sort_keys=True), flush=True)

    features = pd.read_csv(args.features_path)
    features = features[features["well"].astype(str).isin(wells)].copy()
    if len(features) != len(wells) or features["well"].nunique() != len(wells):
        raise RuntimeError(f"feature coverage incomplete: {len(features)}/{len(wells)}")
    if args.extract_only:
        print(json.dumps({"feature_rows": len(features), "elapsed_seconds": time.time() - started}, sort_keys=True))
        return

    # Parquet predicate pushdown prevents loading truth/predictions for sealed wells.
    control = pd.read_parquet(CONTROL_PATH, filters=[("well", "in", wells)])
    if set(control["well"].astype(str).unique()) != set(wells):
        raise RuntimeError("filtered control OOF does not cover the 593-well development set")
    control["se"] = (control["ytrue"] - control["control_tvt"]) ** 2
    labels = control.groupby("well", observed=True).agg(rows=("se", "size"), sse=("se", "sum")).reset_index()
    labels["rmse"] = np.sqrt(labels["sse"] / labels["rows"])
    joined = features.merge(labels, on="well", validate="one_to_one")
    y = (joined["rmse"].to_numpy(dtype=float) > 20.0).astype(int)
    k = int(round(0.04 * len(joined)))
    feature_sets = {
        "8_seed_only": [column for column in joined if is_disagreement_feature(column, "s8_")],
        "128_seed_only": [column for column in joined if is_disagreement_feature(column, "s128_")],
        "8_plus_128_seed": [
            column
            for column in joined
            if is_disagreement_feature(column, "s8_") or is_disagreement_feature(column, "s128_")
        ],
    }
    detector_results = {
        name: detector_oof(joined[columns].to_numpy(dtype=float), y, k)
        for name, columns in feature_sets.items()
    }
    gates = {"pr_auc": 0.15, "precision_at_k": 0.30, "recall_at_k": 0.30}
    gate_rows = []
    for feature_set, models in detector_results.items():
        for model, metrics in models.items():
            passed = (
                metrics["pr_auc_repeated_oof_ensemble"] >= gates["pr_auc"]
                and metrics["precision_at_k"] >= gates["precision_at_k"]
                and metrics["recall_at_k"] >= gates["recall_at_k"]
            )
            gate_rows.append({"feature_set": feature_set, "model": model, "passed": bool(passed), **metrics})
    gate_passed = any(row["passed"] for row in gate_rows if row["feature_set"] in {"128_seed_only", "8_plus_128_seed"})
    result = {
        "scope": "strict repeated well-level OOF on authoritative 593-well development set; inference-time PF disagreement only",
        "c_lockbox": "SEALED / not read / not scored",
        "checks": {
            "development_wells": len(joined),
            "rmse_gt_20_wells": int(y.sum()),
            "prevalence": float(y.mean()),
            "top_k": k,
            "top_k_fraction": float(k / len(joined)),
            "base_proxy_rmse": float(np.sqrt(control["se"].sum() / len(control))),
        },
        "gates": gates,
        "gate_passed": gate_passed,
        "decision": "CONTINUE" if gate_passed else "KILL_THIS_SEASON",
        "feature_counts": {name: len(columns) for name, columns in feature_sets.items()},
        "detector_results": detector_results,
        "gate_rows": gate_rows,
        "inputs": {
            str(DEV_PATH.relative_to(ROOT)): sha256(DEV_PATH),
            str(CONTROL_PATH.relative_to(ROOT)): sha256(CONTROL_PATH),
            str(args.features_path.relative_to(ROOT)) if args.features_path.is_relative_to(ROOT) else str(args.features_path): sha256(args.features_path),
        },
        "parameters": {
            "particles": args.particles,
            "seeds": args.seeds,
            "seed_indices": [0, args.seeds - 1],
            "repeat_cv_seeds": [2026072600, 2026072609],
            "folds": 5,
        },
        "interpretation_guard": "All gains and labels belong to the arnav base+d development proxy, not the true 6.439/6.44 engine.",
    }
    args.report_dir.mkdir(parents=True, exist_ok=True)
    (args.report_dir / "diagnostic.json").write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
    pd.DataFrame(gate_rows).to_csv(args.report_dir / "gate_metrics.csv", index=False)
    joined[["well", "rows", "sse", "rmse"]].to_csv(args.report_dir / "well_labels.csv", index=False)
    print(json.dumps(result, indent=2, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
