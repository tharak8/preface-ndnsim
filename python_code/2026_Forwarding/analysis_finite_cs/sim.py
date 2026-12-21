"""Monte Carlo of the paper's model with a finite Content Store, R_D = T_D, many periods at once.

Consumers are simulated directly: in each minislot each of C consumers asks w.p. gamma, for item
c w.p. q_c (multinomial, so items compete for a consumer's request). Producers are awake for the
whole period w.p. d_c; a probe is answered w.p. beta_c if awake. The router probes waiting items
whose index rho_c b beta_c (T - t) passes lam (b = belief, 1 once the producer answered this
period): radio='relaxed' probes all of them, radio='one' only the largest index. In a minislot
arrivals come first (hits for resident items), then probes, then the store keeps the K best of
{resident} U {fetched now} by rho_c (R_D - t) / beta_c^alpha, which at R_D = T_D is a fixed ranking
by rho_c / beta_c^alpha. Everything is dropped at the end of the period (copies expire, PIT
cleared), so periods are independent.
"""
from __future__ import annotations

import numpy as np

from fixed_rank import beliefs


def simulate(d, beta, q, C, gamma, T, K, lam, alpha, radio="relaxed", periods=200_000,
             batch=20_000, seed=1):
    d, beta, q = map(np.asarray, (d, beta, q))
    N = len(d)
    rho = C * gamma * q
    p = beliefs(d, beta, T)
    score = rho / beta ** alpha
    rng = np.random.default_rng(seed)
    pv = np.append(gamma * q, 1 - gamma)
    tot = dict(issued=0.0, served=0.0, hits=0.0, rtof=0.0, probes=0.0)
    rows = np.arange(batch)[:, None]
    done = 0
    while done < periods:
        P = min(batch, periods - done)
        r = rows[:P]
        awake = rng.random((P, N)) < d
        m = np.zeros((P, N), dtype=np.int64)
        known = np.zeros((P, N), bool)
        pit = np.zeros((P, N))
        cs = np.zeros((P, N), bool)
        for t in range(T):
            res = T - t
            a = rng.multinomial(C, pv, size=P)[:, :N].astype(float)
            tot["issued"] += a.sum()
            h = np.where(cs, a, 0.0)
            tot["hits"] += h.sum(); tot["served"] += h.sum(); tot["rtof"] += h.sum() * res
            pit += np.where(cs, 0.0, a)
            b = np.where(known, 1.0, p[np.arange(N), np.minimum(m, T + 1)])
            idx = rho * b * beta * res
            cand = (pit > 0) & (idx >= lam)
            if radio == "one":
                masked = np.where(cand, idx, -1.0)
                best = masked.argmax(axis=1)
                one = np.zeros_like(cand)
                one[r[:, 0], best] = True
                cand = cand & one
            tot["probes"] += cand.sum()
            ok = cand & (known | awake) & (rng.random((P, N)) < beta)
            served = np.where(ok, pit, 0.0)
            tot["served"] += served.sum(); tot["rtof"] += served.sum() * res
            pit[ok] = 0
            m += (cand & ~ok & ~known)
            known |= ok
            if ok.any():
                pool = cs | ok
                if K == 0:
                    cs = np.zeros_like(cs)
                else:
                    sc = np.where(pool, score, -np.inf)
                    kk = min(K, N)
                    top = np.argpartition(-sc, kk - 1, axis=1)[:, :kk]
                    new = np.zeros_like(cs)
                    new[r, top] = True
                    cs = new & pool
        done += P
    it = tot["issued"]
    return dict(SAT=tot["served"] / it, HR=tot["hits"] / it, J=tot["rtof"] / it,
                probes=tot["probes"] / periods, periods=periods)


def simulate_phased(d, beta, q, C, gamma, T, K, lam, alpha, phase, radio="one", periods=200_000,
                    batch=5_000, per_replica=20, seed=1, th_hit=0.0, th_probe=0.0, th_fetch=None):
    """As simulate(), but producer c's duty-cycle period starts at slots phase_c + k T (ndnSIM's
    --stagger=true; phase all 0 is simulate()). Time runs on a global slot clock; item c is at
    local minislot t_c = (s - phase_c) mod T, and at t_c = 0 its producer redraws its state, its
    copy expires and its PIT entry is dropped. The index is rho_c b beta_c (T - t_c); the store
    keeps, at each admission, the K copies of largest current utility rho_c (T - t_c) / beta_c^alpha
    (evict-the-minimum, as ndnSIM's PrefaceLuPolicy). Each replica runs one warm-up period and
    then per_replica periods; `periods` counts measured periods in total.
    th_hit, th_probe: where in the minislot a hit and the probe pass happen (ndnSIM: 0.2, the
    2 ms consumer link of a 10 ms slot, and 0.4, the strategy's slot offset); residual
    freshness, the probe index and the store's utility are taken at that instant. th_fetch:
    where a successful fetch is delivered (ndnSIM 0.8885: the probe pass plus the round trip);
    default th_probe."""
    th_fetch = th_probe if th_fetch is None else th_fetch
    d, beta, q, phase = map(np.asarray, (d, beta, q, phase))
    N = len(d)
    rho = C * gamma * q
    p = beliefs(d, beta, T)
    w = rho / beta ** alpha
    rng = np.random.default_rng(seed)
    pv = np.append(gamma * q, 1 - gamma)
    tot = dict(issued=0.0, served=0.0, hits=0.0, rtof=0.0, probes=0.0, succ=0.0)
    by = {k: np.zeros(T) for k in ("hits", "fetch", "probes", "issued")}
    cols = np.arange(N)
    done = 0
    while done < periods:
        P = max(1, min(batch, (periods - done) // per_replica))
        r = np.arange(P)
        awake = rng.random((P, N)) < d
        m = np.zeros((P, N), dtype=np.int64)
        known = np.zeros((P, N), bool)
        pit = np.zeros((P, N))
        cs = np.zeros((P, N), bool)
        for s in range((per_replica + 1) * T):
            meas = s >= T
            tl = (s - phase) % T                      # local minislot, (N,)
            res = T - tl
            start = tl == 0
            if start.any():                           # period boundary of these producers
                awake[:, start] = rng.random((P, start.sum())) < d[start]
                m[:, start] = 0; known[:, start] = False; pit[:, start] = 0; cs[:, start] = False
            a = rng.multinomial(C, pv, size=P)[:, :N].astype(float)
            h = np.where(cs, a, 0.0)
            if meas:
                tot["issued"] += a.sum()
                tot["hits"] += h.sum(); tot["served"] += h.sum(); tot["rtof"] += (h * (res - th_hit)).sum()
                np.add.at(by["hits"], tl, h.sum(axis=0)); np.add.at(by["issued"], tl, a.sum(axis=0))
            pit += np.where(cs, 0.0, a)
            b = np.where(known, 1.0, p[cols, np.minimum(m, T + 1)])
            idx = rho * b * beta * (res - th_probe)
            cand = (pit > 0) & (idx >= lam)
            if radio == "one":
                masked = np.where(cand, idx, -1.0)
                best = masked.argmax(axis=1)
                one = np.zeros_like(cand)
                one[r, best] = True
                cand = cand & one
            ok = cand & (known | awake) & (rng.random((P, N)) < beta)
            served = np.where(ok, pit, 0.0)
            if meas:
                tot["probes"] += cand.sum(); tot["succ"] += ok.sum()
                tot["served"] += served.sum(); tot["rtof"] += (served * (res - th_fetch)).sum()
                np.add.at(by["fetch"], tl, served.sum(axis=0)); np.add.at(by["probes"], tl, cand.sum(axis=0))
            pit[ok] = 0
            m += (cand & ~ok & ~known)
            known |= ok
            if ok.any():
                pool = cs | ok
                if K == 0:
                    cs = np.zeros_like(cs)
                elif K < N:
                    sc = np.where(pool, w * (res - th_probe), -np.inf)
                    top = np.argpartition(-sc, K - 1, axis=1)[:, :K]
                    new = np.zeros_like(cs)
                    new[r[:, None], top] = True
                    cs = new & pool
                else:
                    cs = pool
        done += P * per_replica
    it = tot["issued"]
    return dict(SAT=tot["served"] / it, HR=tot["hits"] / it, J=tot["rtof"] / it,
                probes=tot["probes"] / done, succ=tot["succ"] / max(tot["probes"], 1), periods=done, by_slot=by)
