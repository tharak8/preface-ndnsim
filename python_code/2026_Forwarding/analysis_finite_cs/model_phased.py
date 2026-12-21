"""Finite Content Store, R_D = T_D, ONE probe per minislot, producers with their own period phase.

This is the setting of ndnSIM's caching runs (probeBudget = radioCap = 1, --stagger=true):
producer c republishes at slots phase_c + k T, so at global slot s item c is at its local
minislot t_c = (s - phase_c) mod T with residual r_c = T - t_c. Within a minislot, events happen
at fixed instants (ndnSIM: requests at th_hit = 0.20, the probe pass at th_probe = 0.40, a
successful fetch delivered at th_fetch = 0.89); freshness is measured at those instants, so a hit
is credited r_c - th_hit, a fetch r_c - th_fetch, and the probe index is
rho_c b beta_c (r_c - th_probe). All th = 0 is the minislot clock of the paper's Eq. (rtof).

Per item, the states are those of fixed_rank.py: E (no request yet this period), P_m (PIT entry,
m silent probes), R (copy in the store), F (copy refused or evicted, no entry), Q (asked again
after F; producer known awake). Items are stepped together on the global clock, and every item
resets at its own period boundary (state drawn anew, copy expired, entry dropped). The coupling
between items is treated as independent given the slot:

  grant   an eligible state of index v gets the radio w.p. prod_{j != c} (1 - W_j(> v)), W_j the
          probability that j waits in an eligible state of larger index (ties to the lower item);
  store   a copy is refused or evicted once K other items of larger current utility
          u_j = w_j (r_j - th_fetch), w_j = rho_j / beta_j^alpha, hold a copy of their current
          period (ndnSIM's PrefaceLuPolicy keeps those K); G_c is the Poisson-binomial tail over
          the first-fetch probabilities, and a blocked flag per state moves with G_c (up and
          down, as items expire at their own boundaries). Replaces:
          rho_c / beta_c^alpha (ndnSIM's PrefaceLuPolicy): a fetched copy is refused if at least
          K other copies of larger utility are resident; a resident copy is evicted if a copy of
          larger utility is fetched while exactly K - 1 others, all larger, and none smaller are
          resident.

With equal phases and th = 0 this is fixed_rank_b1.py up to the store rule (there exact, since
the ranking is then fixed). The chain is run from empty for `warm` periods of global time and
measured over the next `meas`; it is periodic in T from the first full period on.

model(d, beta, rho, nu, T, K, lam, alpha, phase, th_hit, th_probe, th_fetch) -> SAT, HR, J.
"""
from __future__ import annotations

import numpy as np

from fixed_rank import beliefs


def _grants(v, w, ids, N):
    """Probability that each entry (index v, item ids, mass w) holds the largest index among the
    entries of the other items, under independence across items. Ties go to the lower item."""
    order = np.lexsort((ids, -v))
    vi, wi, ii = v[order], w[order], ids[order]
    # per-item cumulative mass in priority order
    byitem = np.lexsort((np.arange(len(ii)), ii))
    cs = np.cumsum(wi[byitem])
    first = np.r_[True, ii[byitem][1:] != ii[byitem][:-1]]
    start = np.maximum.accumulate(np.where(first, np.arange(len(cs)), 0))
    base = np.where(start > 0, cs[start - 1], 0.0)
    after = np.empty_like(cs); after[byitem] = cs - base
    before = after - wi
    eps = 1e-15
    la = np.log1p(-np.minimum(after, 1 - eps)); lb = np.log1p(-np.minimum(before, 1 - eps))
    delta = la - lb
    logS_excl = np.cumsum(delta) - delta          # all items' log prod before this entry
    g = np.exp(logS_excl - lb)                    # excluding this item's own mass
    out = np.empty_like(g); out[order] = g
    return out


def _blocking(u, F, K):
    """G_c = Pr(at least K other items of larger current utility hold a copy of their current
    period), F_j the probability that j has been fetched since its period began (independent)."""
    N = len(u)
    order = np.lexsort((np.arange(N), -u))
    G = np.zeros(N)
    dist = np.zeros(K + 1); dist[0] = 1.0
    for c in order:
        G[c] = dist[K]
        f = F[c]
        new = dist * (1 - f); new[1:] += dist[:-1] * f; new[K] += dist[K] * f
        dist = new
    return G


def model(d, beta, rho, nu, T, K, lam, alpha, phase=None, th_hit=0.0, th_probe=0.0,
          th_fetch=None, warm=2, meas=1, per_item=False, radio="one", wi=None):
    # wi: the demand weight in the probe index; rho for PreFACE, 1 for FRESH (ndnSIM's
    # demandWeighted=false). Serving still counts rho requests either way.
    d, beta, rho, nu = map(np.asarray, (d, beta, rho, nu))
    wi = rho if wi is None else np.broadcast_to(np.asarray(wi, float), rho.shape)
    N = len(d)
    phase = np.zeros(N, int) if phase is None else np.asarray(phase, int)
    th_fetch = th_probe if th_fetch is None else th_fetch
    p = beliefs(d, beta, T)
    M = T + 2
    w = rho / beta ** alpha
    # index [item, blocked]; R is resident (so unblocked); F, Q may be either
    E = np.zeros((N, 2)); E[:, 0] = 1
    Pm = np.zeros((N, 2, M)); Pc = np.zeros((N, 2, M))
    R = np.zeros(N); Fm = np.zeros((N, 2)); Qm = np.zeros((N, 2)); Qc = np.zeros((N, 2))
    got = np.zeros(N)                              # first fetch since the item's period began
    Gp = np.zeros(N) if 0 < K < N else (np.ones(N) if K <= 0 else np.zeros(N))
    out = {k: np.zeros(N) for k in ("served", "hits", "rtof", "probes", "issued")}
    idsP = np.repeat(np.arange(N), M); idsQ = np.arange(N)
    for s in range((warm + meas) * T):
        on = s >= warm * T
        tl = (s - phase) % T
        res = (T - tl).astype(float)
        st = tl == 0                               # own period boundary: start afresh
        if st.any():
            E[st, 0] = 1 - Gp[st]; E[st, 1] = Gp[st]
            Pm[st] = 0; Pc[st] = 0; R[st] = 0; Fm[st] = 0; Qm[st] = 0; Qc[st] = 0; got[st] = 0
        # arrivals
        if on:
            out["issued"] += rho
            out["hits"] += R * rho; out["served"] += R * rho; out["rtof"] += R * rho * (res - th_hit)
        Pc += Pm * rho[:, None, None]
        Pm[:, :, 0] += E * nu[:, None]; Pc[:, :, 0] += E * rho[:, None]
        E = E * (1 - nu[:, None])
        Qc += Qm * rho[:, None]
        Qm += Fm * nu[:, None]; Qc += Fm * rho[:, None]; Fm = Fm * (1 - nu[:, None])
        # the radio: one probe, to the largest index
        rp = res - th_probe
        vP = wi[:, None] * p * beta[:, None] * rp[:, None]
        vQ = wi * beta * rp
        okP = vP >= lam; okQ = vQ >= lam
        PmS = Pm.sum(axis=1); QmS = Qm.sum(axis=1)
        wP = np.where(okP, PmS, 0.0); wQ = np.where(okQ, QmS, 0.0)
        g = (_grants(np.r_[vP.ravel(), vQ], np.r_[wP.ravel(), wQ], np.r_[idsP, idsQ], N)
             if radio == "one" else np.ones(N * M + N))
        gP = np.where(okP, g[:N * M].reshape(N, M), 0.0)[:, None, :]
        gQ = np.where(okQ, g[N * M:], 0.0)[:, None]
        ps = (p * beta[:, None])[:, None, :]
        sm = Pm * gP * ps; sc = Pc * gP * ps
        fm = Pm * gP - sm; fc = Pc * gP - sc
        Pm = Pm * (1 - gP); Pc = Pc * (1 - gP)
        Pm[:, :, 1:] += fm[:, :, :-1]; Pc[:, :, 1:] += fc[:, :, :-1]
        qs = Qm * gQ * beta[:, None]; qcs = Qc * gQ * beta[:, None]
        Qm = Qm - qs; Qc = Qc - qcs
        smb = sm.sum(axis=2)                       # first fetches, by blocked flag
        got = got + smb.sum(axis=1)
        if on:
            out["probes"] += (wP * gP[:, 0, :]).sum(axis=1) + wQ * gQ[:, 0]
            served = sc.sum(axis=(1, 2)) + qcs.sum(axis=1)
            out["served"] += served; out["rtof"] += served * (res - th_fetch)
        # the store: blocked once K others of larger current utility hold a copy
        if K >= N:
            G = np.zeros(N)
        elif K <= 0:
            G = np.ones(N)
        else:
            G = _blocking(w * (res - th_fetch), got, K)
        with np.errstate(divide="ignore", invalid="ignore"):
            up = np.where(Gp < 1, np.maximum(G - Gp, 0) / (1 - Gp), 0.0)
            dn = np.where(Gp > 0, np.maximum(Gp - G, 0) / Gp, 0.0)
        Gp = G
        def flip(x):
            sh = (-1,) + (1,) * (x.ndim - 2)
            u_, d_ = up.reshape(sh), dn.reshape(sh)
            y = x.copy()
            y[:, 0] = x[:, 0] * (1 - u_) + x[:, 1] * d_
            y[:, 1] = x[:, 1] * (1 - d_) + x[:, 0] * u_
            return y
        E = flip(E); Pm = flip(Pm); Pc = flip(Pc); Fm = flip(Fm); Qm = flip(Qm); Qc = flip(Qc)
        fetch = np.stack([smb[:, 0] + qs[:, 0], smb[:, 1] + qs[:, 1]], axis=1)
        fetch = flip(fetch)                         # the flag the copy meets on arrival
        Fm[:, 1] += fetch[:, 1] + R * up            # refused, or evicted
        R = R * (1 - up) + fetch[:, 0]
    tot = {k: v.sum() for k, v in out.items()}
    res_ = dict(SAT=tot["served"] / tot["issued"], HR=tot["hits"] / tot["issued"],
                J=tot["rtof"] / tot["issued"], probes=tot["probes"] / meas,
                distinct=float(got.sum()))   # items fetched in the last period (common phase)
    if per_item:
        res_["item"] = out
    return res_
