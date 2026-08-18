"""Round 10 回分：S1 的 g 判定 + 四组联合重拟合 (MSE0, b, g)。

判据在 docs/HANDOFF_codex_round9_2026-07-31.md §3 与 round10 §3.3 已冻结：
  - |g| < 0.6                 -> 该形状关闭，不调 c、不换 K、不试变体
  - g <= -0.6 或 g >= 0.6     -> 把 c* = g 并入当前最优配置
  - 08-03 之后不开第三、第四个形状

恒等式（u 在 kernel 内归一到 mean=0 / 单位 RMS，作用于 100% 提交行）：
    MSE(a, c) = MSE0 - 2ab - 2cg + a^2 + c^2      交叉项 2ac*mean(u) = 0
参照臂用 a=-0.55 的实测均方（不是拟合值，不是 a=0）。
"""

import numpy as np
from scipy import stats

# ------------------------------------------------------------------ 一手数据
CTRL = [6.524, 6.446, 6.565, 6.577, 6.503, 6.472, 6.560, 6.454, 6.474]   # a=0,   n=9
P1 = [6.713, 6.632, 6.668]                                               # a=+1,  n=3
SHIFT = [6.480, 6.503, 6.538, 6.475,                                     # 07-31 draws 1-4
         6.537, 6.437]                                                   # 08-01 开采 2 抽
S1 = [6.569, 6.551, 6.563]                                               # a=-0.55, c=+1

C_PROBE = 1.0
RMS_U_RAW_VISIBLE = 0.28873634044603474   # 可见 3 井样例；隐藏侧运行时重算

msq = lambda x: float(np.mean(np.asarray(x, float) ** 2))
ssd = lambda x: float(((np.asarray(x, float) ** 2 - msq(x)) ** 2).sum())


def pooled_sigma_m2(groups):
    return sum(ssd(g) for g in groups) / sum(len(g) - 1 for g in groups)


def main():
    s2 = pooled_sigma_m2([CTRL, P1, SHIFT, S1])
    M_ref, M_probe = msq(SHIFT), msq(S1)

    print("=" * 74, "\n1. 一手回分（08-01 五抽）\n" + "=" * 74)
    print(f"  S1 探测 (a=-0.55, c=+1): {S1}  mean={np.mean(S1):.6f}  mean^2={M_probe:.6f}")
    print(f"  a=-0.55 开采 2 抽      : {SHIFT[4:]}  -> 臂扩到 n={len(SHIFT)}")
    print(f"  a=-0.55 臂 n={len(SHIFT)}: mean={np.mean(SHIFT):.6f}  sd={np.std(SHIFT, ddof=1):.6f}"
          f"  mean^2={M_ref:.6f}")
    print(f"  sigma_M^2 pooled = {s2:.6f} (df={sum(len(g)-1 for g in (CTRL,P1,SHIFT,S1))})")

    # ------------------------------------------------------------ 2. g 判定
    print("\n" + "=" * 74, "\n2. S1 的 g（冻结判据）\n" + "=" * 74)
    g = (M_ref + C_PROBE ** 2 - M_probe) / (2 * C_PROBE)
    se_g = np.sqrt(s2 / len(S1) + s2 / len(SHIFT)) / (2 * abs(C_PROBE))
    print(f"  g = (M(-0.55) + c^2 - M_probe) / 2c = ({M_ref:.6f} + 1 - {M_probe:.6f}) / 2")
    print(f"    = {g:+.6f}  +/- {se_g:.6f}      ({abs(g)/se_g:.2f} sigma from 0)")
    print(f"  95% CI = [{g-1.96*se_g:+.4f}, {g+1.96*se_g:+.4f}]   门槛 |g| >= 0.6")
    hi = abs(g) + 1.96 * se_g
    print(f"  |g| 的 97.5% 上界 = {hi:.4f}  ->  "
          f"{'门槛落在 CI 内，不能排除' if hi >= 0.6 else '门槛被 CI 排除'}")
    print(f"\n  判定: |g| = {abs(g):.4f} {'<' if abs(g) < 0.6 else '>='} 0.6  ->  "
          f"{'S1 关闭' if abs(g) < 0.6 else 'S1 并入'}")
    R = np.sqrt(M_ref)
    print(f"  若强行取 c* = g，增益 = g^2/(2R) = {g*g/(2*R):+.6f} RMSE（可忽略）")
    print(f"  物理量纲：c=1 相当于沿隐藏段端到端摆幅 1/rms(u_raw) = "
          f"{1/RMS_U_RAW_VISIBLE:.3f} ft（可见样例标定）")
    print(f"           故 c*=g 相当于总摆幅 {g/RMS_U_RAW_VISIBLE:.3f} ft，对 RMSE {R:.2f} ft 而言是噪声")
    print(f"  探测代价核对：预测 M_probe - M_ref = 1 - 2g = {1-2*g:.6f}，"
          f"实测 {M_probe - M_ref:.6f}")

    # -------------------------------------------------- 3. 四组联合重拟合
    print("\n" + "=" * 74, "\n3. 四组联合拟合 (MSE0, b, g)，过定 1 个自由度\n" + "=" * 74)
    G = [(0.0, 0.0, CTRL), (1.0, 0.0, P1), (-0.55, 0.0, SHIFT), (-0.55, 1.0, S1)]
    A = np.array([[1.0, -2 * a, -2 * c] for a, c, _ in G])
    Y = np.array([msq(s) - a * a - c * c for a, c, s in G])
    W = np.array([len(s) for _, _, s in G], float)
    theta, *_ = np.linalg.lstsq(A * np.sqrt(W)[:, None], Y * np.sqrt(W), rcond=None)
    MSE0, b, gj = theta
    resid = Y - A @ theta
    wssr = float((W * resid ** 2).sum())
    cov = np.linalg.inv((A * W[:, None]).T @ A) * s2
    for (a, c, s), r in zip(G, resid):
        print(f"  a={a:+.2f} c={c:+.2f}  n={len(s):>1}  mean(RMSE)={np.mean(s):.6f}  resid={r:+.6f}")
    print(f"\n  MSE0 = {MSE0:.6f}   RMSE(a=0,c=0) = {np.sqrt(MSE0):.6f}")
    print(f"  b    = {b:+.6f} +/- {np.sqrt(cov[1,1]):.6f}   ({abs(b)/np.sqrt(cov[1,1]):.2f} sigma)")
    print(f"  g    = {gj:+.6f} +/- {np.sqrt(cov[2,2]):.6f}   ({abs(gj)/np.sqrt(cov[2,2]):.2f} sigma)")
    chi2 = wssr / s2
    print(f"  过定检验 chi2(1) = {chi2:.4f}   p = {stats.chi2.sf(chi2,1):.4f}  "
          f"-> {'二次模型未被证伪' if stats.chi2.sf(chi2,1) > 0.05 else '二次模型被证伪'}")
    print(f"  最优 a* = {b:+.4f}（当前载体 -0.55，预期差 "
          f"{np.sqrt(MSE0-2*(-0.55)*b+0.3025)-np.sqrt(MSE0-b*b):+.7f} RMSE）")

    # ---------------------------------------------------------- 4. 臂间对比
    print("\n" + "=" * 74, "\n4. 臂间对比（描述性）\n" + "=" * 74)
    c_, a_ = np.array(CTRL), np.array(SHIFT)
    sp = np.sqrt(((len(c_)-1)*c_.var(ddof=1) + (len(a_)-1)*a_.var(ddof=1)) / (len(c_)+len(a_)-2))
    se = sp * np.sqrt(1/len(c_) + 1/len(a_))
    d = a_.mean() - c_.mean()
    print(f"  a=-0.55 (n={len(a_)}) vs control (n={len(c_)}): delta = {d:+.6f} +/- {se:.6f}"
          f"  ({abs(d)/se:.2f} sigma, p={stats.t.sf(abs(d)/se, len(c_)+len(a_)-2)*2:.3f})")
    print(f"  pooled sd = {sp:.6f}   arm sd = {a_.std(ddof=1):.6f}   control sd = {c_.std(ddof=1):.6f}")

    # ------------------------------------------------------------ 5. 尾部
    print("\n" + "=" * 74, "\n5. 剩余 20 抽的尾部（08-02..08-05）\n" + "=" * 74)
    T = 6.374849                      # Codex 08-01 01:18Z 32 点线性外推
    mu_obs, mu_fit = float(a_.mean()), float(np.sqrt(MSE0 - 2*(-0.55)*b + 0.3025))
    print(f"  T = {T} (08-01 01:18Z 外推)   当前最好 6.437")
    for sd_name, sd in (("arm sd  ", a_.std(ddof=1)), ("pooled  ", sp), ("ctrl sd ", c_.std(ddof=1))):
        for mu_name, mu in (("mu 实测 6.4950", mu_obs), (f"mu 拟合 {mu_fit:.4f}", mu_fit)):
            p = stats.norm.cdf((T - mu) / sd)
            row = "  ".join(f"N={n}:{(1-(1-p)**n)*100:5.1f}%" for n in (17, 20))
            print(f"    sd={sd:.4f} [{sd_name}] {mu_name}  单抽 {p*100:5.2f}%   {row}")
    print("\n  (N=20 为纯开采；N=17 为先花 3 抽做 S2 探测)")


if __name__ == "__main__":
    main()
