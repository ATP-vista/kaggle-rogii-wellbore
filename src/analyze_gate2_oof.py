"""Reconstruct saved Gate 2 OOF predictions and diagnose blend stability.

This is a read-mostly analysis utility.  It loads the feature cache and saved
fold boosters, reproduces the same GroupKFold assignment, and writes only the
fixed 150-well benchmark trajectories plus per-well diagnostics.
"""

from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

from postprocess import project_u_values
from residual_gbm import residual_to_tvt


ROOT = Path(__file__).resolve().parents[1]
TRAIN_DIR = ROOT / "data" / "raw" / "train"


def _benchmark_wells(frame: pd.DataFrame) -> tuple[list[str], set[str], set[str]]:
    paths = sorted(glob.glob(str(TRAIN_DIR / "*__horizontal_well.csv")))
    rng = np.random.default_rng(2026)
    indices = rng.choice(len(paths), size=150, replace=False)
    ordered = [
        Path(paths[index]).name.replace("__horizontal_well.csv", "")
        for index in indices
    ]
    present = set(frame["well"].astype(str).unique())
    ordered = [well for well in ordered if well in present]
    return ordered, set(ordered[:75]), set(ordered[75:])


def _project(frame: pd.DataFrame, prediction: np.ndarray) -> np.ndarray:
    output = prediction.copy()
    for _, indices in frame.groupby("well", sort=False).groups.items():
        positions = np.asarray(indices, dtype=int)
        group = frame.loc[positions]
        output[positions] = project_u_values(
            group["md"],
            group["z"],
            output[positions],
            ps_md=float(group["ps_md"].iloc[0]),
            anchor_u=float(group["ps_u"].iloc[0]),
            degree=3,
            blend=0.75,
        )
    return output


def _optimal_weight(
    truth: np.ndarray,
    gbm: np.ndarray,
    pf: np.ndarray,
) -> float:
    difference = pf - gbm
    denominator = float(np.sum(difference**2))
    if denominator <= 1e-12:
        return 0.0
    numerator = float(np.sum(difference * (truth - gbm)))
    return float(np.clip(numerator / denominator, 0.0, 1.0))


def _rmse(truth: np.ndarray, prediction: np.ndarray) -> float:
    return float(np.sqrt(np.mean((truth - prediction) ** 2)))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache",
        type=Path,
        default=ROOT
        / "data"
        / "processed"
        / "gate2_features_w773_sample2026_p500_s8.pkl",
    )
    parser.add_argument("--model-prefix", default="gate2_lgb_full")
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--tau", type=float, default=85.0)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    print(f"loading {args.cache}", flush=True)
    frame = pd.read_pickle(args.cache)
    model_paths = [
        ROOT / "models" / f"{args.model_prefix}_fold{fold}.txt"
        for fold in range(args.folds)
    ]
    missing = [str(path) for path in model_paths if not path.exists()]
    if missing:
        raise FileNotFoundError(f"missing saved boosters: {missing}")

    groups = frame["well"].astype(str).to_numpy()
    splitter = GroupKFold(
        n_splits=args.folds,
        shuffle=True,
        random_state=args.seed,
    )
    raw_oof = np.full(len(frame), np.nan, dtype=np.float32)
    for fold, (_, valid_indices) in enumerate(
        splitter.split(frame, frame["target"], groups=groups)
    ):
        booster = lgb.Booster(model_file=str(model_paths[fold]))
        features = booster.feature_name()
        raw_oof[valid_indices] = booster.predict(
            frame.iloc[valid_indices].loc[:, features],
            num_iteration=booster.best_iteration,
        ).astype(np.float32)
        print(
            f"fold={fold} valid_wells={len(np.unique(groups[valid_indices]))} "
            f"valid_rows={len(valid_indices)}",
            flush=True,
        )
    if not np.isfinite(raw_oof).all():
        raise RuntimeError("reconstructed OOF predictions contain non-finite values")

    ordered_wells, tune_wells, heldout_wells = _benchmark_wells(frame)
    benchmark_mask = frame["well"].isin(set(ordered_wells)).to_numpy()
    benchmark = frame.loc[benchmark_mask].copy().reset_index(drop=True)
    benchmark_raw = raw_oof[benchmark_mask]
    truth = benchmark["truth"].to_numpy(dtype=float)
    gbm = residual_to_tvt(benchmark, benchmark_raw, tau=args.tau)
    pf = benchmark["pf_tvt"].to_numpy(dtype=float)
    pf_projected = _project(benchmark, pf)
    benchmark["gbm_tvt"] = gbm.astype(np.float32)
    benchmark["pf_projected_tvt"] = pf_projected.astype(np.float32)
    benchmark["raw_oof_residual"] = benchmark_raw
    benchmark["split"] = np.where(
        benchmark["well"].isin(tune_wells),
        "A-tune",
        "B-heldout",
    )

    aggregate_features = [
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
    for well, group in benchmark.groupby("well", sort=False):
        positions = group.index.to_numpy(dtype=int)
        y = truth[positions]
        g = gbm[positions]
        p = pf_projected[positions]
        weight = _optimal_weight(y, g, p)
        row = {
            "well": well,
            "split": group["split"].iloc[0],
            "points": len(group),
            "gbm_rmse": _rmse(y, g),
            "pf_projected_rmse": _rmse(y, p),
            "optimal_pf_weight": weight,
            "oracle_blend_rmse": _rmse(y, (1.0 - weight) * g + weight * p),
        }
        for feature in aggregate_features:
            values = group[feature].to_numpy(dtype=float)
            row[f"{feature}_mean"] = float(np.nanmean(values))
            if feature in {"pf_seed_std"}:
                row[f"{feature}_p90"] = float(np.nanquantile(values, 0.90))
        rows.append(row)
    per_well = pd.DataFrame(rows)

    summary: dict[str, dict[str, float]] = {}
    for label, mask in {
        "ALL": np.ones(len(benchmark), dtype=bool),
        "A-tune": benchmark["split"].eq("A-tune").to_numpy(),
        "B-heldout": benchmark["split"].eq("B-heldout").to_numpy(),
    }.items():
        weight = _optimal_weight(truth[mask], gbm[mask], pf_projected[mask])
        summary[label] = {
            "points": int(mask.sum()),
            "gbm_rmse": _rmse(truth[mask], gbm[mask]),
            "pf_projected_rmse": _rmse(truth[mask], pf_projected[mask]),
            "optimal_pf_weight": weight,
            "optimal_scalar_blend_rmse": _rmse(
                truth[mask],
                (1.0 - weight) * gbm[mask] + weight * pf_projected[mask],
            ),
            "oracle_per_well_blend_rmse": float(
                np.sqrt(
                    np.sum(
                        per_well.loc[
                            per_well["split"].eq(label)
                            if label != "ALL"
                            else np.ones(len(per_well), dtype=bool),
                            "oracle_blend_rmse",
                        ].to_numpy(dtype=float)
                        ** 2
                        * per_well.loc[
                            per_well["split"].eq(label)
                            if label != "ALL"
                            else np.ones(len(per_well), dtype=bool),
                            "points",
                        ].to_numpy(dtype=float)
                    )
                    / mask.sum()
                )
            ),
        }
    print(json.dumps(summary, indent=2, sort_keys=True), flush=True)

    output_stem = args.cache.with_name(args.cache.stem + "_benchmark_oof")
    keep_columns = [
        "well",
        "row_index",
        "eval_order",
        "truth",
        "baseline",
        "md",
        "z",
        "md_since",
        "ps_md",
        "ps_u",
        "pf_tvt",
        "gbm_tvt",
        "pf_projected_tvt",
        "raw_oof_residual",
        "split",
    ] + aggregate_features
    benchmark.loc[:, list(dict.fromkeys(keep_columns))].to_pickle(
        output_stem.with_suffix(".pkl")
    )
    per_well.to_csv(output_stem.with_name(output_stem.name + "_per_well.csv"), index=False)
    output_stem.with_suffix(".json").write_text(
        json.dumps(summary, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    print(f"wrote {output_stem}.pkl/.json and per-well CSV", flush=True)


if __name__ == "__main__":
    main()
