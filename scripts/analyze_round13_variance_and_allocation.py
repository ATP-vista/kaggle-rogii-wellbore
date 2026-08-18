#!/usr/bin/env python3
"""Round 13 score readout: update arm variance and plan the final five draws.

This script is analysis only. It does not access Kaggle, submit, inspect quota,
or modify final slots.
"""

from __future__ import annotations

import numpy as np
from scipy import stats


CONTROL_PRIOR = np.array(
    [6.524, 6.446, 6.565, 6.577, 6.503, 6.472, 6.560, 6.454, 6.474],
    dtype=float,
)
SHIFT_PRIOR = np.array(
    [
        6.480,
        6.503,
        6.538,
        6.475,
        6.537,
        6.437,
        6.519,
        6.504,
        6.484,
        6.470,
        6.491,
        6.499,
        6.476,
    ],
    dtype=float,
)
ROUND13_CONTROL = np.array([6.447, 6.518], dtype=float)
ROUND13_SHIFT = np.array([6.570, 6.463, 6.510], dtype=float)

CONTROL = np.concatenate([CONTROL_PRIOR, ROUND13_CONTROL])
SHIFT = np.concatenate([SHIFT_PRIOR, ROUND13_SHIFT])
SLOT_A = 6.437
SLOT_B = 6.446
CURRENT_BRONZE = 6.407
PRIOR_FORECAST = 6.3998


def pooled_sd(left: np.ndarray, right: np.ndarray) -> float:
    numerator = (len(left) - 1) * left.var(ddof=1)
    numerator += (len(right) - 1) * right.var(ddof=1)
    return float(np.sqrt(numerator / (len(left) + len(right) - 2)))


def p_any(mu: float, sd: float, threshold: float, draws: int) -> float:
    per_draw = stats.norm.cdf((threshold - mu) / sd)
    return float(1.0 - (1.0 - per_draw) ** draws)


def mixed_probability(
    threshold: float,
    control_draws: int,
    control_sd: float,
    shift_sd: float,
) -> float:
    shift_draws = 5 - control_draws
    p_control = stats.norm.cdf((threshold - CONTROL.mean()) / control_sd)
    p_shift = stats.norm.cdf((threshold - SHIFT.mean()) / shift_sd)
    return float(
        1.0
        - (1.0 - p_control) ** control_draws
        * (1.0 - p_shift) ** shift_draws
    )


def main() -> None:
    control_sd = float(CONTROL.std(ddof=1))
    shift_sd = float(SHIFT.std(ddof=1))
    common_sd = pooled_sd(CONTROL, SHIFT)
    variance_ratio = float(CONTROL.var(ddof=1) / SHIFT.var(ddof=1))
    df_control = len(CONTROL) - 1
    df_shift = len(SHIFT) - 1
    variance_p = float(
        2.0
        * min(
            stats.f.sf(variance_ratio, df_control, df_shift),
            stats.f.cdf(variance_ratio, df_control, df_shift),
        )
    )
    variance_ci = (
        variance_ratio / stats.f.ppf(0.975, df_control, df_shift),
        variance_ratio / stats.f.ppf(0.025, df_control, df_shift),
    )

    print("ROUND13_ARM_UPDATE")
    print(
        f"control n={len(CONTROL)} mean={CONTROL.mean():.6f} "
        f"sd={control_sd:.6f}"
    )
    print(
        f"shift   n={len(SHIFT)} mean={SHIFT.mean():.6f} "
        f"sd={shift_sd:.6f}"
    )
    print(
        f"mean_control_minus_shift={CONTROL.mean() - SHIFT.mean():+.6f} "
        f"pooled_sd={common_sd:.6f}"
    )
    print(
        f"variance_ratio={variance_ratio:.6f} "
        f"F_df=({df_control},{df_shift}) two_sided_p={variance_p:.6f} "
        f"ratio_95pct_CI=[{variance_ci[0]:.6f},{variance_ci[1]:.6f}]"
    )

    print("\nROUND13_SLOT_CHECK")
    print(
        f"shift_best={ROUND13_SHIFT.min():.3f} slot_A={SLOT_A:.3f} "
        f"replace={ROUND13_SHIFT.min() < SLOT_A}"
    )
    print(
        f"control_best={ROUND13_CONTROL.min():.3f} slot_B={SLOT_B:.3f} "
        f"replace={ROUND13_CONTROL.min() < SLOT_B}"
    )

    print("\nFINAL_FIVE_SLOT_IMPROVEMENT")
    scenarios = {
        "empirical_separate_sd": (control_sd, shift_sd),
        "equal_pooled_sd": (common_sd, common_sd),
    }
    for name, (sd_control, sd_shift) in scenarios.items():
        improve_b = p_any(CONTROL.mean(), sd_control, SLOT_B, 5)
        improve_a = p_any(SHIFT.mean(), sd_shift, SLOT_A, 5)
        print(
            f"{name} five_control_improve_B={improve_b:.6f} "
            f"five_shift_improve_A={improve_a:.6f}"
        )
        assert improve_b > improve_a

    print("\nFINAL_FIVE_BRONZE_PROBABILITIES")
    for threshold in (CURRENT_BRONZE, PRIOR_FORECAST):
        empirical = np.array(
            [
                mixed_probability(threshold, k, control_sd, shift_sd)
                for k in range(6)
            ]
        )
        equal = np.array(
            [
                mixed_probability(threshold, k, common_sd, common_sd)
                for k in range(6)
            ]
        )
        print(f"threshold={threshold:.4f}")
        for q in (0.20, 0.35, 0.50, 0.65):
            weighted = q * empirical + (1.0 - q) * equal
            best_k = int(weighted.argmax())
            print(
                f"  q={q:.2f} p_by_control_count="
                + "/".join(f"{100.0 * item:.3f}%" for item in weighted)
                + f" best_control_count={best_k}"
            )
            assert best_k == 5

    print("\nROUND13_ALLOCATION_DECISION=PLAN_5_CONTROL_IF_SEPARATELY_AUTHORIZED")
    print("ROUND13_ANALYSIS_ACCEPTANCE=PASS")


if __name__ == "__main__":
    main()
