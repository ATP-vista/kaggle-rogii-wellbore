"""Leakage-safe visible-prefix selector for Gate 3.

The selector simulates the hidden interval at several cut points inside the
inference-visible ``TVT_input`` prefix.  It compares a residual-GBM trajectory
against a projected-PF trajectory on those pseudo-hidden rows and returns a
guarded PF blend weight for the real hidden interval.

No training-only horizontal-well column is accepted by this module.  In
particular, the real hidden ``TVT`` target is never an input to selection.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Mapping, Sequence

import numpy as np
import pandas as pd


SELECTOR_HW_COLUMNS = ("MD", "X", "Y", "Z", "GR", "TVT_input")
FORBIDDEN_SELECTOR_COLUMNS = {
    "TVT",
    "ANCC",
    "ASTNU",
    "ASTNL",
    "EGFDU",
    "EGFDL",
    "BUDA",
    "Geology",
    "truth",
    "target",
}


@dataclass(frozen=True)
class VisiblePrefixCut:
    """One pseudo-hidden suffix of the visible prefix, in row positions."""

    fraction: float
    cutoff_position: int
    holdout_positions: tuple[int, ...]


@dataclass(frozen=True)
class PrefixCutStats:
    """Per-cut sufficient statistics for ``GBM + weight * (PF - GBM)``."""

    fraction: float
    rows: int
    quad_a: float
    quad_b: float
    quad_c: float

    def rmse(self, pf_weight: float) -> float:
        weight = float(np.clip(pf_weight, 0.0, 1.0))
        sse = self.quad_c - 2.0 * weight * self.quad_b + weight**2 * self.quad_a
        return float(np.sqrt(max(sse, 0.0) / max(self.rows, 1)))


@dataclass(frozen=True)
class PrefixReport:
    """Aggregated visible-prefix evidence used by a deployment policy."""

    cuts: int
    rows: int
    best_pf_weight: float
    best_score: float
    gbm_score: float
    gain: float
    rank_margin: float
    consistency: float
    cut_weight_std: float


@dataclass(frozen=True)
class SelectorPolicy:
    """A bounded rule that converts prefix evidence to a real-interval weight."""

    name: str
    shrink: float
    min_gain: float = 0.0
    min_consistency: float = 0.0
    max_best_score: float = float("inf")
    max_pf_weight: float = 1.0


def assert_selector_inputs(hw: pd.DataFrame) -> None:
    """Reject training-only data before any selector computation."""
    columns = set(hw.columns)
    missing = set(SELECTOR_HW_COLUMNS) - columns
    forbidden = columns & FORBIDDEN_SELECTOR_COLUMNS
    if missing:
        raise ValueError(f"selector input missing columns: {sorted(missing)}")
    if forbidden:
        raise ValueError(f"selector input contains forbidden columns: {sorted(forbidden)}")


def visible_prefix_cuts(
    hw: pd.DataFrame,
    *,
    fractions: Sequence[float] = (0.50, 0.65, 0.75),
    min_known_rows: int = 140,
    min_anchor_rows: int = 50,
    min_holdout_rows: int = 35,
) -> list[VisiblePrefixCut]:
    """Return deterministic pseudo-hidden cuts inside the contiguous prefix."""
    assert_selector_inputs(hw)
    tvt_input = pd.to_numeric(hw["TVT_input"], errors="coerce").to_numpy(dtype=float)
    known = np.isfinite(tvt_input)
    hidden_positions = np.flatnonzero(~known)
    first_hidden = int(hidden_positions[0]) if len(hidden_positions) else len(hw)
    prefix_positions = np.flatnonzero(known & (np.arange(len(hw)) < first_hidden))
    if len(prefix_positions) < min_known_rows:
        return []

    cuts: list[VisiblePrefixCut] = []
    seen_cutoffs: set[int] = set()
    for fraction in fractions:
        if not 0.0 < float(fraction) < 1.0:
            raise ValueError(f"cut fraction must be inside (0, 1): {fraction}")
        cut_count = int(round(len(prefix_positions) * float(fraction)))
        cut_count = max(int(min_anchor_rows), cut_count)
        cut_count = min(cut_count, len(prefix_positions) - int(min_holdout_rows))
        if cut_count <= 0 or cut_count >= len(prefix_positions):
            continue
        cutoff = int(prefix_positions[cut_count - 1])
        if cutoff in seen_cutoffs:
            continue
        holdout = tuple(int(position) for position in prefix_positions[cut_count:])
        if len(holdout) < min_holdout_rows:
            continue
        cuts.append(
            VisiblePrefixCut(
                fraction=float(fraction),
                cutoff_position=cutoff,
                holdout_positions=holdout,
            )
        )
        seen_cutoffs.add(cutoff)
    return cuts


def mask_after_cut(hw: pd.DataFrame, cut: VisiblePrefixCut) -> pd.DataFrame:
    """Mask ``TVT_input`` after a cut without mutating the caller's frame."""
    assert_selector_inputs(hw)
    if not 0 <= cut.cutoff_position < len(hw):
        raise ValueError("cutoff position is outside the horizontal-well frame")
    masked = hw.loc[:, SELECTOR_HW_COLUMNS].copy(deep=True)
    column_position = masked.columns.get_loc("TVT_input")
    masked.iloc[cut.cutoff_position + 1 :, column_position] = np.nan
    return masked


def prefix_cut_stats(
    truth: Sequence[float],
    gbm_prediction: Sequence[float],
    pf_prediction: Sequence[float],
    *,
    fraction: float,
) -> PrefixCutStats:
    """Build exact quadratic loss statistics for one pseudo-hidden cut."""
    truth_array = np.asarray(truth, dtype=float)
    gbm_array = np.asarray(gbm_prediction, dtype=float)
    pf_array = np.asarray(pf_prediction, dtype=float)
    if not (len(truth_array) == len(gbm_array) == len(pf_array)):
        raise ValueError("truth and candidate predictions must have equal lengths")
    if len(truth_array) == 0:
        raise ValueError("prefix cut contains no scoring rows")
    if not (
        np.isfinite(truth_array).all()
        and np.isfinite(gbm_array).all()
        and np.isfinite(pf_array).all()
    ):
        raise ValueError("prefix cut contains non-finite truth or predictions")
    difference = pf_array - gbm_array
    gbm_error = truth_array - gbm_array
    return PrefixCutStats(
        fraction=float(fraction),
        rows=len(truth_array),
        quad_a=float(np.sum(difference**2)),
        quad_b=float(np.sum(difference * gbm_error)),
        quad_c=float(np.sum(gbm_error**2)),
    )


def aggregate_prefix_report(
    cut_stats: Sequence[PrefixCutStats],
    *,
    candidate_weights: Sequence[float] = (0.0, 0.25, 0.50, 0.75, 1.0),
    variability_penalty: float = 0.10,
    consistency_margin: float = 0.25,
) -> PrefixReport:
    """Aggregate multiple cuts without using the real hidden target."""
    if not cut_stats:
        raise ValueError("at least one prefix cut is required")
    weights = sorted({float(np.clip(weight, 0.0, 1.0)) for weight in candidate_weights})
    if 0.0 not in weights:
        weights.insert(0, 0.0)

    per_weight: dict[float, np.ndarray] = {
        weight: np.asarray([stats.rmse(weight) for stats in cut_stats], dtype=float)
        for weight in weights
    }
    aggregate_scores = {
        weight: float(np.median(scores) + variability_penalty * np.std(scores))
        for weight, scores in per_weight.items()
    }
    ordered = sorted((score, weight) for weight, score in aggregate_scores.items())
    best_score, best_weight = ordered[0]
    second_score = ordered[1][0] if len(ordered) > 1 else best_score
    gbm_score = aggregate_scores[0.0]
    gbm_cut_scores = per_weight[0.0]
    best_cut_scores = per_weight[best_weight]
    consistency = float(
        np.mean(best_cut_scores <= gbm_cut_scores - float(consistency_margin))
    )

    cut_optimal_weights = []
    for stats in cut_stats:
        if stats.quad_a <= 1e-12:
            cut_optimal_weights.append(0.0)
        else:
            cut_optimal_weights.append(
                float(np.clip(stats.quad_b / stats.quad_a, 0.0, 1.0))
            )
    return PrefixReport(
        cuts=len(cut_stats),
        rows=int(sum(stats.rows for stats in cut_stats)),
        best_pf_weight=float(best_weight),
        best_score=float(best_score),
        gbm_score=float(gbm_score),
        gain=float(gbm_score - best_score),
        rank_margin=float(second_score - best_score),
        consistency=consistency,
        cut_weight_std=float(np.std(cut_optimal_weights)),
    )


def select_pf_weight(report: PrefixReport, policy: SelectorPolicy) -> float:
    """Apply a preselected guard policy; return zero when evidence is weak."""
    if (
        report.gain < policy.min_gain
        or report.consistency < policy.min_consistency
        or report.best_score > policy.max_best_score
    ):
        return 0.0
    weight = float(policy.shrink) * report.best_pf_weight
    return float(np.clip(weight, 0.0, policy.max_pf_weight))


def report_to_dict(report: PrefixReport) -> Mapping[str, float | int]:
    """Stable serialization helper for validation and notebook audit logs."""
    return asdict(report)


__all__ = [
    "FORBIDDEN_SELECTOR_COLUMNS",
    "PrefixCutStats",
    "PrefixReport",
    "SELECTOR_HW_COLUMNS",
    "SelectorPolicy",
    "VisiblePrefixCut",
    "aggregate_prefix_report",
    "assert_selector_inputs",
    "mask_after_cut",
    "prefix_cut_stats",
    "report_to_dict",
    "select_pf_weight",
    "visible_prefix_cuts",
]
