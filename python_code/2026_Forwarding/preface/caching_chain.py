"""Retention under LU/CALU as a per-item Markov chain closed by a characteristic utility.

Fig. chains(c) and Proposition (characteristic utility) of PreFACE.tex. Each item c is a
discrete-time chain over minislots:

  absent (t, m, w, e)   t = minislot in the producer's period, m = unanswered probes this
                        period, w = producer awake this period (hidden, drawn w.p. d_i at each
                        boundary), e = a request is waiting (an episode is open)
  confirmed (t, e)      a fetch succeeded earlier this period but the copy is not resident:
                        the producer is known awake, belief 1 (Assumption within)
  resident a            a fresh copy is in the store, a minislots after its publication

A waiting request is probed for while rho_c p_{i,m} beta_i (T_D - t) >= lambda eps (the
strategy's gain, eq. threshold); the one radio grants the probe w.p. r_c, else the episode
waits a minislot; a failed probe moves m -> m+1; at the period boundary the PIT is dropped and
m, w are redrawn. A success at t gives the copy residual R_D - t and utility
U_c = rho_c (R_D - a) / w_c(a) at age a (eq. lu): w = 1 for LU; for CALU w = p^_i beta_i,
with p^_i = 1 while the copy is of its producer's current period (a < T_D, the producer
answered) and d_i once it is older. With one characteristic utility U* for the whole store,
the copy is admitted if U_c >= U* and stays until age L_c (eq. Lc): R_D - U* beta_i / rho_c
if that is below T_D, else R_D - U* d_i beta_i / rho_c (evicted), or R_D (expired).

Two fixed points close the model. U* solves sum_c o_c(U*) = C_H, o_c the stationary
probability that c is resident (U* = 0 when the store never fills). The grant probability is
r_c = prod_{c' before c} (1 - x_c'), x_c' the probability that c' asks for the radio in a
minislot, with items ordered by rho_c d_i beta_i, the gain of a first probe (the same
priority rationing as preface.analytical). r_c = 1 is the relaxed radio of Proposition 5.
"""
from __future__ import annotations

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla


class ItemChain:
    """One item's chain; solve(U) gives its stationary residency."""

    def __init__(self, d, beta, rho, nu, T_D, R_D, lam, eps=1.0, alpha=0):
        self.d, self.beta, self.rho, self.nu = d, beta, rho, nu
        self.T, self.R = T, R = T_D, R_D
        self.cost = beta ** alpha / rho          # w_c / rho_c within the fetch's period
        self.cost_old = (d * beta) ** alpha / rho  # ... and once the copy outlives it (CALU)
        p = np.empty(T + 1)                      # belief after m unanswered probes, eq. belief
        p[0] = d
        for m in range(T):
            p[m + 1] = p[m] * (1 - beta) / (p[m] * (1 - beta) + 1 - p[m])
        t = np.arange(T)
        self.probe = rho * p[None, :] * beta * (T - t)[:, None] >= lam * eps   # [t, m]
        self.probe[:, T] = False
        self.probe_conf = rho * beta * (T - t) >= lam * eps                    # [t]
        self.nA, self.nK = T * (T + 1) * 4, T * 2
        self.n = self.nA + self.nK + R
        self.r = 1.0
        self._build_absent()

    # state indices
    def A(self, t, m, w, e):
        return ((t * (self.T + 1) + m) * 2 + w) * 2 + e

    def K(self, t, e):
        return self.nA + t * 2 + e

    def Res(self, a):
        return self.nA + self.nK + a

    def _next(self, t, m, w, e):
        """Destination at minislot t+1 (state index, prob) pairs, the boundary resolved."""
        if t + 1 < self.T:
            return [(self.A(t + 1, m, w, e), 1.0)]
        return [(self.A(0, 0, 1, 0), self.d), (self.A(0, 0, 0, 0), 1 - self.d)]

    def _nextK(self, t, e):
        if t + 1 < self.T:
            return [(self.K(t + 1, e), 1.0)]
        return [(self.A(0, 0, 1, 0), self.d), (self.A(0, 0, 0, 0), 1 - self.d)]

    def _build_absent(self):
        """Transitions out of absent and confirmed states, except where a fetch goes (that
        depends on U*). Fetches are kept as (source, t, prob) and routed in solve()."""
        T, b, nu, r = self.T, self.beta, self.nu, self.r
        R, C, V, F = [], [], [], []      # fixed rows/cols/vals; fetch events
        ask = np.zeros(self.n)           # P(this state asks for the radio)
        for t in range(T):
            for m in range(T + 1):
                for w in (0, 1):
                    for e in (0, 1):
                        s = self.A(t, m, w, e)
                        for arr, pa in ((1, nu), (0, 1 - nu)):
                            if (e or arr) and self.probe[t, m]:
                                ask[s] += pa
                                if w:
                                    F.append((s, t, pa * r * b))
                                for dst, q in self._next(t, m + 1, w, 1):
                                    R.append(s); C.append(dst); V.append(pa * r * (1 - w * b) * q)
                                for dst, q in self._next(t, m, w, 1):
                                    R.append(s); C.append(dst); V.append(pa * (1 - r) * q)
                            else:
                                for dst, q in self._next(t, m, w, 0):
                                    R.append(s); C.append(dst); V.append(pa * q)
            for e in (0, 1):
                s = self.K(t, e)
                for arr, pa in ((1, nu), (0, 1 - nu)):
                    if (e or arr) and self.probe_conf[t]:
                        ask[s] += pa
                        F.append((s, t, pa * r * b))
                        for dst, q in self._nextK(t, 1):
                            R.append(s); C.append(dst); V.append(pa * (1 - r * b) * q)
                    else:
                        for dst, q in self._nextK(t, 0):
                            R.append(s); C.append(dst); V.append(pa * q)
        self._fixed = (np.array(R), np.array(C), np.array(V))
        F = np.array(F) if F else np.zeros((0, 3))
        self._fetch = (F[:, 0].astype(int), F[:, 1].astype(int), F[:, 2])
        self.ask = ask

    def set_grant(self, r):
        if r != self.r:
            self.r = r
            self._build_absent()

    def _leave(self, a):
        """Where the copy goes when it leaves the store at age a."""
        if a >= self.T:          # a later period than the fetch: producer state unknown
            t = a % self.T
            return [(self.A(t, 0, 1, 0), self.d), (self.A(t, 0, 0, 0), 1 - self.d)]
        return [(self.K(a, 0), 1.0)]      # the fetch's own period: known awake

    def _routes(self, src, ages, p):
        """Vectorized: copies leaving the store from states src at the given ages."""
        T = self.T
        later = ages >= T
        t = ages % T
        rows = [src[~later], src[later], src[later]]
        cols = [self.nA + t[~later] * 2, ((t[later] * (T + 1)) * 2 + 1) * 2,
                ((t[later] * (T + 1)) * 2) * 2]
        vals = [p[~later], p[later] * self.d, p[later] * (1 - self.d)]
        return rows, cols, vals

    def solve(self, U):
        T, Rd = self.T, self.R
        if U <= 0:
            L = Rd                                       # residence limit (age)
        else:
            L = Rd - U * self.cost                       # evicted within the fetch's period
            if L >= T:                                   # survives it: p^_i drops to d_i,
                L = Rd - U * self.cost_old               # the utility jumps by 1/d_i (CALU)
        rows, cols, vals = [self._fixed[0]], [self._fixed[1]], [self._fixed[2]]
        s, t, p = self._fetch
        adm = (t < L) & (t + 1 < Rd)
        rows.append(s[adm]); cols.append(self.Res(t[adm] + 1)); vals.append(p[adm])
        # not admitted: stay known awake this period, or roll into the next one
        nadm = ~adm
        r_, c_, v_ = self._routes(s[nadm], t[nadm] + 1, p[nadm])
        rows += r_; cols += c_; vals += v_
        a = np.arange(1, Rd)
        stay = np.clip(L - a, 0.0, 1.0)
        stay[a + 1 >= Rd] = 0.0                          # expired at age R_D
        keep = stay > 0
        rows.append(self.Res(a[keep])); cols.append(self.Res(a[keep] + 1)); vals.append(stay[keep])
        go = stay < 1
        r_, c_, v_ = self._routes(self.Res(a[go]), a[go] + 1, 1 - stay[go])
        rows += r_; cols += c_; vals += v_
        r_, c_, v_ = self._routes(np.array([self.Res(0)]), np.array([1]), np.array([1.0]))
        rows += r_; cols += c_; vals += v_     # Res(0) is never entered; keep P stochastic
        P = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                          shape=(self.n, self.n))
        Q = (P.T - sp.identity(self.n)).tocsr()
        Q = sp.vstack([sp.csr_matrix(np.ones((1, self.n))), Q[1:]]).tocsc()
        rhs = np.zeros(self.n)
        rhs[0] = 1.0
        pi = np.clip(spla.spsolve(Q, rhs), 0, None)
        self.pi = pi / pi.sum()
        return self.pi[self.nA + self.nK:].sum()

    def demand(self):
        """P(the item asks for the radio in a minislot)."""
        return float(self.pi @ self.ask)

    def served_by_fetch(self):
        """Requests per minislot served by a fetch: an arrival while absent is served iff a
        probe succeeds before its period ends (backward recursion within the period)."""
        T, b, r = self.T, self.beta, self.r
        f = np.zeros((T + 1, T + 2, 2))
        g = np.zeros(T + 1)
        for t in range(T - 1, -1, -1):
            g[t] = r * b + (1 - r * b) * g[t + 1] if self.probe_conf[t] else 0.0
            for m in range(T + 1):
                for w in (0, 1):
                    if self.probe[t, m]:
                        f[t, m, w] = (r * (w * b + (1 - w * b) * f[t + 1, m + 1, w])
                                      + (1 - r) * f[t + 1, m, w])
        pa = self.pi[:self.nA].reshape(T, T + 1, 2, 2).sum(axis=3)
        pk = self.pi[self.nA:self.nA + self.nK].reshape(T, 2).sum(axis=1)
        return self.rho * (float((pa * f[:T, :T + 1, :]).sum()) + float(pk @ g[:T]))


def _store(chains, C_H):
    """Bisect U* so the expected number of resident items is C_H."""
    o = np.array([c.solve(0.0) for c in chains])
    if o.sum() <= C_H:
        return 0.0, o
    lo, hi = 0.0, max(max(c.R / c.cost, c.R / c.cost_old) for c in chains)
    for _ in range(30):
        U = (lo + hi) / 2
        o = np.array([c.solve(U) for c in chains])
        lo, hi = (U, hi) if o.sum() > C_H else (lo, U)
    U = (lo + hi) / 2
    return U, np.array([c.solve(U) for c in chains])


def predict(d, beta, rho, nu, T_D, R_D, C_H, lam, alpha, eps=1.0, budget=1.0,
            contention=True, iters=12):
    """SAT, HR, U* and probes per minislot of LU (alpha=0) or CALU (alpha=1, channel and
    duty-cycle weight p^_i beta_i)."""
    chains = [ItemChain(*a, T_D, R_D, lam, eps, alpha) for a in zip(d, beta, rho, nu)]
    order = np.argsort(-(rho * d * beta))
    r = np.ones(len(chains))
    for it in range(iters if contention else 1):
        for c, rc in zip(chains, r):
            c.set_grant(rc)
        U, o = _store(chains, C_H)
        if not contention:
            break
        x = np.array([c.demand() for c in chains])
        new = np.ones(len(chains))
        free = budget
        for c in order:                     # P(radio still free when c's turn comes)
            new[c] = min(1.0, free)
            free *= max(0.0, 1.0 - x[c])
        if np.max(np.abs(new - r)) < 1e-3:
            break
        r = 0.5 * r + 0.5 * new
    hits = rho * o
    fetch = np.array([c.served_by_fetch() for c in chains])
    probes = sum(c.demand() * c.r for c in chains)
    return dict(SAT=(hits.sum() + fetch.sum()) / rho.sum(), HR=hits.sum() / rho.sum(),
                U=U, occ=o, probes=probes, r=r)
