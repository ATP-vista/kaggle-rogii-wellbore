#!/usr/bin/env python3
"""Read-only diagnostic for inference-time uncertainty vs arnav base+d tail wells.

This script does not build a submission model.  It evaluates whether existing
inference-time uncertainty signals identify high-RMSE wells in the already
materialized 773-well arnav base+d OOF proxy.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold, KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler, StandardScaler


ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = Path(__file__).resolve().parent / "long_tail_uncertainty"
CONTROL_PATH = ROOT / "docs/control_audit/2026-07-25/control_oof_arnav.parquet"
FEATURES_FULL_PATH = ROOT / "data/processed/gate2_features_w773_sample2026_p500_s8.pkl"
FEATURES_REQUESTED_PATH = (
    ROOT / "data/processed/gate2_features_w773_sample2026_p500_s8_benchmark_oof.pkl"
)
BIMODAL_PATH = (
    ROOT
    / "docs/control_runs/2026-07-25/jinzhouli__rogii-public-6-451-control-20260725"
    / "output_notebook_v1/bimodal_selector_report.csv"
)
BIMODAL_ACTIVE_PATH = BIMODAL_PATH.with_name("bimodal_active_wells.csv")
BRANCH_128_PATH = BIMODAL_PATH.with_name("pf_seed_branch_hedge_report.csv")

UNCERTAINTY_COLUMNS = [
    "pf_seed_std",
    "pf_best_loglik_step",
    "pf_mean_loglik_step",
    "pf_spread_loglik_step",
    "pf_seed_entropy",
    "pf_effective_seeds",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def quantile(series: pd.Series, q: float) -> float:
    return float(series.quantile(q))


def precision_at(y: np.ndarray, score: np.ndarray, k: int) -> float:
    order = np.lexsort((np.arange(len(score)), -score))
    return float(y[order[: min(k, len(order))]].mean())


def make_classifier(name: str, seed: int):
    if name == "logistic":
        return make_pipeline(
            SimpleImputer(strategy="median"),
            RobustScaler(),
            LogisticRegression(
                C=0.1,
                class_weight="balanced",
                max_iter=5000,
                random_state=seed,
            ),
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
                n_estimators=300,
                max_features="sqrt",
                min_samples_leaf=10,
                class_weight="balanced",
                random_state=seed,
                n_jobs=1,
            ),
        )
    raise KeyError(name)


def repeated_oof_scores(
    x: np.ndarray,
    y: np.ndarray,
    model_names: list[str],
    seeds: list[int],
) -> dict[str, list[np.ndarray]]:
    outputs = {name: [] for name in model_names}
    outputs["rank_ensemble"] = []
    for seed in seeds:
        splitter = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
        seed_scores: dict[str, np.ndarray] = {}
        for name in model_names:
            score = np.full(len(y), np.nan, dtype=float)
            for train_idx, valid_idx in splitter.split(x, y):
                model = make_classifier(name, seed)
                if name == "hgb":
                    train_y = y[train_idx]
                    pos_weight = len(train_y) / (2.0 * max(int(train_y.sum()), 1))
                    neg_weight = len(train_y) / (2.0 * max(int((1 - train_y).sum()), 1))
                    weights = np.where(train_y == 1, pos_weight, neg_weight)
                    model.fit(x[train_idx], train_y, histgradientboostingclassifier__sample_weight=weights)
                else:
                    model.fit(x[train_idx], y[train_idx])
                score[valid_idx] = model.predict_proba(x[valid_idx])[:, 1]
            if not np.isfinite(score).all():
                raise RuntimeError(f"non-finite OOF detector score for {name}, seed={seed}")
            seed_scores[name] = score
            outputs[name].append(score)
        ranks = []
        for name in model_names:
            order = pd.Series(seed_scores[name]).rank(method="average", pct=True).to_numpy()
            ranks.append(order)
        outputs["rank_ensemble"].append(np.mean(ranks, axis=0))
    return outputs


def summarize_metric(values: list[float]) -> dict[str, float]:
    arr = np.asarray(values, dtype=float)
    return {
        "mean": float(arr.mean()),
        "p10": float(np.quantile(arr, 0.10)),
        "p50": float(np.quantile(arr, 0.50)),
        "p90": float(np.quantile(arr, 0.90)),
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    control = pd.read_parquet(CONTROL_PATH)
    features = pd.read_pickle(FEATURES_FULL_PATH)
    requested = pd.read_pickle(FEATURES_REQUESTED_PATH)

    required_control = {"well", "row_id", "ytrue", "control_tvt"}
    if set(control.columns) != required_control:
        raise RuntimeError(f"unexpected control columns: {list(control.columns)}")
    needed = {"well", "row_index", "truth", "baseline", *UNCERTAINTY_COLUMNS}
    missing = sorted(needed - set(features.columns))
    if missing:
        raise RuntimeError(f"full feature cache missing columns: {missing}")
    if control["well"].nunique() != 773 or features["well"].nunique() != 773:
        raise RuntimeError("expected exactly 773 wells in control and full feature cache")

    joined = control.merge(
        features[["well", "row_index", "truth", "baseline", *UNCERTAINTY_COLUMNS]],
        left_on=["well", "row_id"],
        right_on=["well", "row_index"],
        how="left",
        validate="one_to_one",
    )
    if len(joined) != len(control) or joined[UNCERTAINTY_COLUMNS].isna().any().any():
        raise RuntimeError("control/features join is incomplete")
    truth_max_abs = float(np.max(np.abs(joined["ytrue"] - joined["truth"])))
    if truth_max_abs != 0.0:
        raise RuntimeError(f"truth mismatch after join: max_abs={truth_max_abs}")
    if int(joined.groupby("well", observed=True)["baseline"].nunique().max()) != 1:
        raise RuntimeError("baseline is not a per-well constant")

    overlap = features.loc[
        features["well"].isin(requested["well"].unique()),
        ["well", "row_index", *UNCERTAINTY_COLUMNS],
    ].merge(
        requested[["well", "row_index", *UNCERTAINTY_COLUMNS]],
        on=["well", "row_index"],
        suffixes=("_full", "_requested"),
        validate="one_to_one",
    )
    overlap_max_abs = {
        col: float(
            np.max(np.abs(overlap[f"{col}_full"] - overlap[f"{col}_requested"]))
        )
        for col in UNCERTAINTY_COLUMNS
    }
    if any(value != 0.0 for value in overlap_max_abs.values()):
        raise RuntimeError(f"requested/full uncertainty mismatch: {overlap_max_abs}")

    joined["base_se"] = (joined["ytrue"] - joined["control_tvt"]) ** 2
    joined["carry_se"] = (joined["ytrue"] - joined["baseline"]) ** 2
    well = joined.groupby("well", observed=True).agg(
        rows=("ytrue", "size"),
        base_sse=("base_se", "sum"),
        carry_sse=("carry_se", "sum"),
        truth_mean=("ytrue", "mean"),
        control_mean=("control_tvt", "mean"),
        control_median=("control_tvt", "median"),
        control_first=("control_tvt", "first"),
        control_last=("control_tvt", "last"),
        last_known_tvt=("baseline", "first"),
        pf_seed_std_mean=("pf_seed_std", "mean"),
        pf_seed_std_median=("pf_seed_std", "median"),
        pf_seed_std_std=("pf_seed_std", "std"),
        pf_seed_std_p75=("pf_seed_std", lambda s: quantile(s, 0.75)),
        pf_seed_std_p90=("pf_seed_std", lambda s: quantile(s, 0.90)),
        pf_seed_std_p95=("pf_seed_std", lambda s: quantile(s, 0.95)),
        pf_seed_std_max=("pf_seed_std", "max"),
        pf_best_loglik_step=("pf_best_loglik_step", "first"),
        pf_mean_loglik_step=("pf_mean_loglik_step", "first"),
        pf_spread_loglik_step=("pf_spread_loglik_step", "first"),
        pf_seed_entropy=("pf_seed_entropy", "first"),
        pf_effective_seeds=("pf_effective_seeds", "first"),
    ).reset_index()
    well["rmse"] = np.sqrt(well["base_sse"] / well["rows"])

    truth_lookup = well.set_index("well")["truth_mean"]
    control_mean_lookup = well.set_index("well")["control_mean"]
    control_median_lookup = well.set_index("well")["control_median"]
    joined["truth_mean_const_se"] = (
        joined["ytrue"] - joined["well"].map(truth_lookup)
    ) ** 2
    joined["control_mean_const_se"] = (
        joined["ytrue"] - joined["well"].map(control_mean_lookup)
    ) ** 2
    joined["control_median_const_se"] = (
        joined["ytrue"] - joined["well"].map(control_median_lookup)
    ) ** 2
    const_sse = joined.groupby("well", observed=True).agg(
        oracle_const_sse=("truth_mean_const_se", "sum"),
        control_mean_const_sse=("control_mean_const_se", "sum"),
        control_median_const_sse=("control_median_const_se", "sum"),
    ).reset_index()
    well = well.merge(const_sse, on="well", validate="one_to_one")

    base_sse_total = float(well["base_sse"].sum())
    rows_total = int(well["rows"].sum())
    base_rmse = float(np.sqrt(base_sse_total / rows_total))
    oracle_all_rmse = float(np.sqrt(well["oracle_const_sse"].sum() / rows_total))
    upper_bounds = {}
    for threshold in (15, 20, 25):
        mask = well["rmse"] > threshold
        new_sse = base_sse_total - float(well.loc[mask, "base_sse"].sum()) + float(
            well.loc[mask, "oracle_const_sse"].sum()
        )
        new_rmse = float(np.sqrt(new_sse / rows_total))
        upper_bounds[str(threshold)] = {
            "wells": int(mask.sum()),
            "share_wells": float(mask.mean()),
            "share_total_sse": float(well.loc[mask, "base_sse"].sum() / base_sse_total),
            "perfect_detection_plus_truth_mean_constant_rmse": new_rmse,
            "gain": base_rmse - new_rmse,
            "scope": "double oracle upper bound on the 10.37 arnav base+d OOF proxy",
        }

    detector_features = [
        "pf_seed_std_mean",
        "pf_seed_std_median",
        "pf_seed_std_std",
        "pf_seed_std_p75",
        "pf_seed_std_p90",
        "pf_seed_std_p95",
        "pf_seed_std_max",
        "pf_best_loglik_step",
        "pf_mean_loglik_step",
        "pf_spread_loglik_step",
        "pf_seed_entropy",
        "pf_effective_seeds",
    ]
    x = well[detector_features].to_numpy(dtype=float)
    model_names = ["logistic", "hgb", "extra_trees"]
    seeds = [2026072600 + i for i in range(10)]
    detector_results = {}
    all_scores: dict[str, dict[str, list[np.ndarray]]] = {}
    for threshold in (15, 20, 25):
        y = (well["rmse"].to_numpy() > threshold).astype(int)
        scores = repeated_oof_scores(x, y, model_names, seeds)
        all_scores[str(threshold)] = scores
        detector_results[str(threshold)] = {}
        for name, repeated_scores in scores.items():
            detector_results[str(threshold)][name] = {
                "pr_auc": summarize_metric(
                    [average_precision_score(y, score) for score in repeated_scores]
                ),
                "roc_auc": summarize_metric(
                    [roc_auc_score(y, score) for score in repeated_scores]
                ),
                "precision_at_31": summarize_metric(
                    [precision_at(y, score, 31) for score in repeated_scores]
                ),
                "precision_at_75": summarize_metric(
                    [precision_at(y, score, 75) for score in repeated_scores]
                ),
                "prevalence": float(y.mean()),
                "positives": int(y.sum()),
            }

    # A cross-fitted, inference-time constant estimate.  It predicts the offset
    # from the public engine's own well-mean using only public predictions and
    # the visible-prefix constant; it never uses the current well's truth.
    constant_features = [
        "control_mean",
        "control_median",
        "control_first",
        "control_last",
        "last_known_tvt",
    ]
    cx = well[constant_features].to_numpy(dtype=float)
    cy = (well["truth_mean"] - well["control_mean"]).to_numpy(dtype=float)
    constant_oof = np.full(len(well), np.nan, dtype=float)
    constant_splitter = KFold(n_splits=5, shuffle=True, random_state=2026072699)
    for train_idx, valid_idx in constant_splitter.split(cx):
        model = make_pipeline(
            SimpleImputer(strategy="median"),
            StandardScaler(),
            Ridge(alpha=10.0),
        )
        model.fit(cx[train_idx], cy[train_idx])
        constant_oof[valid_idx] = (
            well.loc[valid_idx, "control_mean"].to_numpy()
            + model.predict(cx[valid_idx])
        )
    if not np.isfinite(constant_oof).all():
        raise RuntimeError("cross-fitted learned constant is non-finite")
    constant_lookup = pd.Series(constant_oof, index=well["well"].astype(str))
    joined["learned_const_oof_se"] = (
        joined["ytrue"] - joined["well"].astype(str).map(constant_lookup)
    ) ** 2
    learned_sse = (
        joined.groupby("well", observed=True)["learned_const_oof_se"].sum().reset_index()
    )
    well = well.merge(learned_sse, on="well", validate="one_to_one")
    well["learned_constant_oof"] = constant_oof

    # Report both the strongest mean-PR model (logistic) and the predeclared
    # cross-model rank ensemble.  Selection is OOF; all replacement policies
    # below are inference-time computable except the explicitly named oracle.
    topk_results: dict[str, dict[str, dict[str, dict[str, float]]]] = {}
    y20 = (well["rmse"].to_numpy() > 20).astype(int)
    policies = {
        "last_known_tvt_constant": "carry_sse",
        "public_prediction_mean_constant": "control_mean_const_sse",
        "public_prediction_median_constant": "control_median_const_sse",
        "cross_fitted_learned_constant": "learned_const_oof_se",
        "truth_mean_constant_ORACLE": "oracle_const_sse",
    }
    for detector_name in ("logistic", "rank_ensemble"):
        topk_results[detector_name] = {}
        for k in (31, 75):
            topk_results[detector_name][str(k)] = {}
            for policy, sse_col in policies.items():
                gains = []
                rmses = []
                precisions = []
                selected_sse_shares = []
                for score in all_scores["20"][detector_name]:
                    order = np.lexsort((np.arange(len(score)), -score))
                    selected = order[:k]
                    replacement_sse = float(well.iloc[selected][sse_col].sum())
                    new_sse = (
                        base_sse_total
                        - float(well.iloc[selected]["base_sse"].sum())
                        + replacement_sse
                    )
                    new_rmse = float(np.sqrt(new_sse / rows_total))
                    rmses.append(new_rmse)
                    gains.append(base_rmse - new_rmse)
                    precisions.append(float(y20[selected].mean()))
                    selected_sse_shares.append(
                        float(well.iloc[selected]["base_sse"].sum() / base_sse_total)
                    )
                topk_results[detector_name][str(k)][policy] = {
                    "rmse": summarize_metric(rmses),
                    "gain": summarize_metric(gains),
                    "precision_for_rmse_gt_20": summarize_metric(precisions),
                    "selected_share_total_base_sse": summarize_metric(selected_sse_shares),
                    "oracle": policy.endswith("ORACLE"),
                }

    perfect_detection_feasible = {}
    for threshold in (15, 20, 25):
        selected = well["rmse"] > threshold
        perfect_detection_feasible[str(threshold)] = {}
        for policy, sse_col in policies.items():
            new_sse = (
                base_sse_total
                - float(well.loc[selected, "base_sse"].sum())
                + float(well.loc[selected, sse_col].sum())
            )
            new_rmse = float(np.sqrt(new_sse / rows_total))
            perfect_detection_feasible[str(threshold)][policy] = {
                "rmse": new_rmse,
                "gain": base_rmse - new_rmse,
                "oracle": policy.endswith("ORACLE"),
            }

    bimodal = pd.read_csv(BIMODAL_PATH)
    bimodal_active = pd.read_csv(BIMODAL_ACTIVE_PATH)
    branch_128 = pd.read_csv(BRANCH_128_PATH)
    report_wells = sorted(set(bimodal["well"].astype(str)) | set(branch_128["well"].astype(str)))
    report_labels = well.set_index("well").loc[report_wells, ["rmse"]].reset_index()
    report_labels["rmse_gt_15"] = report_labels["rmse"] > 15
    report_labels["rmse_gt_20"] = report_labels["rmse"] > 20
    report_labels["rmse_gt_25"] = report_labels["rmse"] > 25

    availability = {
        "requested_benchmark_oof_cache": {
            "rows": int(len(requested)),
            "wells": int(requested["well"].nunique()),
            "note": "Despite w773 in the filename, this cache contains the 150 benchmark wells only.",
        },
        "full_gate2_cache": {
            "rows": int(len(features)),
            "wells": int(features["well"].nunique()),
            "note": "Used for 773-well uncertainty coverage; its uncertainty values are byte-value identical on the 150-well overlap.",
        },
        "overlap_rows": int(len(overlap)),
        "overlap_wells": int(overlap["well"].nunique()),
        "overlap_feature_max_abs_diff": overlap_max_abs,
        "bimodal_selector_report": {
            "rows": int(len(bimodal)),
            "active_rows": int(
                bimodal["bimodal_active"].astype(str).str.lower().isin(["true", "1", "yes"]).sum()
            ),
            "active_file_rows": int(len(bimodal_active)),
            "coverage_note": "Only the three visible sample wells; all three are non-disasters in control OOF, so PR-AUC is not estimable.",
        },
        "pf_128_seed_branch_report": {
            "rows": int(len(branch_128)),
            "applied_rows": int((branch_128["reason"] == "applied").sum()),
            "coverage_note": "Only the same three visible sample wells; no 773-well 128-seed disagreement artifact exists locally.",
        },
    }

    result = {
        "scope": "773-well arnav base+d OOF proxy; metrics must not be transferred numerically to the true 6.439/6.44 engine",
        "inputs": {
            str(path.relative_to(ROOT)): sha256(path)
            for path in (
                CONTROL_PATH,
                FEATURES_FULL_PATH,
                FEATURES_REQUESTED_PATH,
                BIMODAL_PATH,
                BIMODAL_ACTIVE_PATH,
                BRANCH_128_PATH,
            )
        },
        "checks": {
            "rows": rows_total,
            "wells": int(len(well)),
            "truth_join_max_abs_diff": truth_max_abs,
            "base_rmse": base_rmse,
            "all_well_truth_mean_constant_oracle_rmse": oracle_all_rmse,
        },
        "upper_bounds": upper_bounds,
        "uncertainty_feature_columns": detector_features,
        "detector_results": detector_results,
        "topk_results_primary_target_rmse_gt_20": topk_results,
        "perfect_detection_replacement_results": perfect_detection_feasible,
        "artifact_availability": availability,
        "three_visible_report_well_labels": report_labels.to_dict(orient="records"),
        "interpretation_guard": {
            "oracle_definition": "perfect disaster detection plus each selected well's truth-mean constant",
            "realizable_definition": "OOF detector selection plus a constant computable without the selected well's hidden truth",
            "not_a_644_engine_estimate": True,
        },
    }

    with (OUT_DIR / "diagnostic.json").open("w", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
    well.to_csv(OUT_DIR / "well_features_and_labels.csv", index=False)
    report_labels.to_csv(OUT_DIR / "three_visible_report_well_labels.csv", index=False)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
