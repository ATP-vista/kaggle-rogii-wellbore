#!/usr/bin/env python3
"""Realizable top-K replacement gains for the strict PF128 detector."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold, StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from diagnose_pf128_tail import is_disagreement_feature


ROOT = Path(__file__).resolve().parents[1]
FEATURES_PATH = ROOT / "data/processed/pf128_tail_dev593_features.csv"
DEV_PATH = ROOT / "data/processed/C_DEVELOPMENT_WELLS_593.json"
CONTROL_PATH = ROOT / "docs/control_audit/2026-07-25/control_oof_arnav.parquet"
OUT_DIR = ROOT / "docs/control_audit/2026-07-26/pf128_tail_dev593"


def main() -> None:
    wells = [str(x) for x in json.loads(DEV_PATH.read_text())["well_ids"]]
    features = pd.read_csv(FEATURES_PATH)
    features["well"] = features["well"].astype(str)
    features = features.set_index("well").loc[wells].reset_index()
    columns = [column for column in features if is_disagreement_feature(column, "s128_")]

    control = pd.read_parquet(CONTROL_PATH, filters=[("well", "in", wells)])
    control["well"] = control["well"].astype(str)
    control = control.sort_values(["well", "row_id"], kind="stable")
    control["base_se"] = (control["ytrue"] - control["control_tvt"]) ** 2
    per = control.groupby("well", observed=True).agg(
        rows=("ytrue", "size"),
        base_sse=("base_se", "sum"),
        truth_mean=("ytrue", "mean"),
        control_mean=("control_tvt", "mean"),
        control_median=("control_tvt", "median"),
        control_first=("control_tvt", "first"),
        control_last=("control_tvt", "last"),
    ).reset_index()
    per["rmse"] = np.sqrt(per["base_sse"] / per["rows"])

    last_known = {}
    for well in wells:
        hw = pd.read_csv(ROOT / f"data/raw/train/{well}__horizontal_well.csv", usecols=["TVT_input"])
        values = pd.to_numeric(hw["TVT_input"], errors="coerce").dropna()
        last_known[well] = float(values.iloc[-1])
    per["last_known_tvt"] = per["well"].map(last_known)

    x = features[columns].to_numpy(dtype=float)
    y = (per.set_index("well").loc[features["well"], "rmse"].to_numpy() > 20.0).astype(int)
    scores = []
    for seed in range(2026072600, 2026072610):
        splitter = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
        oof = np.full(len(y), np.nan)
        for train_idx, valid_idx in splitter.split(x, y):
            model = make_pipeline(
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
            model.fit(x[train_idx], y[train_idx])
            oof[valid_idx] = model.predict_proba(x[valid_idx])[:, 1]
        scores.append(oof)
    mean_score = np.mean(np.stack(scores), axis=0)
    score_frame = pd.DataFrame({"well": features["well"], "score": mean_score, "disaster": y})
    score_frame = score_frame.merge(per, on="well", validate="one_to_one")
    score_frame = score_frame.sort_values(["score", "well"], ascending=[False, True], kind="stable").reset_index(drop=True)
    selected_wells = set(score_frame.head(24)["well"])

    # Every replacement value below is inference-time computable except the
    # explicitly named truth-mean oracle.
    cx_cols = ["control_mean", "control_median", "control_first", "control_last", "last_known_tvt"]
    cy = (per["truth_mean"] - per["control_mean"]).to_numpy(dtype=float)
    cx = per[cx_cols].to_numpy(dtype=float)
    learned = np.full(len(per), np.nan)
    splitter = KFold(n_splits=5, shuffle=True, random_state=2026072699)
    for train_idx, valid_idx in splitter.split(cx):
        model = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), Ridge(alpha=10.0))
        model.fit(cx[train_idx], cy[train_idx])
        learned[valid_idx] = per.iloc[valid_idx]["control_mean"].to_numpy() + model.predict(cx[valid_idx])
    per["learned_constant"] = learned

    lookup = per.set_index("well")
    for name, value_col in {
        "last_known_tvt_constant": "last_known_tvt",
        "public_prediction_mean_constant": "control_mean",
        "public_prediction_median_constant": "control_median",
        "cross_fitted_learned_constant": "learned_constant",
        "truth_mean_constant_ORACLE": "truth_mean",
    }.items():
        values = control["well"].map(lookup[value_col]).to_numpy(dtype=float)
        control[f"{name}_se"] = (control["ytrue"].to_numpy(dtype=float) - values) ** 2

    base_sse = float(control["base_se"].sum())
    rows = len(control)
    base_rmse = float(np.sqrt(base_sse / rows))
    disaster_wells = set(per.loc[per["rmse"] > 20.0, "well"])
    selected_rows = control["well"].isin(selected_wells)
    selected_true_positive_rows = selected_rows & control["well"].isin(disaster_wells)
    selected_false_positive_rows = selected_rows & ~control["well"].isin(disaster_wells)
    selected_base_sse = float(control.loc[selected_rows, "base_se"].sum())
    gains = {}
    for name in (
        "last_known_tvt_constant",
        "public_prediction_mean_constant",
        "public_prediction_median_constant",
        "cross_fitted_learned_constant",
        "truth_mean_constant_ORACLE",
    ):
        replacement_sse = float(control.loc[selected_rows, f"{name}_se"].sum())
        new_rmse = float(np.sqrt((base_sse - selected_base_sse + replacement_sse) / rows))
        tp_sse_improvement = float(
            control.loc[selected_true_positive_rows, "base_se"].sum()
            - control.loc[selected_true_positive_rows, f"{name}_se"].sum()
        )
        fp_sse_improvement = float(
            control.loc[selected_false_positive_rows, "base_se"].sum()
            - control.loc[selected_false_positive_rows, f"{name}_se"].sum()
        )
        gains[name] = {
            "rmse": new_rmse,
            "gain": base_rmse - new_rmse,
            "oracle": name.endswith("ORACLE"),
            "selected_true_positive_sse_improvement": tp_sse_improvement,
            "selected_false_positive_sse_improvement": fp_sse_improvement,
            "net_sse_improvement": tp_sse_improvement + fp_sse_improvement,
        }

    disaster_rows = control["well"].isin(disaster_wells)
    oracle_sse = float(control.loc[disaster_rows, "truth_mean_constant_ORACLE_se"].sum())
    perfect_rmse = float(np.sqrt((base_sse - float(control.loc[disaster_rows, "base_se"].sum()) + oracle_sse) / rows))
    result = {
        "scope": "arnav base+d proxy on authoritative dev593 only; not transferable to the 6.439/6.44 engine",
        "c_lockbox": "SEALED / not read / not scored",
        "base_rmse": base_rmse,
        "top_k": 24,
        "true_positives": int(score_frame.head(24)["disaster"].sum()),
        "precision": float(score_frame.head(24)["disaster"].mean()),
        "recall": float(score_frame.head(24)["disaster"].sum() / len(disaster_wells)),
        "selected_replacement_results": gains,
        "perfect_detection_truth_mean_oracle": {
            "disaster_wells": len(disaster_wells),
            "rmse": perfect_rmse,
            "gain": base_rmse - perfect_rmse,
        },
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "topk_gain.json").write_text(json.dumps(result, indent=2, sort_keys=True))
    score_frame.to_csv(OUT_DIR / "detector_scores_and_selection.csv", index=False)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
