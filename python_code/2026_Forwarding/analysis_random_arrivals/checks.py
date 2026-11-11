"""Aggregate checks of the re-derived analysis at the nominal world.

1. old fixed-M formula vs the exact per-period sums, same model and lambda;
2. PreFACE credit rho(T-t), FRESH credit (T-t) and the exact value v(s,t), at matched energy;
3. closed-loop (PIT-count-aware) DP vs the count-oblivious threshold, for the cached items.
"""
import numpy as np
from scipy.stats import binom
from model import SimConfig, make_world, belief_seq, v_exact, item_exact

cfg = SimConfig(N=50, C=200, GAMMA=0.05, S=0.8, T_D=40, C_ENERGY=1.0, B=1.0, LAM=3.3142,
                C_H=10, T_SLOTS=20_000)
w = make_world(cfg, np.random.default_rng(0))
T = cfg.T_D
order = np.argsort(-w.RHO)
H = set(order[: cfg.C_H].tolist())
gp = cfg.GAMMA * w.p_pop
M_C = w.RHO / (1 - (1 - gp) ** cfg.C)


def credits(kind, c):
    rho, m = w.RHO[c], M_C[c]
    if kind == "preface":
        return lambda s, t: rho * (T - t)
    if kind == "fresh":
        return lambda s, t: (T - t)
    if kind == "exact":
        return lambda s, t: v_exact(s, t, T, rho, m)
    raise ValueError(kind)


def totals(kind, lam):
    tot = dict(served=0.0, hits=0.0, fresh=0.0, probes=0.0)
    for c in range(cfg.N):
        cr = credits(kind, c)
        # confirmed-phase credit for uncached items: what one re-fetch serves now
        cc = cr if kind != "exact" else (lambda s, t, c=c: (M_C[c] + w.RHO[c] * (t - s)) * (T - t))
        o = item_exact(w.D_TRUE[c], w.N_LINK[c], T, w.RHO[c], M_C[c], lam, c in H, cr, cc)
        for k in tot:
            tot[k] += o[k]
    issued = w.RHO.sum() * T
    return dict(SAT=tot["served"] / issued, HR=tot["hits"] / issued,
                J=tot["fresh"] / issued, E=tot["probes"] / T)


def at_energy(kind, E_target, lo=1e-3, hi=1e4):
    for _ in range(50):
        mid = np.sqrt(lo * hi)
        if totals(kind, mid)["E"] > E_target:
            lo = mid
        else:
            hi = mid
    return hi, totals(kind, hi)


def old_formula(lam):
    """The current draft's Prop. V.1: M_c from t = m (start of period), s_c = P_s."""
    sat = hit = 0.0
    for c in range(cfg.N):
        b = belief_seq(w.D_TRUE[c], w.N_LINK[c], T + 1)
        M = 0
        while M < T and w.RHO[c] * b[M] * w.N_LINK[c] * (T - M) >= lam:
            M += 1
        ps = w.D_TRUE[c] * (1 - (1 - w.N_LINK[c]) ** M)
        bc = max(w.RHO[c] * T / M_C[c], 1.0)
        sat += w.RHO[c] * ps
        hit += w.RHO[c] * (ps * max(1 - 1 / bc, 0) if c in H else 0)
    return sat / w.RHO.sum(), hit / w.RHO.sum()


print("== 1. old fixed-M formula vs exact, same lambda ==")
for lam in (1.0, 2.0, 3.3142, 6.0):
    ex = totals("preface", lam)
    o_sat, o_hr = old_formula(lam)
    print(f"lam={lam:7.4f}  exact SAT={ex['SAT']:.4f} HR={ex['HR']:.4f}  old SAT={o_sat:.4f} HR={o_hr:.4f}"
          f"  E={ex['E']:.3f}")

print("\n== 2. credits at matched energy (relaxed radio) ==")
for E in (0.1, 0.2, 0.4):
    for kind in ("fresh", "preface", "exact"):
        lam, r = at_energy(kind, E)
        print(f"E*={E}  {kind:8s} lam={lam:9.4f}  SAT={r['SAT']:.4f} HR={r['HR']:.4f} J={r['J']:.3f} E={r['E']:.3f}")

print("\n== 3. PIT-count-aware DP vs count-oblivious optimum, cached items (exact credit) ==")
lam, _ = at_energy("exact", 0.4)
QMAX = 400
for c in sorted(H, key=lambda c: -w.RHO[c]):
    d, n, rho, m = w.D_TRUE[c], w.N_LINK[c], w.RHO[c], M_C[c]
    q = rho / m
    pa = binom.pmf(np.arange(cfg.C + 1), cfg.C, gp[c]); pa = pa[pa > 1e-14]
    b = belief_seq(d, n, T + 1)
    obl = dp = 0.0
    for s in range(T):
        ps = q * (1 - q) ** s
        # count-oblivious optimum: Theorem (iii)
        # F_j = P(first j probes fail)
        val = 0.0
        for j in range(T - s):
            h = b[j] * n * v_exact(s, s + j, T, rho, m) - lam
            if h < 0:
                break
            val += (1 - d + d * (1 - n) ** j) * h
        obl += ps * val
        # closed loop: W(t, Q) = max(0, p (Q(T-t) + rho S(t)) - lam + (1-p) E W(t+1, Q+A))
        Wn = np.zeros(QMAX + 1)
        Q = np.arange(QMAX + 1)
        for t in range(T - 1, s - 1, -1):
            p = b[t - s] * n
            r = T - t
            EW = np.zeros(QMAX + 1)
            for a, pr in enumerate(pa):
                EW += pr * Wn[np.minimum(Q + a, QMAX)]
            Wn = np.maximum(0.0, p * (Q * r + rho * r * (r - 1) / 2) - lam + (1 - p) * EW)
        a1 = np.arange(len(pa)); pa1 = pa.copy(); pa1[0] = 0; pa1 /= pa1.sum()
        dp += ps * float(np.sum(pa1 * Wn[np.minimum(a1, QMAX)]))
    print(f"c={c:2d} rho={rho:.3f} d={d:.2f} n={n:.2f}  oblivious={obl:9.3f}  count-aware={dp:9.3f}"
          f"  gain={100 * (dp / obl - 1) if obl > 0 else 0:.3f}%")
