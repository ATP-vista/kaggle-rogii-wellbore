from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from global_u_align import predict_well_global_u
from validate_global_u_align import load_lockbox, select_development_files


def _synthetic_well(*, late_shift: float = 0.0) -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray]:
    rng = np.random.default_rng(7)
    md = np.arange(0.0, 801.0)
    z = 1000.0 + 0.015 * md
    true_u = 1100.0 + 0.018 * md + 1.8 * np.sin(md / 120.0)
    true_tvt = true_u - z
    tw_tvt = np.arange(40.0, 180.01, 0.25)
    # A non-periodic reference makes the synthetic inverse identifiable.
    tw_gr = (
        65.0
        + 0.18 * (tw_tvt - 100.0)
        + 18.0 * np.exp(-0.5 * ((tw_tvt - 88.0) / 4.5) ** 2)
        - 14.0 * np.exp(-0.5 * ((tw_tvt - 128.0) / 6.0) ** 2)
        + 5.0 * np.sin(tw_tvt / 13.0)
    )
    gr = np.interp(true_tvt, tw_tvt, tw_gr) + rng.normal(0.0, 0.4, len(md))
    if late_shift:
        late = md >= 650
        gr[late] = np.interp(
            true_tvt[late] + late_shift, tw_tvt, tw_gr
        ) + rng.normal(0.0, 0.4, late.sum())
    tvt_input = true_tvt.copy()
    tvt_input[md > 300] = np.nan
    hw = pd.DataFrame(
        {
            "MD": md,
            "X": md,
            "Y": np.zeros_like(md),
            "Z": z,
            "GR": gr,
            "TVT_input": tvt_input,
        }
    )
    tw = pd.DataFrame({"TVT": tw_tvt, "GR": tw_gr})
    return hw, tw, true_tvt


def test_synthetic_anchor_band_and_outputs() -> None:
    hw, tw, truth = _synthetic_well()
    result = predict_well_global_u(
        hw,
        tw,
        grid_res=0.5,
        knot_spacing=20.0,
        point_beta=1.0,
        acceleration_sigma=0.025,
        posterior_temperature=0.05,
    )
    known = np.isfinite(hw["TVT_input"])
    hidden = ~known
    ps = int(np.flatnonzero(known)[-1])
    tvt_ps = float(hw.loc[ps, "TVT_input"])

    assert not result.fallback_used
    np.testing.assert_allclose(result.posterior_mean[known], truth[known])
    assert np.max(np.abs(result.posterior_mean[hidden] - tvt_ps)) <= 60.0 + 1e-9
    assert result.ps_index == ps
    assert np.isfinite(result.posterior_mean).all()
    assert np.isfinite(result.map_path).all()
    assert np.isfinite(result.second_path).all()
    assert result.second_path_cost >= result.best_path_cost
    assert 0.5 <= result.mode_weight <= 1.0
    assert result.mode_distance >= 0.0
    carry_rmse = float(np.sqrt(np.mean((truth[hidden] - truth[ps]) ** 2)))
    model_rmse = float(np.sqrt(np.mean((truth[hidden] - result.posterior_mean[hidden]) ** 2)))
    assert model_rmse < carry_rmse


def test_future_observation_changes_earlier_posterior() -> None:
    hw_base, tw, _ = _synthetic_well()
    hw_changed, _, _ = _synthetic_well(late_shift=12.0)
    base = predict_well_global_u(hw_base, tw, knot_spacing=20.0)
    changed = predict_well_global_u(hw_changed, tw, knot_spacing=20.0)
    early_hidden = (hw_base["MD"].to_numpy() > 300) & (
        hw_base["MD"].to_numpy() < 600
    )
    # A causal filter cannot react before the modified observations begin.
    assert np.max(
        np.abs(base.posterior_mean[early_hidden] - changed.posterior_mean[early_hidden])
    ) > 1e-5


def test_span_over_60_is_rejected_and_hooks_default_off() -> None:
    hw, tw, _ = _synthetic_well()
    with pytest.raises(ValueError, match="60"):
        predict_well_global_u(hw, tw, half_span=60.5)

    calls = 0

    def hook(context):
        nonlocal calls
        calls += 1
        return np.zeros(len(context.u_grid))

    predict_well_global_u(hw, tw)
    assert calls == 0
    predict_well_global_u(hw, tw, observation_hooks=[hook])
    assert calls > 0


def test_lockbox_manifest_and_selection_are_disjoint() -> None:
    payload = json.loads(
        (ROOT / "data" / "processed" / "C_LOCKBOX_DO_NOT_PEEK.json").read_text()
    )
    lockbox = load_lockbox()
    assert payload["status"] == "sealed"
    assert len(lockbox) == 180
    selected = select_development_files(8, 20260725, lockbox=lockbox)
    selected_wells = {Path(path).name.split("__", maxsplit=1)[0] for path in selected}
    assert selected_wells.isdisjoint(lockbox)
