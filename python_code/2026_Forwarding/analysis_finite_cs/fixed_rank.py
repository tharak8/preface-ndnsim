"""Exact per-period model of a finite Content Store under LU / CALU when R_D = T_D.

Every copy in the store was published at the start of the same period, so all copies have the
same residual R_D - t and LU / CALU reduce to a fixed ranking by w_c = rho_c / beta_c^alpha
(alpha = 0 LU, 1 CALU; p^_i = 1 since no copy outlives its period). The store at minislot t then
holds the K best-ranked items among those fetched so far in the period, so item c is blocked
(refused, or evicted) once K higher-ranked items have been fetched. Under the relaxed radio
(each item its own probe, Proposition 5) and independent per-item arrivals Bin(C, gamma q_c),
first-fetch times are independent across items, and

    G_c(t) = Pr(at least K higher-ranked items fetched by the end of minislot t)

is a Poisson-binomial tail. The blocking indicator is a monotone 0->1 process, hence Markov,
and a per-item forward recursion over (state, blocked) is exact. States: E (never asked),
P_m (entry waiting, m silent probes), R (resident), F (fetched, not resident, no entry),
Q (asked again after F; producer known awake, a probe succeeds w.p. beta). In a minislot,
arrivals come first (hits for R), then the probe, then the store update. Toy check:
Explanation/toy-example/toy3.py and check3.py (equal to a brute-force joint chain, exact fractions).

model(d, beta, rho, nu, T, K, lam, alpha) -> per-item and total SAT, HR, J, probes per period.
"""
from __future__ import annotations

import numpy as np


def beliefs(d, beta, T):
    p = np.empty((len(d), T + 2))
    p[:, 0] = d
    for m in range(T + 1):
        p[:, m + 1] = p[:, m] * (1 - beta) / (p[:, m] * (1 - beta) + 1 - p[:, m])
    return p


def first_fetch_cdf(d, beta, rho, nu, T, lam, grant=None):
    """F[c, t] = Pr(c first fetched by the end of minislot t) (Case 1 recursion, mass only).
    grant[c, t]: probability that c's probe gets the radio at t (1 = relaxed radio)."""
    N = len(d)
    grant = np.ones((N, T)) if grant is None else grant
    p = beliefs(d, beta, T)
    E = np.ones(N)
    P = np.zeros((N, T + 2))           # mass waiting with m silent probes
    F = np.zeros((N, T))
    got = np.zeros(N)
    for t in range(T):
        P[:, 0] += E * nu
        E = E * (1 - nu)
        probe = rho[:, None] * p * beta[:, None] * (T - t) >= lam
        g = grant[:, t][:, None]
        succ = np.where(probe, P * g * p * beta[:, None], 0.0)
        got += succ.sum(axis=1)
        fail = np.where(probe, P * g - succ, 0.0)
        P = np.where(probe, P * (1 - g), P)
        P[:, 1:] += fail[:, :-1]
        F[:, t] = got
    return F


def blocking(F, order, K):
    """G[c, t] = Pr(at least K items ranked above c fetched by t). order: best first."""
    N, T = F.shape
    G = np.zeros((N, T))
    if K <= 0:
        return np.ones((N, T))
    dist = np.zeros((T, K + 1))        # count among items processed so far, capped at K
    dist[:, 0] = 1.0
    for c in order:
        G[c] = dist[:, K]
        f = F[c][:, None]
        new = dist * (1 - f)
        new[:, 1:] += dist[:, :-1] * f
        new[:, K] += dist[:, K] * F[c]  # capped: stays at K
        dist = new
    return G


def model(d, beta, rho, nu, T, K, lam, alpha, per_item=False):
    """Relaxed radio: every waiting item is probed on its own and succeeds w.p. b * beta_c
    (b the belief that the producer is awake), as in the toy and Proposition 5."""
    d, beta, rho, nu = map(np.asarray, (d, beta, rho, nu))
    return _model(d, beta, rho, nu, T, K, lam, alpha, None, per_item)


def _model(d, beta, rho, nu, T, K, lam, alpha, grant, per_item):
    N = len(d)
    grant = np.ones((N, T)) if grant is None else grant
    ask = np.zeros((N, T))
    F = first_fetch_cdf(d, beta, rho, nu, T, lam, grant)
    order = np.argsort(-(rho / beta ** alpha), kind="stable")
    G = blocking(F, order, K)
    Gprev = np.concatenate([np.zeros((N, 1)), G[:, :-1]], axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        h = np.where(Gprev < 1, (G - Gprev) / (1 - Gprev), 1.0)
    p = beliefs(d, beta, T)
    M = T + 2
    # mass / count arrays, index [item, blocked]
    E = np.zeros((N, 2)); E[:, 0] = 1
    Pm = np.zeros((N, 2, M)); Pc = np.zeros((N, 2, M))
    R = np.zeros(N)                     # resident implies unblocked
    Fm = np.zeros(N)                    # F and Q imply blocked
    Qm = np.zeros(N); Qc = np.zeros(N)
    out = {k: np.zeros(N) for k in ("served", "hits", "rtof", "probes")}
    for t in range(T):
        res = T - t
        # arrivals
        out["hits"] += R * rho; out["served"] += R * rho; out["rtof"] += R * rho * res
        Pc += Pm * rho[:, None, None]
        Pm[:, :, 0] += E * nu[:, None]; Pc[:, :, 0] += E * rho[:, None]
        E = E * (1 - nu[:, None])
        Qc += Qm * rho
        Qm += Fm * nu; Qc += Fm * rho; Fm = Fm * (1 - nu)
        # probes
        probe = (rho[:, None] * p * beta[:, None] * res >= lam)[:, None, :]
        ps = (p * beta[:, None])[:, None, :]
        g = grant[:, t]; g3 = g[:, None, None]
        ask[:, t] = np.where(probe, Pm, 0).sum(axis=(1, 2))
        out["probes"] += ask[:, t] * g
        sm = np.where(probe, Pm * g3 * ps, 0); sc = np.where(probe, Pc * g3 * ps, 0)
        out["served"] += sc.sum(axis=(1, 2)); out["rtof"] += sc.sum(axis=(1, 2)) * res
        fm = np.where(probe, Pm * g3 - sm, 0); fc = np.where(probe, Pc * g3 - sc, 0)
        Pm = np.where(probe, Pm * (1 - g3), Pm); Pc = np.where(probe, Pc * (1 - g3), Pc)
        Pm[:, :, 1:] += fm[:, :, :-1]; Pc[:, :, 1:] += fc[:, :, :-1]
        okQ = rho * beta * res >= lam
        ask[:, t] += np.where(okQ, Qm, 0)
        out["probes"] += np.where(okQ, Qm, 0) * g
        qs = np.where(okQ, Qm * g * beta, 0); qcs = np.where(okQ, Qc * g * beta, 0)
        out["served"] += qcs; out["rtof"] += qcs * res
        Qm = Qm - qs; Qc = Qc - qcs
        newF = qs                                   # re-fetch while blocked: refused again
        succ0, succ1 = sm[:, 0].sum(axis=1), sm[:, 1].sum(axis=1)
        # blocking update: unblocked -> blocked w.p. h[:, t]
        ht = h[:, t]
        def move(x):                                # x[:, 0] unblocked, x[:, 1] blocked
            y = x.copy()
            moved = x[:, 0] * (ht.reshape((-1,) + (1,) * (x.ndim - 2)))
            y[:, 0] -= moved; y[:, 1] += moved
            return y
        E = move(E); Pm = move(Pm); Pc = move(Pc)
        newR = succ0 * (1 - ht)
        newF = newF + succ0 * ht + succ1 + R * ht
        R = R * (1 - ht) + newR
        Fm = Fm + newF
    issued = T * rho
    tot = {k: v.sum() for k, v in out.items()}
    res = dict(SAT=tot["served"] / issued.sum(), HR=tot["hits"] / issued.sum(),
               J=tot["rtof"] / issued.sum(), probes=tot["probes"], F=F, G=G, ask=ask)
    if per_item:
        res["item"] = out
    return res
