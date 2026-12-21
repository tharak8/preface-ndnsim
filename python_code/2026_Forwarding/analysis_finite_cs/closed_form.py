"""Closed form of the finite Content Store at R_D = T_D, extending Proposition 5 (lem:realized).

Radio relaxed (as Proposition 5), independent per-item arrivals, LU/CALU = fixed ranking by
w_c = rho_c / beta_c^alpha. Per item c (producer i):

  pi_u      = nu_c (1 - nu_c)^u                       first request of the period at u
  sigma_j   = d_i beta_i (1 - beta_i)^j               the (j+1)-th probe is the first answered
  M_c(u)    = #{j : rho_c b_j beta_i (R_D - u - j) >= lam e_p}   first-fetch probes allowed
  phi_c(t)  = sum_{u+j=t, j<M_c(u)} pi_u sigma_j      first fetch at t;  Phi_c(t) = sum_{s<=t} phi_c(s)
  G_c(t)    = Pr(>= K heavier items fetched by t)     Poisson-binomial over Phi_{c'}(t)
  t^Q_c     = last t with rho_c beta_i (R_D - t) >= lam e_p   (re-fetch of a known-awake producer)
  kappa_c(s)= 1 - (1 - beta_i)^{(t^Q_c - s + 1)^+}    a request at s, copy lost, is re-fetched in time

  S_c = S^fetch_c + rho_c sum_{s>=1} Phi_c(s-1) [1 - G_c(s-1) (1 - kappa_c(s))]
  H_c = rho_c sum_{s>=1} Phi_c(s-1) (1 - G_c(s-1))
  S^fetch_c = sum_u pi_u sum_{j<M_c(u)} sigma_j (m_c + rho_c j)

K >= N (G = 0) is Proposition 5(b); K = 0 (G = 1) is a router without a store.

    python3 closed_form.py      # checks against fixed_rank.py (exact recursion) on the toy and
                                # on the paper's retention_matched world
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fixed_rank import beliefs, blocking, model as recursion   # noqa: E402


def closed_form(d, beta, rho, nu, T, K, lam, alpha):
    d, beta, rho, nu = map(np.asarray, (d, beta, rho, nu))
    N = len(d)
    R = T                                            # R_D = T_D
    m = rho / nu
    b = beliefs(d, beta, T)                          # b[c, j], belief after j silences
    phi = np.zeros((N, T)); Sf = np.zeros(N); Ff = np.zeros(N); X = np.zeros(N)
    for u in range(T):
        pi_u = nu * (1 - nu) ** u
        for j in range(T - u):
            ok = rho * b[:, j] * beta * (R - u - j) >= lam
            if j:                                    # M_c(u): consecutive probes that pass
                ok &= alive
            alive = ok
            sig = d * beta * (1 - beta) ** j
            phi[:, u + j] += np.where(ok, pi_u * sig, 0)
            Sf += np.where(ok, pi_u * sig * (m + rho * j), 0)
            Ff += np.where(ok, pi_u * sig * (m + rho * j) * (R - u - j), 0)
    Phi = np.cumsum(phi, axis=1)
    G = blocking(Phi, np.argsort(-(rho / beta ** alpha), kind="stable"), K)
    if K >= N:
        G[:] = 0
    tQ = np.array([max([t for t in range(T) if rho[c] * beta[c] * (R - t) >= lam], default=-1)
                   for c in range(N)])
    H = np.zeros(N); S = Sf.copy(); F = Ff.copy()
    for s in range(1, T):
        res_hit = Phi[:, s - 1] * (1 - G[:, s - 1])
        lost = Phi[:, s - 1] * G[:, s - 1]
        n = np.maximum(tQ - s + 1, 0)
        kappa = 1 - (1 - beta) ** n
        H += rho * res_hit
        S += rho * (res_hit + lost * kappa)
        F += rho * res_hit * (R - s)
        for k in range(T - s):                       # re-fetch at s + k, credited R_D - s - k
            F += np.where(k < n, rho * lost * beta * (1 - beta) ** k * (R - s - k), 0)
    I = T * rho.sum()
    return dict(SAT=S.sum() / I, HR=H.sum() / I, J=F.sum() / I, S=S, H=H, Phi=Phi, G=G)


def _grant(v, w, ids, N):
    """g for every entry (index v, item ids, waiting mass w): the probability that no other item
    waits with a larger index, other items independent; ties go to the lower item."""
    order = np.lexsort((ids, -v))
    cum = np.zeros(N); logS = 0.0; g = np.zeros(len(v)); i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]] and ids[order[j + 1]] == ids[order[i]]:
            j += 1
        blk = order[i:j + 1]; c = ids[order[i]]
        own = np.log1p(-min(cum[c], 1 - 1e-15))
        g[blk] = np.exp(logS - own)
        add = w[blk].sum()
        if add > 0:
            new = min(cum[c] + add, 1 - 1e-15)
            logS += np.log1p(-new) - own; cum[c] = new
        i = j + 1
    return g


def closed_form_b1(d, beta, rho, nu, T, K, lam, alpha, trace=None):
    """One transmission per minislot. The same four quantities, with each probe thinned by its
    grant: g_P[c, t, m] for a first-fetch probe after m silences, g_Q[c, t] for a re-fetch.
      A[c, m]   = sum_u pi_u D_c(u, t, m): request waiting, m probes granted so far
      phi_c(t)  = sum_m A_c(t, m) g_P(t, m) sigma_m           (sigma_m = d beta (1-beta)^m)
      kappa_c(s)= 1 - prod_{r=s}^{T-1} (1 - g_Q(r) beta)      (g_Q = 0 once the index fails)
      W         = waiting probabilities that set the grants: A_c(t, m) S_m (S_m = Pr(m silences))
                  for P_m, and the re-fetch queue's occupancy for Q."""
    d, beta, rho, nu = map(np.asarray, (d, beta, rho, nu))
    N = len(d); R = T; m_ = rho / nu; M = T + 1
    b = beliefs(d, beta, T)[:, :M]
    sig = d[:, None] * beta[:, None] * (1 - beta[:, None]) ** np.arange(M)
    Sm = 1 - d[:, None] + d[:, None] * (1 - beta[:, None]) ** np.arange(M)
    order = np.argsort(-(rho / beta ** alpha), kind="stable")
    A = np.zeros((N, M)); Ac = np.zeros((N, M))         # grant pattern: mass, and requests waiting
    Phi = np.zeros((N, T)); G = np.zeros((N, T)); gQ = np.zeros((N, T))
    Lidle = np.zeros(N); Qp = np.zeros(N)                # copy lost: no request / request waiting
    S = np.zeros(N); H = np.zeros(N); F = np.zeros(N); X = np.zeros(N)
    got = np.zeros(N); Gprev = np.zeros(N) if K > 0 else np.ones(N)
    idsP = np.repeat(np.arange(N), M); idsQ = np.arange(N)
    for t in range(T):
        res = R - t
        if t:                                            # hits: fetched by t-1 and not blocked
            hit = rho * got * (1 - Gprev); H += hit; S += hit; F += hit * res
        pi_t = nu * (1 - nu) ** t                        # first request now
        Ac += A * rho[:, None]; A[:, 0] += pi_t; Ac[:, 0] += pi_t * m_
        Qp += Lidle * nu; Lidle *= 1 - nu                # a request for a lost copy
        okP = rho[:, None] * b * beta[:, None] * res >= lam
        okQ = rho * beta * res >= lam
        wP = np.where(okP, A * Sm, 0.0); wQ = np.where(okQ, Qp, 0.0)
        vP = rho[:, None] * b * beta[:, None] * res; vQ = rho * beta * res
        g = _grant(np.r_[vP.ravel(), vQ], np.r_[wP.ravel(), wQ], np.r_[idsP, idsQ], N)
        gP = np.where(okP, g[:N * M].reshape(N, M), 0.0); gQ[:, t] = np.where(okQ, g[N * M:], 0.0)
        X += (wP * gP).sum(axis=1) + wQ * gQ[:, t]
        fetch = (A * gP * sig).sum(axis=1)               # phi_c(t)
        sf = (Ac * gP * sig).sum(axis=1)                # requests waiting when it succeeds
        S += sf; F += sf * res
        if trace is not None:
            trace.append(dict(t=t, A=A.copy(), wP=wP.copy(), wQ=wQ.copy(), gP=gP.copy(), gQ=gQ[:, t].copy(),
                              fetch=fetch.copy(), sf=sf.copy(), Qp=Qp.copy()))
        A_new = A * (1 - gP); A_new[:, 1:] += (A * gP)[:, :-1]
        Ac_new = Ac * (1 - gP); Ac_new[:, 1:] += (Ac * gP)[:, :-1]
        A, Ac = A_new, Ac_new
        qs = Qp * gQ[:, t] * beta; Qp -= qs              # a re-fetch: refused again (still blocked)
        got = got + fetch; Phi[:, t] = got
        Gt = np.ones(N) if K <= 0 else (np.zeros(N) if K >= N else blocking(got[:, None], order, K)[:, 0])
        G[:, t] = Gt
        Lidle += qs + fetch * Gt + (got - fetch) * (Gt - Gprev)   # newly lost copies
        Gprev = Gt
    for s in range(1, T):                                # requests arriving after the copy was lost
        kappa = 1 - np.prod(1 - gQ[:, s:] * beta[:, None], axis=1)
        lost = Phi[:, s - 1] * G[:, s - 1]
        S += rho * lost * kappa
        surv = np.ones(N)
        for r in range(s, T):
            F += rho * lost * surv * gQ[:, r] * beta * (R - r); surv *= 1 - gQ[:, r] * beta
    I = T * rho.sum()
    return dict(SAT=S.sum() / I, HR=H.sum() / I, J=F.sum() / I, probes=X.sum(), S=S, H=H, Phi=Phi, G=G, gQ=gQ)


def check(name, d, beta, rho, nu, T, lam, Ks, radio="relaxed"):
    from fixed_rank_b1 import model as b1
    f_cf, f_ex = (closed_form, recursion) if radio == "relaxed" else (closed_form_b1, b1)
    worst = 0.0
    for K in Ks:
        for a in (0, 1):
            cf = f_cf(d, beta, rho, nu, T, K, lam, a)
            ex = f_ex(d, beta, rho, nu, T, K, lam, a)
            err = max(abs(cf[k] - ex[k]) for k in ("SAT", "HR", "J"))
            worst = max(worst, err)
            if len(Ks) <= 3:
                print(f"  {name} K={K} {'LU' if a == 0 else 'CALU':4}: closed form SAT {cf['SAT']:.4f}"
                      f" HR {cf['HR']:.4f} J {cf['J']:.4f} | recursion SAT {ex['SAT']:.4f}"
                      f" HR {ex['HR']:.4f} J {ex['J']:.4f}")
    print(f"  {name} ({radio} radio): max |closed form - recursion| over SAT, HR, J = {worst:.1e}")


if __name__ == "__main__":
    d = np.array([.5, .8]); beta = np.array([.9, .4]); q = np.array([.6, .4])
    for radio in ("relaxed", "one"):
        check("toy", d, beta, 2 * .5 * q, 1 - (1 - .5 * q) ** 2, 3, .25, (0, 1, 2), radio)
    sys.path.insert(0, str(HERE.parents[2] / "results" / "paper"))
    import json
    from make_caching_model import world
    lams = json.loads((HERE.parents[2] / "results" / "paper" / "archive-stagger" / "caching_lambda.json")
                      .read_text())["lambdas"]
    f, d, beta, rho = world("retention_matched", 1)
    C, g, T = f["nConsumers"], f["gamma"], f["tdSlots"]
    q = rho / rho.sum(); rho = C * g * q; nu = 1 - (1 - g * q) ** C
    for radio in ("relaxed", "one"):
        check("paper world", d, beta, rho, nu, T, lams["retention_matched:5:lu"], range(0, 11), radio)
