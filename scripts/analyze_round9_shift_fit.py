"""Round 9 回分：三组 (a=0 / a=+1.0 / a=-0.55) 重新最小二乘拟合全局位移 b。

判据在 docs/13_state_of_play_2026-07-31.md §7 已冻结，本脚本只执行，不改判据：
  - 新 b < -0.35 且 SE 收窄            -> 剩余额度全部转 a = b_hat
  - 新 b in [-0.35, -0.15]             -> 维持 4:1 混合
  - 新 b > -0.15                       -> 全局位移线关闭
  - 过定残差显著非零                   -> 二次模型不成立，整条 LB 拟合线关闭

模型（对作用于 100% 提交行、单位 RMS 的扰动，恒等式）：
    MSE(a) = MSE0 - 2*a*b + a^2        =>   MSE(a) - a^2 = MSE0 - 2*a*b
"""

import numpy as np
from scipy import stats

# ---------------------------------------------------------------- 一手数据
# a=0: exact-BYOD control 家族，scriptVersionId 338352660 的独立 hidden rerun
CTRL_8 = [6.524, 6.446, 6.565, 6.577, 6.503, 6.472, 6.560, 6.454]  # 07-27..07-30
CTRL_R9 = 6.474                                                     # 55128083 (07-31)
CTRL_9 = CTRL_8 + [CTRL_R9]

P1 = [6.713, 6.632, 6.668]                       # a=+1.0  (07-30)
R9 = [6.480, 6.503, 6.538, 6.475]                # a=-0.55 (07-31 draws 1..4)


def wls_fit(groups):
    """groups: [(a, scores)] -> (MSE0, b, cov_unit, weighted_ssr, resid, sigma2_pooled)"""
    A, Y, W, sq_dev, df = [], [], [], 0.0, 0
    for a, s in groups:
        s = np.asarray(s, float)
        m = s ** 2
        A.append([1.0, -2.0 * a])
        Y.append(m.mean() - a * a)
        W.append(len(s))
        sq_dev += ((m - m.mean()) ** 2).sum()
        df += len(s) - 1
    A, Y, W = np.array(A), np.array(Y), np.array(W, float)
    sw = np.sqrt(W)
    theta, *_ = np.linalg.lstsq(A * sw[:, None], Y * sw, rcond=None)
    resid = Y - A @ theta
    wssr = float((W * resid ** 2).sum())
    xtx_inv = np.linalg.inv((A * W[:, None]).T @ A)
    return theta[0], theta[1], xtx_inv, wssr, resid, sq_dev / df


def report(tag, groups):
    MSE0, b, cov_unit, wssr, resid, s2_pool = wls_fit(groups)
    ctrl = np.asarray(groups[0][1], float)
    s2_ctrl = float(np.var(ctrl ** 2, ddof=1))

    print(f"\n{'=' * 72}\n{tag}\n{'=' * 72}")
    for (a, s), r in zip(groups, resid):
        s = np.asarray(s, float)
        print(f"  a={a:+.2f}  n={len(s)}  mean(RMSE)={s.mean():.6f}  "
              f"mean(RMSE^2)={np.mean(s**2):.6f}  resid={r:+.6f}")

    R0 = np.sqrt(MSE0)
    print(f"\n  MSE0     = {MSE0:.6f}   RMSE(a=0) = {R0:.6f}")
    print(f"  b_hat    = {b:+.6f}")
    for name, s2 in (("pooled  ", s2_pool), ("a=0 only", s2_ctrl)):
        se = np.sqrt(s2 * cov_unit[1, 1])
        print(f"  SE(b) [{name}] = {se:.6f}   -> {abs(b)/se:.2f} sigma   "
              f"(旧 SE 0.2330 -> {'收窄' if se < 0.2330 else '未收窄'})")

    # 过定检验：1 自由度
    for name, s2 in (("pooled  ", s2_pool), ("a=0 only", s2_ctrl)):
        chi2 = wssr / s2
        print(f"  过定残差 chi2 [{name}] = {chi2:.4f} (df=1)  p = "
              f"{stats.chi2.sf(chi2, 1):.4f}")

    # 最优点与当前载体的差
    gain_opt = b * b / (2 * R0)
    mse_055 = MSE0 - 2 * (-0.55) * b + 0.55 ** 2
    print(f"\n  最优 a* = {b:+.6f}   预期增益 = {gain_opt:+.6f} RMSE")
    print(f"  a=-0.55  预测 mu = {np.sqrt(mse_055):.6f}   "
          f"(最优点 {np.sqrt(MSE0 - b*b):.6f}, 差 {np.sqrt(mse_055) - np.sqrt(MSE0 - b*b):+.7f})")
    return MSE0, b, s2_pool


def arm_contrast(ctrl, arm, label):
    c, a = np.asarray(ctrl, float), np.asarray(arm, float)
    d = a.mean() - c.mean()
    sp = np.sqrt(((len(c) - 1) * c.var(ddof=1) + (len(a) - 1) * a.var(ddof=1))
                 / (len(c) + len(a) - 2))
    se = sp * np.sqrt(1 / len(c) + 1 / len(a))
    t = d / se
    print(f"\n  {label}: mean {a.mean():.6f} vs control {c.mean():.6f}  "
          f"delta = {d:+.6f} +/- {se:.6f}  ({abs(t):.2f} sigma, "
          f"p={stats.t.sf(abs(t), len(c)+len(a)-2)*2:.3f})")
    print(f"  arm sd = {a.std(ddof=1):.6f} (n={len(a)}), "
          f"control sd = {c.std(ddof=1):.6f} (n={len(c)}), pooled sd = {sp:.6f}")


def single_arm_b(ctrl, arm, a, s2, label):
    """单臂两点反演 b = (MSE0 + a^2 - MSE_a) / (2a)，与 WLS 独立报出用于交叉核对。"""
    m0 = np.mean(np.asarray(ctrl, float) ** 2)
    ma = np.mean(np.asarray(arm, float) ** 2)
    b = (m0 + a * a - ma) / (2 * a)
    se = np.sqrt(s2 / len(ctrl) + s2 / len(arm)) / (2 * abs(a))
    print(f"  {label}: b = {b:+.6f} +/- {se:.6f}")
    return b, se


def best_of_n(mu, sd, T, ns=(10, 15, 20, 25)):
    p = stats.norm.cdf((T - mu) / sd)
    return p, {n: 1 - (1 - p) ** n for n in ns}


if __name__ == "__main__":
    # 冻结脚本的原样形式（control n=8）
    report("A. 预注册原样：control n=8", [(0.0, CTRL_8), (1.0, P1), (-0.55, R9)])
    # 加入 07-31 的第 9 抽 control（它本身就是一个 a=0 样本）
    MSE0, b, s2 = report("B. 加入 07-31 control 第 9 抽：control n=9",
                         [(0.0, CTRL_9), (1.0, P1), (-0.55, R9)])

    print(f"\n{'=' * 72}\nB2. 单臂两点反演（交叉核对，非判据）\n{'=' * 72}")
    for ctrl, tag in ((CTRL_8, "ctrl n=8"), (CTRL_9, "ctrl n=9")):
        s2c = float(np.var(np.asarray(ctrl, float) ** 2, ddof=1))
        single_arm_b(ctrl, P1, 1.0, s2c, f"a=+1.0  vs {tag}")
        single_arm_b(ctrl, R9, -0.55, s2c, f"a=-0.55 vs {tag}")

    print(f"\n{'=' * 72}\nC. 臂间直接对比（描述性，不是判据）\n{'=' * 72}")
    arm_contrast(CTRL_9, R9, "a=-0.55 (n=4)")
    arm_contrast(CTRL_9, P1, "a=+1.0  (n=3)")

    print(f"\n{'=' * 72}\nD. 尾部：best-of-N\n{'=' * 72}")
    sd = float(np.std(CTRL_9, ddof=1))
    mu_fit = float(np.sqrt(MSE0 - 2 * (-0.55) * b + 0.3025))
    mu_obs = float(np.mean(R9))
    mu_ctl = float(np.mean(CTRL_9))
    print(f"  sd(control n=9) = {sd:.6f}")
    for T in (6.430, 6.3746):
        print(f"\n  T = {T}")
        for name, mu in (("control a=0    ", mu_ctl),
                         ("a=-0.55 观测   ", mu_obs),
                         ("a=-0.55 拟合   ", mu_fit)):
            p, tab = best_of_n(mu, sd, T)
            row = "  ".join(f"N={n}:{v*100:5.1f}%" for n, v in tab.items())
            print(f"    {name} mu={mu:.4f}  单抽 {p*100:5.2f}%   {row}")
