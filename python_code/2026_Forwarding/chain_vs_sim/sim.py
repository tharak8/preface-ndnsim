"""Monte Carlo simulation of the system model (independent of the chain).

Every period: each producer is awake with probability w_n for the whole period;
each of K consumers requests item c w.p. gamma*q_c per minislot; a probe to n is
answered iff n is awake and the link (prob ell_n) delivers. The router keeps a
Bayesian belief, probes by eq. (6) after the minislot's arrivals, caches by CALU. Served requests earn T_D - t.
"""
import numpy as np


def simulate(S, periods, seed):
    rng = np.random.default_rng(seed)
    N, K, T = S.N, S.K, S.T_D
    P = periods
    awake = rng.random((P, N)) < S.w
    b = np.tile(S.w, (P, 1))
    pit = np.zeros((P, N), int)
    cs = np.zeros((P, N), bool)
    rows = np.arange(P)
    cat_p = np.append(S.gamma * S.q, 1 - S.gamma)
    tot = dict(req=0, served=0, hits=0, fresh=0.0, probes=0)
    for t in range(T):
        # arrivals first
        A = rng.multinomial(K, cat_p, size=P)[:, :N]
        tot["req"] += A.sum()
        h = (A * cs).sum(1)
        tot["hits"] += h.sum(); tot["served"] += h.sum(); tot["fresh"] += h.sum() * (T - t)
        pit += A * ~cs
        # then the action, eq. (6), from the state that holds them
        D = S.d * b * S.ell * (T - t) - S.lam
        D = np.where(cs | (pit < 1), -np.inf, D)
        a = np.argmax(D, axis=1)
        probe = D[rows, a] >= 0
        # probe outcome
        tot["probes"] += probe.sum()
        ok = probe & awake[rows, a] & (rng.random(P) < S.ell[a])
        fail = probe & ~ok
        r = rows[ok]; n = a[ok]
        sv = pit[r, n]
        tot["served"] += sv.sum(); tot["fresh"] += sv.sum() * (T - t)
        pit[r, n] = 0
        b[r, n] = 1.0
        rf = rows[fail]; nf = a[fail]
        x = b[rf, nf] * (1 - S.ell[nf])
        b[rf, nf] = x / (x + 1 - b[rf, nf])      # eq. (5)
        # CALU admission
        if S.cap > 0:
            for rr, nn in zip(r, n):
                if cs[rr].sum() < S.cap:
                    cs[rr, nn] = True
                else:
                    cached = np.flatnonzero(cs[rr])
                    v = cached[np.argmin(S.U[cached])]
                    if S.U[nn] > S.U[v]:
                        cs[rr, v] = False; cs[rr, nn] = True
    req = P * T * S.d.sum()      # same normalizer as eqs. (15)-(17)
    return dict(E=tot["probes"] / (P * T), SAT=tot["served"] / req, HR=tot["hits"] / req,
                J=tot["fresh"] / req, req_realized=tot["req"] / req)
