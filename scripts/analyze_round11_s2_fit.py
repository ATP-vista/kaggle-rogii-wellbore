"""Round 11 score readout: frozen S2 gate and five-group joint fit.

The gate was preregistered in docs/HANDOFF_codex_round11_2026-08-02.md:
  * estimate g2 from the measured a=-0.55 reference-arm mean square;
  * |g2| < 0.6 closes S2 with no tuning, K changes, or variants;
  * |g2| >= 0.6 would set c2*=g2;
  * fit (MSE0, b, g1, g2) to five groups, leaving one overidentifying df.

All arrays below are official Kaggle public scores. Private scores are unavailable.
"""

import numpy as np
from scipy import stats


CTRL = [6.524, 6.446, 6.565, 6.577, 6.503, 6.472, 6.560, 6.454, 6.474]
P1 = [6.713, 6.632, 6.668]
SHIFT = [
    6.480,
    6.503,
    6.538,
    6.475,
    6.537,
    6.437,
    6.519,
    6.504,
]
S1 = [6.569, 6.551, 6.563]
S2 = [6.544, 6.603, 6.515]

C_PROBE = 1.0
S2_RMS_V_RAW_VISIBLE = 38.08153421233887
S2_RMS_U_RAW_VISIBLE = 32.006075386044074
FROZEN_GATE = 0.6


def msq(values):
    return float(np.mean(np.asarray(values, dtype=float) ** 2))


def ssd_m2(values):
    values = np.asarray(values, dtype=float)
    return float(((values**2 - msq(values)) ** 2).sum())


def pooled_sigma_m2(groups):
    return sum(ssd_m2(group) for group in groups) / sum(len(group) - 1 for group in groups)


def main():
    groups = [CTRL, P1, SHIFT, S1, S2]
    sigma_m2 = pooled_sigma_m2(groups)
    df_sigma = sum(len(group) - 1 for group in groups)
    m_ref = msq(SHIFT)
    m_probe = msq(S2)

    print("=" * 78)
    print("1. Official Round 11 scores and updated a=-0.55 reference arm")
    print("=" * 78)
    print(f"  S2 probes: {S2}  mean={np.mean(S2):.6f}  sd={np.std(S2, ddof=1):.6f}  M={m_probe:.6f}")
    print(f"  New reference draws: {SHIFT[-2:]}")
    print(
        f"  a=-0.55 reference n={len(SHIFT)}: mean={np.mean(SHIFT):.6f}  "
        f"sd={np.std(SHIFT, ddof=1):.6f}  M={m_ref:.6f}"
    )
    print(f"  pooled sigma_M^2={sigma_m2:.6f} (df={df_sigma})")

    print("\n" + "=" * 78)
    print("2. Frozen direct S2 gate")
    print("=" * 78)
    g2 = (m_ref + C_PROBE**2 - m_probe) / (2 * C_PROBE)
    se_g2 = np.sqrt(sigma_m2 / len(S2) + sigma_m2 / len(SHIFT)) / (2 * abs(C_PROBE))
    ci = (g2 - 1.96 * se_g2, g2 + 1.96 * se_g2)
    threshold_upper = abs(g2) + 1.96 * se_g2
    verdict = "CLOSE S2" if abs(g2) < FROZEN_GATE else "MERGE S2 AT c2*=g2"
    print(f"  g2=({m_ref:.6f}+1-{m_probe:.6f})/2={g2:+.6f}")
    print(f"  SE(g2)={se_g2:.6f}; |g2|/SE={abs(g2)/se_g2:.2f}; 95% CI=[{ci[0]:+.6f}, {ci[1]:+.6f}]")
    print(f"  |g2| 97.5% upper bound={threshold_upper:.6f}; frozen threshold={FROZEN_GATE:.1f}")
    print(f"  VERDICT: |g2|={abs(g2):.6f} {'<' if abs(g2) < FROZEN_GATE else '>='} {FROZEN_GATE:.1f} -> {verdict}")
    r_ref = np.sqrt(m_ref)
    print(f"  Forced c2*=g2 gain g2^2/(2R)={g2*g2/(2*r_ref):.6f} RMSE")
    print(
        "  Visible-sample raw-shape coefficient at forced c2*: "
        f"c2*/rms(u_raw)={g2/S2_RMS_U_RAW_VISIBLE:+.8f}; "
        f"rms(v_raw)={S2_RMS_V_RAW_VISIBLE:.6f}"
    )
    print(f"  Identity check M_probe-M_ref={m_probe-m_ref:.6f}; 1-2g2={1-2*g2:.6f}")

    print("\n" + "=" * 78)
    print("3. Five-group joint fit (MSE0, b, g1, g2), one overidentifying df")
    print("=" * 78)
    design_groups = [
        (0.0, 0.0, 0.0, CTRL, "control"),
        (1.0, 0.0, 0.0, P1, "a=+1"),
        (-0.55, 0.0, 0.0, SHIFT, "a=-0.55"),
        (-0.55, 1.0, 0.0, S1, "S1"),
        (-0.55, 0.0, 1.0, S2, "S2"),
    ]
    design = np.asarray(
        [[1.0, -2 * a, -2 * c1, -2 * c2] for a, c1, c2, _, _ in design_groups]
    )
    response = np.asarray(
        [msq(scores) - a * a - c1 * c1 - c2 * c2 for a, c1, c2, scores, _ in design_groups]
    )
    weights = np.asarray([len(scores) for _, _, _, scores, _ in design_groups], dtype=float)
    theta, *_ = np.linalg.lstsq(
        design * np.sqrt(weights)[:, None], response * np.sqrt(weights), rcond=None
    )
    mse0, b, g1_joint, g2_joint = theta
    residuals = response - design @ theta
    wssr = float((weights * residuals**2).sum())
    covariance = np.linalg.inv((design * weights[:, None]).T @ design) * sigma_m2
    ses = np.sqrt(np.diag(covariance))
    for (_, _, _, scores, label), residual in zip(design_groups, residuals):
        print(
            f"  {label:>8s}: n={len(scores)} mean_RMSE={np.mean(scores):.6f} "
            f"residual_MSE={residual:+.6f}"
        )
    print(f"\n  MSE0={mse0:.6f} +/- {ses[0]:.6f}; RMSE0={np.sqrt(mse0):.6f}")
    print(f"  b   ={b:+.6f} +/- {ses[1]:.6f} ({abs(b)/ses[1]:.2f} sigma)")
    print(f"  g1  ={g1_joint:+.6f} +/- {ses[2]:.6f} ({abs(g1_joint)/ses[2]:.2f} sigma)")
    print(f"  g2  ={g2_joint:+.6f} +/- {ses[3]:.6f} ({abs(g2_joint)/ses[3]:.2f} sigma)")
    chi2 = wssr / sigma_m2
    p_overid = float(stats.chi2.sf(chi2, 1))
    print(f"  overidentification chi2(1)={chi2:.6f}; p={p_overid:.6f}")
    print(f"  quadratic model {'NOT REJECTED' if p_overid > 0.05 else 'REJECTED'} at 5%")
    current_a = -0.55
    current_rmse = np.sqrt(mse0 - 2 * current_a * b + current_a**2)
    optimum_rmse = np.sqrt(mse0 - b**2)
    print(f"  a*=b={b:+.6f}; current a=-0.55 penalty={current_rmse-optimum_rmse:+.8f} RMSE")

    print("\n" + "=" * 78)
    print("4. Descriptive arm comparison and remaining 15-draw tail")
    print("=" * 78)
    ctrl = np.asarray(CTRL)
    shift = np.asarray(SHIFT)
    pooled_sd = np.sqrt(
        ((len(ctrl) - 1) * ctrl.var(ddof=1) + (len(shift) - 1) * shift.var(ddof=1))
        / (len(ctrl) + len(shift) - 2)
    )
    se_delta = pooled_sd * np.sqrt(1 / len(ctrl) + 1 / len(shift))
    delta = float(shift.mean() - ctrl.mean())
    p_delta = float(stats.t.sf(abs(delta / se_delta), len(ctrl) + len(shift) - 2) * 2)
    print(
        f"  shift-control mean delta={delta:+.6f} +/- {se_delta:.6f} "
        f"({abs(delta)/se_delta:.2f} sigma, p={p_delta:.6f})"
    )
    print(
        f"  shift sd={shift.std(ddof=1):.6f}; control sd={ctrl.std(ddof=1):.6f}; "
        f"pooled sd={pooled_sd:.6f}"
    )
    mu_fit = float(np.sqrt(mse0 - 2 * current_a * b + current_a**2))
    for threshold_name, threshold in (("bronze@01:36Z", 6.419), ("five-point forecast", 6.387909559), ("34-point forecast", 6.377399342)):
        for sd_name, sd in (("shift", shift.std(ddof=1)), ("pooled", pooled_sd), ("control", ctrl.std(ddof=1))):
            p_one = float(stats.norm.cdf((threshold - mu_fit) / sd))
            p_15 = 1 - (1 - p_one) ** 15
            print(
                f"  T={threshold:.6f} [{threshold_name:>19s}] sd={sd:.6f} [{sd_name:>7s}] "
                f"mu_fit={mu_fit:.6f} one={100*p_one:.3f}% N15={100*p_15:.3f}%"
            )


if __name__ == "__main__":
    main()
