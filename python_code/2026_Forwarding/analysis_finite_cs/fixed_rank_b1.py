"""Finite Content Store at R_D = T_D with ONE probe per minislot (B = 1), as in the paper and
ndnSIM (probeBudget = radioCap = 1). Each minislot the router probes the single waiting item of
largest index rho_c b beta_c (T - t) >= lam (b = belief, 1 for a producer known awake); the
probe succeeds w.p. b beta_c (p2p link, loss 1 - beta_c).

Same per-item states as fixed_rank.py (E, P_m, R, F, Q x blocked), but all items are stepped
together in time, because who gets the minislot depends on the others:

    grant of item c in a state of index v at t = prod_{j != c} (1 - W_j(> v, t)),

W_j(> v, t) the probability that item j waits at t in an eligible state of larger index (ties
to the lower item number, as sim.py's argmax). This treats the items as independent given the
time; it is exact for N = 1 and when the radio is never shared. Blocking G_c(t) is the
Poisson-binomial tail over the first-fetch CDFs F_j(t), computed in the same forward pass.
"""
from __future__ import annotations

import numpy as np

from fixed_rank import beliefs


def model(d, beta, rho, nu, T, K, lam, alpha):
    d, beta, rho, nu = map(np.asarray, (d, beta, rho, nu))
    N = len(d)
    p = beliefs(d, beta, T)
    M = T + 2
    order = np.argsort(-(rho / beta ** alpha), kind="stable")
    E = np.zeros((N, 2)); E[:, 0] = 1
    Pm = np.zeros((N, 2, M)); Pc = np.zeros((N, 2, M))
    R = np.zeros(N); Fm = np.zeros(N); Qm = np.zeros(N); Qc = np.zeros(N)
    got = np.zeros(N)                    # first-fetch CDF F_c(t)
    Gprev = np.zeros(N) if K > 0 else np.ones(N)
    out = {k: np.zeros(N) for k in ("served", "hits", "rtof", "rtof_hits", "probes")}
    fetch_t = np.zeros(T)
    idsP = np.repeat(np.arange(N), M); idsQ = np.arange(N)
    for t in range(T):
        res = T - t
        # arrivals
        out["hits"] += R * rho; out["served"] += R * rho; out["rtof"] += R * rho * res
        out["rtof_hits"] += R * rho * res
        Pc += Pm * rho[:, None, None]
        Pm[:, :, 0] += E * nu[:, None]; Pc[:, :, 0] += E * rho[:, None]
        E = E * (1 - nu[:, None])
        Qc += Qm * rho
        Qm += Fm * nu; Qc += Fm * rho; Fm = Fm * (1 - nu)
        # eligible states and their index
        vP = rho[:, None] * p * beta[:, None] * res              # (N, M)
        vQ = rho * beta * res
        okP = vP >= lam; okQ = vQ >= lam
        wP = np.where(okP, Pm.sum(axis=1), 0.0)                  # mass waiting, by m
        wQ = np.where(okQ, Qm, 0.0)
        # grant: one radio to the largest index; ties to the lower item number
        v = np.concatenate([vP.ravel(), vQ]); w = np.concatenate([wP.ravel(), wQ])
        ids = np.concatenate([idsP, idsQ])
        srt = np.lexsort((ids, -v))
        cum = np.zeros(N)                # W_j(> current) so far
        logS = 0.0
        grant = np.zeros(len(v))
        i = 0
        L = len(srt)
        while i < L:                     # equal (v, id) entries share the same grant
            j = i
            while j + 1 < L and v[srt[j + 1]] == v[srt[i]] and ids[srt[j + 1]] == ids[srt[i]]:
                j += 1
            blk = srt[i:j + 1]; c = ids[srt[i]]
            own = np.log1p(-min(cum[c], 1 - 1e-15))
            grant[blk] = np.exp(logS - own)
            add = w[blk].sum()
            if add > 0:
                newc = min(cum[c] + add, 1 - 1e-15)
                logS += np.log1p(-newc) - own
                cum[c] = newc
            i = j + 1
        gP = grant[:N * M].reshape(N, M)[:, None, :]; gQ = grant[N * M:]
        # probes
        ps = (p * beta[:, None])[:, None, :]
        okP3 = okP[:, None, :]
        out["probes"] += (np.where(okP3, Pm * gP, 0)).sum(axis=(1, 2)) + wQ * gQ
        sm = np.where(okP3, Pm * gP * ps, 0); sc = np.where(okP3, Pc * gP * ps, 0)
        out["served"] += sc.sum(axis=(1, 2)); out["rtof"] += sc.sum(axis=(1, 2)) * res
        fm = np.where(okP3, Pm * gP - sm, 0); fc = np.where(okP3, Pc * gP - sc, 0)
        Pm = np.where(okP3, Pm * (1 - gP), Pm); Pc = np.where(okP3, Pc * (1 - gP), Pc)
        Pm[:, :, 1:] += fm[:, :, :-1]; Pc[:, :, 1:] += fc[:, :, :-1]
        qs = wQ * gQ * beta; qcs = np.where(okQ, Qc * gQ * beta, 0)
        out["served"] += qcs; out["rtof"] += qcs * res
        fetch_t[t] = sc.sum() + qcs.sum()
        Qm = Qm - qs; Qc = Qc - qcs
        succ0, succ1 = sm[:, 0].sum(axis=1), sm[:, 1].sum(axis=1)
        got = got + succ0 + succ1
        # blocking at t from F_j(t)
        if K <= 0:
            G = np.ones(N)
        else:
            G = np.zeros(N); dist = np.zeros(K + 1); dist[0] = 1
            for c in order:
                G[c] = dist[K]; f = got[c]
                new = dist * (1 - f); new[1:] += dist[:-1] * f; new[K] += dist[K] * f
                dist = new
        with np.errstate(divide="ignore", invalid="ignore"):
            ht = np.where(Gprev < 1, (G - Gprev) / (1 - Gprev), 1.0)
        if t == 0 and K <= 0:
            ht = np.ones(N)
        Gprev = G
        def move(x):
            y = x.copy(); mv = x[:, 0] * ht.reshape((-1,) + (1,) * (x.ndim - 2))
            y[:, 0] -= mv; y[:, 1] += mv; return y
        E = move(E); Pm = move(Pm); Pc = move(Pc)
        newF = qs + succ0 * ht + succ1 + R * ht
        R = R * (1 - ht) + succ0 * (1 - ht)
        Fm = Fm + newF
    issued = (T * rho).sum()
    tot = {k: v.sum() for k, v in out.items()}
    return dict(SAT=tot["served"] / issued, HR=tot["hits"] / issued, J=tot["rtof"] / issued,
                probes=tot["probes"], tot=tot, fetch_t=fetch_t)
