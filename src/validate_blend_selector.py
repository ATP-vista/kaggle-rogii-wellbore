"""Test an inference-feature blend selector without tuning on B-heldout.

Candidate selectors are ranked by five-fold cross-validation inside A-tune.
Only the winning candidate is then fit on all A wells and evaluated once on
B-heldout.  The loss is computed from per-well sufficient statistics, exactly
matching pooled row-level RMSE.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
BENCHMARK_PATH = (
    PROCESSED / "gate2_features_w773_sample2026_p500_s8_benchmark_oof.pkl"
)


def _per_well_table(frame: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    feature_bases = [
        "pf_seed_std",
        "pf_best_loglik_step",
        "pf_mean_loglik_step",
        "pf_spread_loglik_step",
        "pf_seed_entropy",
        "pf_effective_seeds",
        "known_rows",
        "eval_rows",
        "known_tvt_range",
        "known_tvt_std",
        "known_gr_mean",
        "known_gr_std",
        "known_z_range",
        "tail_du_dmd",
        "tail_dtvt_dmd",
        "tw_tvt_span",
        "tw_gr_mean",
        "tw_gr_std",
        "x",
        "y",
    ]
    rows = []
    for well, group in frame.groupby("well", sort=False):
        truth = group["truth"].to_numpy(dtype=float)
        gbm = group["gbm_tvt"].to_numpy(dtype=float)
        pf = group["pf_projected_tvt"].to_numpy(dtype=float)
        difference = pf - gbm
        gbm_error = truth - gbm
        a = float(np.sum(difference**2))
        b = float(np.sum(difference * gbm_error))
        row = {
            "well": well,
            "split": group["split"].iloc[0],
            "points": len(group),
            "quad_a": a,
            "quad_b": b,
            "quad_c": float(np.sum(gbm_error**2)),
            "target_weight": float(np.clip(b / max(a, 1e-12), 0.0, 1.0)),
            "model_diff_rmse": float(np.sqrt(np.mean(difference**2))),
            "model_diff_p90": float(np.quantile(np.abs(difference), 0.90)),
            "model_diff_mean": float(np.mean(difference)),
            "gbm_delta_mean": float(np.mean(gbm - group["baseline"].to_numpy(dtype=float))),
            "gbm_delta_std": float(np.std(gbm - group["baseline"].to_numpy(dtype=float))),
            "pf_delta_mean": float(np.mean(pf - group["baseline"].to_numpy(dtype=float))),
            "pf_delta_std": float(np.std(pf - group["baseline"].to_numpy(dtype=float))),
        }
        for feature in feature_bases:
            values = group[feature].to_numpy(dtype=float)
            row[f"{feature}_mean"] = float(np.nanmean(values))
            if feature == "pf_seed_std":
                row[f"{feature}_p90"] = float(np.nanquantile(values, 0.90))
        rows.append(row)
    table = pd.DataFrame(rows)
    non_features = {
        "well",
        "split",
        "points",
        "quad_a",
        "quad_b",
        "quad_c",
        "target_weight",
    }
    features = [column for column in table.columns if column not in non_features]
    return table, features


def _pooled_rmse(table: pd.DataFrame, weights: np.ndarray) -> float:
    weights = np.clip(np.asarray(weights, dtype=float), 0.0, 1.0)
    sse = (
        table["quad_c"].to_numpy(dtype=float)
        - 2.0 * weights * table["quad_b"].to_numpy(dtype=float)
        + weights**2 * table["quad_a"].to_numpy(dtype=float)
    )
    return float(np.sqrt(np.sum(sse) / table["points"].sum()))


def _candidate_factories() -> dict[str, object]:
    candidates: dict[str, object] = {}
    for alpha in (0.1, 1.0, 10.0, 100.0, 1000.0):
        candidates[f"ridge_a{alpha:g}"] = lambda alpha=alpha: make_pipeline(
            SimpleImputer(strategy="median"),
            StandardScaler(),
            Ridge(alpha=alpha),
        )
    for depth in (1, 2, 3):
        for leaf in (5, 10, 15):
            candidates[f"rf_d{depth}_leaf{leaf}"] = (
                lambda depth=depth, leaf=leaf: make_pipeline(
                    SimpleImputer(strategy="median"),
                    RandomForestRegressor(
                        n_estimators=500,
                        max_depth=depth,
                        min_samples_leaf=leaf,
                        max_features=0.7,
                        random_state=2026,
                        n_jobs=-1,
                    ),
                )
            )
    return candidates


def _fit(model: object, x: pd.DataFrame, y: np.ndarray, sample_weight: np.ndarray) -> None:
    final_name = model.steps[-1][0]
    model.fit(x, y, **{f"{final_name}__sample_weight": sample_weight})


def main() -> None:
    frame = pd.read_pickle(BENCHMARK_PATH)
    table, features = _per_well_table(frame)
    tune = table.loc[table["split"].eq("A-tune")].reset_index(drop=True)
    heldout = table.loc[table["split"].eq("B-heldout")].reset_index(drop=True)
    x_tune = tune.loc[:, features]
    y_tune = tune["target_weight"].to_numpy(dtype=float)
    fit_weight = np.maximum(tune["quad_a"].to_numpy(dtype=float), 1e-6)
    splitter = KFold(n_splits=5, shuffle=True, random_state=2026)

    cv_scores: dict[str, float] = {}
    constant_predictions = np.zeros(len(tune), dtype=float)
    for train_indices, valid_indices in splitter.split(tune):
        weight = float(
            np.clip(
                tune.loc[train_indices, "quad_b"].sum()
                / max(tune.loc[train_indices, "quad_a"].sum(), 1e-12),
                0.0,
                1.0,
            )
        )
        constant_predictions[valid_indices] = weight
    cv_scores["constant"] = _pooled_rmse(tune, constant_predictions)

    factories = _candidate_factories()
    for name, factory in factories.items():
        predictions = np.zeros(len(tune), dtype=float)
        for train_indices, valid_indices in splitter.split(tune):
            model = factory()
            _fit(
                model,
                x_tune.iloc[train_indices],
                y_tune[train_indices],
                fit_weight[train_indices],
            )
            predictions[valid_indices] = np.clip(
                model.predict(x_tune.iloc[valid_indices]),
                0.0,
                1.0,
            )
        cv_scores[name] = _pooled_rmse(tune, predictions)

    selected = min(cv_scores, key=cv_scores.get)
    if selected == "constant":
        selected_model = None
        selected_weight = float(
            np.clip(tune["quad_b"].sum() / max(tune["quad_a"].sum(), 1e-12), 0.0, 1.0)
        )
        heldout_weights = np.full(len(heldout), selected_weight)
    else:
        selected_model = factories[selected]()
        _fit(selected_model, x_tune, y_tune, fit_weight)
        heldout_weights = np.clip(
            selected_model.predict(heldout.loc[:, features]),
            0.0,
            1.0,
        )

    gbm_heldout = _pooled_rmse(heldout, np.zeros(len(heldout)))
    selected_heldout = _pooled_rmse(heldout, heldout_weights)
    result = {
        "feature_count": len(features),
        "a_cv_scores": dict(sorted(cv_scores.items(), key=lambda item: item[1])),
        "selected": selected,
        "selected_a_cv_rmse": cv_scores[selected],
        "b_heldout_gbm_rmse": gbm_heldout,
        "b_heldout_selected_rmse": selected_heldout,
        "b_heldout_improvement": gbm_heldout - selected_heldout,
        "b_weight_mean": float(np.mean(heldout_weights)),
        "b_weight_min": float(np.min(heldout_weights)),
        "b_weight_max": float(np.max(heldout_weights)),
    }
    print(json.dumps(result, indent=2, sort_keys=True), flush=True)
    output = PROCESSED / "gate2_blend_selector_results.json"
    output.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
    print(f"wrote {output}", flush=True)


if __name__ == "__main__":
    main()
