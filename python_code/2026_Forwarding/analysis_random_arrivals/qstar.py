"""Count-aware (random-arrival) DP: threshold Q*(s,t) structure for cached items."""
import numpy as np
from scipy.stats import binom
from model import SimConfig, make_world, belief_seq
cfg = SimConfig(N=50, C=200, GAMMA=0.05, S=0.8, T_D=40, C_ENERGY=1.0, B=1.0, LAM=3.3142, C_H=10, T_SLOTS=20_000)
w = make_world(cfg, np.random.default_rng(0)); T = cfg.T_D; gp = cfg.GAMMA * w.p_pop
order = np.argsort(-w.RHO); lam = 75.6147; QMAX = 400
viol_q = viol_t = 0
for c in order[:10]:
    d, n, rho = w.D_TRUE[c], w.N_LINK[c], w.RHO[c]
    pa = binom.pmf(np.arange(cfg.C + 1), cfg.C, gp[c]); pa = pa[pa > 1e-14]
    b = belief_seq(d, n, T + 1); Q = np.arange(QMAX + 1)
    for s in (0, 10, 20):
        Wn = np.zeros(QMAX + 1); qs = {}
        for t in range(T - 1, s - 1, -1):
            p = b[t - s] * n; r = T - t
            EW = sum(pr * Wn[np.minimum(Q + a, QMAX)] for a, pr in enumerate(pa))
            cont = p * (Q * r + rho * r * (r - 1) / 2) - lam + (1 - p) * EW
            probe = cont > 0
            if np.any(np.diff(probe.astype(int)) < 0): viol_q += 1
            qs[t] = int(np.argmax(probe)) if probe.any() else None
            Wn = np.maximum(0.0, cont)
        seq = [qs[t] for t in range(s, min(s + 8, T))]
        fin = [x for x in seq if x is not None]
        if any(b2 < a2 for a2, b2 in zip(fin, fin[1:])): viol_t += 1
        if c in order[[0, 4, 9]]:
            print(f"c={c} rho={rho:.2f} s={s}: Q*(t) for t=s..s+7 ->", seq)
print("Q-monotonicity violations:", viol_q, " t-monotonicity violations:", viol_t)
