"""Round 12 回分：位移臂方差异常检验 + 08-04/08-05 最后 10 抽的配置分析。

背景：Round 9 §7 的冻结分支「b < -0.35 ⇒ 剩余额度全部转 a=b_hat」是**按 μ 优化**的，
隐含假设两臂的抽样 sd 相同。08-03 后位移臂 n=13，实测 sd 明显低于 control。
在尾部（距目标 2–3σ）时 **σ 的影响远大于 μ**，故该假设值得检验。

本脚本只给数与判据，不改任何已冻结的判据本身。
"""

import numpy as np
from scipy import stats

CTRL = [6.524, 6.446, 6.565, 6.577, 6.503, 6.472, 6.560, 6.454, 6.474]          # n=9
SHIFT = [6.480, 6.503, 6.538, 6.475, 6.537, 6.437, 6.519, 6.504,                 # 07-31..08-02
         6.484, 6.470, 6.491, 6.499, 6.476]                                      # 08-03  -> n=13
SLOT_A, SLOT_B = 6.437, 6.446
N_LEFT = 10                       # 08-04 (5) + 08-05 (5)


def arms():
    c, a = np.array(CTRL), np.array(SHIFT)
    sp = np.sqrt(((len(c)-1)*c.var(ddof=1) + (len(a)-1)*a.var(ddof=1)) / (len(c)+len(a)-2))
    return c, a, float(sp)


def variance_test(c, a):
    F = c.var(ddof=1) / a.var(ddof=1)
    dfc, dfa = len(c)-1, len(a)-1
    p = 2*min(stats.f.sf(F, dfc, dfa), stats.f.cdf(F, dfc, dfa))
    # sd 自身的相对不确定度
    rel = lambda n: 1/np.sqrt(2*(n-1))
    print(f"  control sd = {c.std(ddof=1):.6f}  (±{rel(len(c))*100:.0f}% rel SE, n={len(c)})")
    print(f"  shift   sd = {a.std(ddof=1):.6f}  (±{rel(len(a))*100:.0f}% rel SE, n={len(a)})")
    print(f"  F = {F:.2f} (df {dfc},{dfa})   双侧 p = {p:.4f}")
    print(f"  -> 证据强度：{'边缘显著，不足以当成已确证' if p > 0.01 else '强'}")
    return F, p


def p_best(mu, sd, T, n):
    return 1 - (1 - stats.norm.cdf((T - mu) / sd)) ** n


def allocation(c, a, sp, T):
    """两种情景下三种配置的 P(至少一抽 < T)。"""
    mc, ma = c.mean(), a.mean()
    scen = {"方差差异为真": (c.std(ddof=1), a.std(ddof=1)),
            "两臂同方差":   (sp, sp)}
    print(f"\n  目标 T = {T}")
    rows = {}
    for name, (sc, sa) in scen.items():
        allshift = p_best(ma, sa, T, N_LEFT)
        allctrl = p_best(mc, sc, T, N_LEFT)
        split = 1 - (1-stats.norm.cdf((T-ma)/sa))**5 * (1-stats.norm.cdf((T-mc)/sc))**5
        rows[name] = (allshift, allctrl, split)
        print(f"    [{name}]  10 抽全位移 {allshift*100:5.1f}%   "
              f"10 抽全 control {allctrl*100:5.1f}%   5/5 分配 {split*100:5.1f}%")
    print("\n  按「方差差异为真」的先验概率 q 加权：")
    for q in (0.2, 0.35, 0.5, 0.65):
        v = {k: q*rows["方差差异为真"][i] + (1-q)*rows["两臂同方差"][i]
             for i, k in enumerate(("全位移", "全control", "5/5"))}
        best = max(v, key=v.get)
        print(f"    q={q:.2f}:  全位移 {v['全位移']*100:5.1f}%   "
              f"全control {v['全control']*100:5.1f}%   5/5 {v['5/5']*100:5.1f}%   -> 最优 {best}")


def slot_improvement(c, a, sp):
    """两槽各自被改善的概率——这一条不依赖方差之争。"""
    print("\n  槽位改善概率（Kaggle 对两槽取更好者，故两槽都值得改善）：")
    for label, arm, sd_arm, thr, n in (
            ("槽 A 6.437 <- 位移抽", a, a.std(ddof=1), SLOT_A, 5),
            ("槽 A 6.437 <- 位移抽", a, sp, SLOT_A, 5),
            ("槽 B 6.446 <- control 抽", c, c.std(ddof=1), SLOT_B, 5),
            ("槽 B 6.446 <- control 抽", c, sp, SLOT_B, 5)):
        q = stats.norm.cdf((thr - arm.mean()) / sd_arm)
        print(f"    {label:<26} sd={sd_arm:.4f}  单抽 {q*100:5.2f}%   5 抽 {(1-(1-q)**5)*100:5.1f}%")
    print("    🔴 全位移方案下，槽 B 的 6.446 没有任何改善路径（不再抽 control）。")


if __name__ == "__main__":
    c, a, sp = arms()
    print("=" * 74, "\n1. 两臂分布\n" + "=" * 74)
    print(f"  control n={len(c):>2}  mean={c.mean():.6f}  sd={c.std(ddof=1):.6f}")
    print(f"  shift   n={len(a):>2}  mean={a.mean():.6f}  sd={a.std(ddof=1):.6f}   pooled sd={sp:.6f}")
    print(f"  mu 差 = {c.mean()-a.mean():+.6f}（位移臂更优）")
    print(f"  当前槽 A 的 6.437 = 位移臂均值下方 {(a.mean()-6.437)/a.std(ddof=1):.2f} 个臂 sd")

    print("\n" + "=" * 74, "\n2. 方差是否真的不同\n" + "=" * 74)
    variance_test(c, a)
    print("\n  为什么这件事重要：尾部 z=(mu-T)/sigma，我们距目标 2–3σ。")
    for T in (6.412,):
        print(f"    T={T}: control z={(c.mean()-T)/c.std(ddof=1):.3f}   "
              f"shift z={(a.mean()-T)/a.std(ddof=1):.3f}  "
              f"-> sigma 的影响压倒 mu 的 {c.mean()-a.mean():.4f} 优势")

    print("\n" + "=" * 74, "\n3. 最后 10 抽的配置\n" + "=" * 74)
    for T in (6.412, 6.3998):
        allocation(c, a, sp, T)
    slot_improvement(c, a, sp)

    print("\n" + "=" * 74, "\n4. 08-04 若 5/5 分配，08-05 决策时的分辨力\n" + "=" * 74)
    for nc, na in ((9, 13), (14, 18)):
        # 在真实比为 F0 时，F 检验达到 p<0.05 的功效
        F0 = (c.std(ddof=1)/a.std(ddof=1))**2
        crit = stats.f.ppf(0.975, nc-1, na-1)
        power = stats.f.sf(crit/F0, nc-1, na-1)
        print(f"    n_ctrl={nc}, n_shift={na}: 若真实方差比 = {F0:.2f}，"
              f"双侧 0.05 检出功效 ≈ {power*100:.0f}%")
