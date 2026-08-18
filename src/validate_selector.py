"""Validate the Gate 3 visible-prefix selector on the fixed 150-well split.

For every well, pseudo-hidden candidates are produced only by the LightGBM
fold that excluded that well.  Policy selection uses A-tune; the selected
policy is evaluated once on B-heldout.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.model_selection import GroupKFold

from postprocess import project_u_values
from residual_gbm import (
    HW_INFERENCE_COLUMNS,
    TW_INFERENCE_COLUMNS,
    assert_no_leakage,
    build_well_features,
    predict_pf_with_diagnostics,
    residual_to_tvt,
)
from selector import (
    PrefixCutStats,
    PrefixReport,
    SelectorPolicy,
    aggregate_prefix_report,
    mask_after_cut,
    prefix_cut_stats,
    report_to_dict,
    select_pf_weight,
    visible_prefix_cuts,
)


ROOT = Path(__file__).resolve().parents[1]
TRAIN_DIR = ROOT / "data" / "raw" / "train"
PROCESSED_DIR = ROOT / "data" / "processed"
BENCHMARK_PATH = (
    PROCESSED_DIR / "gate2_features_w773_sample2026_p500_s8_benchmark_oof.pkl"
)
MODEL_PREFIX = "gate2_lgb_full"
FOLDS = 5
FOLD_SEED = 2026


def _well_ids() -> list[str]:
    return sorted(
        path.name.replace("__horizontal_well.csv", "")
        for path in TRAIN_DIR.glob("*__horizontal_well.csv")
    )


def _well_fold_map() -> dict[str, int]:
    wells = np.asarray(_well_ids(), dtype=object)
    fold_map: dict[str, int] = {}
    splitter = GroupKFold(n_splits=FOLDS, shuffle=True, random_state=FOLD_SEED)
    for fold, (_, valid_indices) in enumerate(
        splitter.split(np.zeros(len(wells)), groups=wells)
    ):
        for well in wells[valid_indices]:
            fold_map[str(well)] = fold
    if len(fold_map) != len(wells):
        raise RuntimeError("failed to assign every well to one OOF fold")
    return fold_map


def _load_boosters() -> list[lgb.Booster]:
    paths = [
        ROOT / "models" / f"{MODEL_PREFIX}_fold{fold}.txt"
        for fold in range(FOLDS)
    ]
    missing = [str(path) for path in paths if not path.exists()]
    if missing:
        raise FileNotFoundError(f"missing OOF boosters: {missing}")
    return [lgb.Booster(model_file=str(path)) for path in paths]


def _project_prefix_frame(frame: pd.DataFrame, pf_tvt: np.ndarray) -> np.ndarray:
    return project_u_values(
        frame["md"],
        frame["z"],
        pf_tvt,
        ps_md=float(frame["ps_md"].iloc[0]),
        anchor_u=float(frame["ps_u"].iloc[0]),
        degree=3,
        blend=0.75,
    )


def _report_from_row(row: pd.Series) -> PrefixReport:
    return PrefixReport(
        cuts=int(row["prefix_cuts"]),
        rows=int(row["prefix_rows"]),
        best_pf_weight=float(row["prefix_best_pf_weight"]),
        best_score=float(row["prefix_best_score"]),
        gbm_score=float(row["prefix_gbm_score"]),
        gain=float(row["prefix_gain"]),
        rank_margin=float(row["prefix_rank_margin"]),
        consistency=float(row["prefix_consistency"]),
        cut_weight_std=float(row["prefix_cut_weight_std"]),
    )


def _calibrate_one_well(
    well: str,
    *,
    fold: int,
    booster: lgb.Booster,
    particles: int,
    seeds: int,
    cut_fractions: tuple[float, ...],
) -> dict[str, Any]:
    horizontal_path = TRAIN_DIR / f"{well}__horizontal_well.csv"
    typewell_path = TRAIN_DIR / f"{well}__typewell.csv"
    raw_hw = pd.read_csv(horizontal_path)
    inference_hw = raw_hw.loc[:, HW_INFERENCE_COLUMNS].copy()
    tw = pd.read_csv(typewell_path).loc[:, TW_INFERENCE_COLUMNS].copy()
    cuts = visible_prefix_cuts(inference_hw, fractions=cut_fractions)
    if not cuts:
        raise ValueError(f"{well}: no valid visible-prefix cuts")

    feature_columns = list(booster.feature_name())
    assert_no_leakage(feature_columns)
    original_visible_truth = pd.to_numeric(
        inference_hw["TVT_input"], errors="coerce"
    ).to_numpy(dtype=float)
    stats: list[PrefixCutStats] = []
    cut_audit: list[dict[str, float | int]] = []
    for cut in cuts:
        masked_hw = mask_after_cut(inference_hw, cut)
        pf = predict_pf_with_diagnostics(
            masked_hw,
            tw,
            n_seeds=seeds,
            n_particles=particles,
            likelihood_scale=5.0,
            reference_core=True,
        )
        feature_frame = build_well_features(
            well,
            masked_hw,
            tw,
            pf=pf,
            include_target=False,
        )
        missing_features = set(feature_columns) - set(feature_frame.columns)
        if missing_features:
            raise ValueError(
                f"{well}: pseudo-hidden frame missing features "
                f"{sorted(missing_features)}"
            )
        raw_residual = booster.predict(
            feature_frame.loc[:, feature_columns],
            num_iteration=booster.best_iteration,
            num_threads=1,
        )
        gbm_tvt = residual_to_tvt(feature_frame, raw_residual, tau=85.0)
        pf_projected = _project_prefix_frame(
            feature_frame,
            feature_frame["pf_tvt"].to_numpy(dtype=float),
        )

        row_positions = feature_frame["row_index"].to_numpy(dtype=int)
        position_lookup = {
            int(row_position): offset
            for offset, row_position in enumerate(row_positions)
        }
        missing_holdout = [
            position
            for position in cut.holdout_positions
            if position not in position_lookup
        ]
        if missing_holdout:
            raise RuntimeError(
                f"{well}: {len(missing_holdout)} pseudo-hidden rows were not predicted"
            )
        offsets = np.asarray(
            [position_lookup[position] for position in cut.holdout_positions],
            dtype=int,
        )
        truth = original_visible_truth[np.asarray(cut.holdout_positions, dtype=int)]
        cut_stats = prefix_cut_stats(
            truth,
            gbm_tvt[offsets],
            pf_projected[offsets],
            fraction=cut.fraction,
        )
        stats.append(cut_stats)
        cut_audit.append(
            {
                "fraction": cut.fraction,
                "rows": cut_stats.rows,
                "gbm_rmse": cut_stats.rmse(0.0),
                "pf_rmse": cut_stats.rmse(1.0),
                "optimal_pf_weight": float(
                    np.clip(
                        cut_stats.quad_b / max(cut_stats.quad_a, 1e-12),
                        0.0,
                        1.0,
                    )
                ),
            }
        )

    report = aggregate_prefix_report(stats)
    output: dict[str, Any] = {
        "well": well,
        "oof_fold": int(fold),
        **{f"prefix_{key}": value for key, value in report_to_dict(report).items()},
        "cut_audit": json.dumps(cut_audit, sort_keys=True),
    }
    return output


def _policy_candidates() -> list[SelectorPolicy]:
    return [
        SelectorPolicy("direct_s25", shrink=0.25),
        SelectorPolicy("direct_s50", shrink=0.50),
        SelectorPolicy("direct_s75", shrink=0.75),
        SelectorPolicy("direct_s100", shrink=1.00),
        SelectorPolicy(
            "guarded_s25",
            shrink=0.25,
            min_gain=0.25,
            min_consistency=2.0 / 3.0,
            max_best_score=12.0,
        ),
        SelectorPolicy(
            "guarded_s50",
            shrink=0.50,
            min_gain=0.25,
            min_consistency=2.0 / 3.0,
            max_best_score=12.0,
        ),
        SelectorPolicy(
            "guarded_s75",
            shrink=0.75,
            min_gain=0.50,
            min_consistency=2.0 / 3.0,
            max_best_score=10.0,
        ),
        SelectorPolicy(
            "guarded_s100",
            shrink=1.00,
            min_gain=0.75,
            min_consistency=1.0,
            max_best_score=8.0,
        ),
    ]


def _pooled_rmse(table: pd.DataFrame, weights: np.ndarray) -> float:
    weights = np.clip(np.asarray(weights, dtype=float), 0.0, 1.0)
    sse = (
        table["quad_c"].to_numpy(dtype=float)
        - 2.0 * weights * table["quad_b"].to_numpy(dtype=float)
        + weights**2 * table["quad_a"].to_numpy(dtype=float)
    )
    return float(np.sqrt(np.sum(sse) / table["points"].sum()))


def _stability_metrics(
    table: pd.DataFrame,
    weights: np.ndarray,
    *,
    seed: int,
) -> dict[str, Any]:
    """Quantify whether a pooled gain depends on a small number of wells."""
    weights = np.asarray(weights, dtype=float)
    gbm_sse = table["quad_c"].to_numpy(dtype=float)
    selector_sse = (
        gbm_sse
        - 2.0 * weights * table["quad_b"].to_numpy(dtype=float)
        + weights**2 * table["quad_a"].to_numpy(dtype=float)
    )
    points = table["points"].to_numpy(dtype=float)
    active = weights > 0
    per_well_gain = gbm_sse - selector_sse

    jackknife_gains = []
    if len(table) > 1:
        for removed in range(len(table)):
            keep = np.arange(len(table)) != removed
            jackknife_gains.append(
                float(
                    np.sqrt(np.sum(gbm_sse[keep]) / np.sum(points[keep]))
                    - np.sqrt(np.sum(selector_sse[keep]) / np.sum(points[keep]))
                )
            )

    rng = np.random.default_rng(seed)
    bootstrap_gains = []
    for _ in range(2000):
        sample = rng.integers(0, len(table), size=len(table))
        bootstrap_gains.append(
            float(
                np.sqrt(np.sum(gbm_sse[sample]) / np.sum(points[sample]))
                - np.sqrt(np.sum(selector_sse[sample]) / np.sum(points[sample]))
            )
        )
    bootstrap_quantiles = np.quantile(bootstrap_gains, (0.025, 0.50, 0.975))
    return {
        "active_wells": int(np.sum(active)),
        "active_well_wins": int(np.sum(active & (per_well_gain > 0))),
        "active_well_harms": int(np.sum(active & (per_well_gain < 0))),
        "jackknife_gain_min": (
            float(np.min(jackknife_gains)) if jackknife_gains else None
        ),
        "jackknife_gain_median": (
            float(np.median(jackknife_gains)) if jackknife_gains else None
        ),
        "bootstrap_well_gain_p025": float(bootstrap_quantiles[0]),
        "bootstrap_well_gain_p50": float(bootstrap_quantiles[1]),
        "bootstrap_well_gain_p975": float(bootstrap_quantiles[2]),
    }


def _actual_stats(benchmark: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for well, group in benchmark.groupby("well", sort=False):
        truth = group["truth"].to_numpy(dtype=float)
        gbm = group["gbm_tvt"].to_numpy(dtype=float)
        pf = group["pf_projected_tvt"].to_numpy(dtype=float)
        difference = pf - gbm
        error = truth - gbm
        rows.append(
            {
                "well": well,
                "split": group["split"].iloc[0],
                "points": len(group),
                "quad_a": float(np.sum(difference**2)),
                "quad_b": float(np.sum(difference * error)),
                "quad_c": float(np.sum(error**2)),
            }
        )
    return pd.DataFrame(rows)


def _evaluate(calibration: pd.DataFrame, benchmark: pd.DataFrame) -> dict[str, Any]:
    actual = _actual_stats(benchmark)
    table = actual.merge(calibration, on="well", how="left", validate="one_to_one")
    if table.filter(like="prefix_").isna().any().any():
        missing = table.loc[table["prefix_cuts"].isna(), "well"].tolist()
        raise RuntimeError(f"missing prefix calibration for wells: {missing}")

    tune = table.loc[table["split"].eq("A-tune")].reset_index(drop=True)
    heldout = table.loc[table["split"].eq("B-heldout")].reset_index(drop=True)
    if tune.empty or heldout.empty:
        raise ValueError("validation requires both A-tune and B-heldout wells")

    policies = _policy_candidates()
    a_scores: dict[str, float] = {}
    policy_weights: dict[str, np.ndarray] = {}
    for policy in policies:
        weights = np.asarray(
            [
                select_pf_weight(_report_from_row(row), policy)
                for _, row in table.iterrows()
            ],
            dtype=float,
        )
        policy_weights[policy.name] = weights
        a_scores[policy.name] = _pooled_rmse(
            tune,
            weights[table["split"].eq("A-tune").to_numpy()],
        )

    selected_name = min(a_scores, key=a_scores.get)
    selected_policy = next(policy for policy in policies if policy.name == selected_name)
    selected_weights = policy_weights[selected_name]
    table["selected_pf_weight"] = selected_weights

    tune_mask = table["split"].eq("A-tune").to_numpy()
    heldout_mask = table["split"].eq("B-heldout").to_numpy()
    global_weight = float(
        np.clip(
            tune["quad_b"].sum() / max(tune["quad_a"].sum(), 1e-12),
            0.0,
            1.0,
        )
    )

    metrics: dict[str, dict[str, float]] = {}
    for label, split_table, mask in (
        ("A-tune", tune, tune_mask),
        ("B-heldout", heldout, heldout_mask),
    ):
        selector_rmse = _pooled_rmse(split_table, selected_weights[mask])
        gbm_rmse = _pooled_rmse(split_table, np.zeros(len(split_table)))
        global_rmse = _pooled_rmse(
            split_table, np.full(len(split_table), global_weight)
        )
        metrics[label] = {
            "wells": int(len(split_table)),
            "points": int(split_table["points"].sum()),
            "gbm_rmse": gbm_rmse,
            "global_fixed_pf_weight": global_weight,
            "global_fixed_rmse": global_rmse,
            "selector_rmse": selector_rmse,
            "selector_improvement_vs_gbm": gbm_rmse - selector_rmse,
            "selector_improvement_vs_global": global_rmse - selector_rmse,
            "selector_weight_mean": float(np.mean(selected_weights[mask])),
            "selector_weight_nonzero_rate": float(np.mean(selected_weights[mask] > 0)),
            "stability": _stability_metrics(
                split_table,
                selected_weights[mask],
                seed=FOLD_SEED + (0 if label == "A-tune" else 1),
            ),
        }

    selected_policy_dict = {
        key: value if not isinstance(value, float) or np.isfinite(value) else None
        for key, value in selected_policy.__dict__.items()
    }
    result = {
        "protocol": {
            "selector_inputs": list(HW_INFERENCE_COLUMNS),
            "typewell_inputs": list(TW_INFERENCE_COLUMNS),
            "training_only_columns_rejected": True,
            "pseudo_gbm_model": "current-well-excluded GroupKFold booster",
            "policy_tuned_on": "A-tune",
            "heldout_used_once": "B-heldout",
        },
        "a_policy_scores": dict(sorted(a_scores.items(), key=lambda item: item[1])),
        "selected_policy": selected_policy_dict,
        "metrics": metrics,
        "a_b_same_direction_vs_gbm": all(
            metrics[split]["selector_improvement_vs_gbm"] > 0
            for split in ("A-tune", "B-heldout")
        ),
    }
    return {"result": result, "table": table}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-wells", type=int, default=150)
    parser.add_argument("--particles", type=int, default=350)
    parser.add_argument("--seeds", type=int, default=4)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--cut-fractions", default="0.50,0.65,0.75")
    parser.add_argument("--force-cache", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    cut_fractions = tuple(float(value) for value in args.cut_fractions.split(","))
    benchmark = pd.read_pickle(BENCHMARK_PATH)
    tune_wells = list(
        dict.fromkeys(
            benchmark.loc[benchmark["split"].eq("A-tune"), "well"].astype(str)
        )
    )
    heldout_wells = list(
        dict.fromkeys(
            benchmark.loc[benchmark["split"].eq("B-heldout"), "well"].astype(str)
        )
    )
    per_split = max(1, min(args.n_wells // 2, len(tune_wells), len(heldout_wells)))
    selected_wells = tune_wells[:per_split] + heldout_wells[:per_split]
    benchmark = benchmark.loc[benchmark["well"].isin(selected_wells)].reset_index(drop=True)
    fold_map = _well_fold_map()
    boosters = _load_boosters()
    fraction_tag = "-".join(f"{value:.2f}".replace(".", "") for value in cut_fractions)
    cache_path = PROCESSED_DIR / (
        f"gate3_selector_prefix_w{len(selected_wells)}_"
        f"p{args.particles}_s{args.seeds}_c{fraction_tag}.pkl"
    )
    print(
        json.dumps(
            {
                "wells": len(selected_wells),
                "particles": args.particles,
                "seeds": args.seeds,
                "jobs": args.jobs,
                "cut_fractions": cut_fractions,
                "cache": str(cache_path),
            },
            sort_keys=True,
        ),
        flush=True,
    )

    if cache_path.exists() and not args.force_cache:
        print(f"loading cache: {cache_path}", flush=True)
        calibration = pd.read_pickle(cache_path)
    else:
        rows = Parallel(n_jobs=args.jobs, prefer="threads", verbose=10)(
            delayed(_calibrate_one_well)(
                well,
                fold=fold_map[well],
                booster=boosters[fold_map[well]],
                particles=args.particles,
                seeds=args.seeds,
                cut_fractions=cut_fractions,
            )
            for well in selected_wells
        )
        calibration = pd.DataFrame(rows)
        calibration.to_pickle(cache_path)
        calibration.to_csv(cache_path.with_suffix(".csv"), index=False)
        print(f"wrote prefix cache: {cache_path}", flush=True)

    evaluated = _evaluate(calibration, benchmark)
    result = evaluated["result"]
    result["calibration"] = {
        "wells": len(selected_wells),
        "particles": args.particles,
        "seeds": args.seeds,
        "cut_fractions": list(cut_fractions),
        "oof_folds": FOLDS,
        "fold_seed": FOLD_SEED,
    }
    print(json.dumps(result, indent=2, sort_keys=True), flush=True)
    result_path = cache_path.with_name(cache_path.stem + "_results.json")
    result_path.write_text(
        json.dumps(result, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    evaluated["table"].to_csv(
        cache_path.with_name(cache_path.stem + "_per_well.csv"),
        index=False,
    )
    print(f"wrote results: {result_path}", flush=True)


if __name__ == "__main__":
    main()
