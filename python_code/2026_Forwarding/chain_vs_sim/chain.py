"""Exact evaluation of PreFACE's Markov chain, eqs. (4)-(17) of PreFACE.tex.

State s^t = (b, i, C): b[n] = number of unanswered probes m (belief beta_n(m), eq. 5)
or AWAKE (belief 1); i[n] = PIT count; C = sorted tuple of cached items.
Policy eq. (6) with index eq. (20); CALU replacement eq. (24).
"""
import itertools, math
from functools import lru_cache
import numpy as np

AWAKE = -1


class Setup:
    def __init__(self, N, K, gamma, z, w, ell, cap, T_D, lam):
        self.N, self.K, self.gamma, self.z = N, K, gamma, z
        self.w, self.ell = np.asarray(w, float), np.asarray(ell, float)
        self.cap, self.T_D, self.lam = cap, T_D, lam
        r = np.arange(1, N + 1, dtype=float) ** (-z)
        self.q = r / r.sum()                       # eq. (2)
        self.d = K * gamma * self.q                # eq. (3)
        self.U = self.d / self.ell                 # eq. (24), CALU (common factor T_D - t dropped)

    def belief(self, n, m):
        if m == AWAKE:
            return 1.0
        w, l = self.w[n], self.ell[n]
        x = w * (1 - l) ** m
        return x / (x + 1 - w)                     # beta_n(m), eq. (5) applied m times

    def policy(self, b, i, C, t):                  # eq. (6)
        best, bestD = None, -math.inf
        for n in range(self.N):
            if n in C or i[n] < 1:
                continue
            D = self.d[n] * self.belief(n, b[n]) * self.ell[n] * (self.T_D - t) - self.lam   # eq. (20)
            if D > bestD + 1e-15:
                best, bestD = n, D
        return best if best is not None and bestD >= 0 else None

    def admit(self, C, n):                         # CS update after a reply (CALU)
        if self.cap <= 0:
            return C, None
        if len(C) < self.cap:
            return tuple(sorted(C + (n,))), None
        v = min(C, key=lambda c: self.U[c])
        if self.U[n] > self.U[v]:
            return tuple(sorted(tuple(c for c in C if c != v) + (n,))), v
        return C, None


def arrival_patterns(S, M):
    """All (y over M, prob) for K consumers, eq. (9)."""
    M = list(M)
    p_other = 1 - S.gamma * sum(S.q[m] for m in M)
    out = []
    for counts in itertools.product(range(S.K + 1), repeat=len(M)):
        y = sum(counts)
        if y > S.K:
            continue
        pr = math.factorial(S.K) / math.factorial(S.K - y)
        for m, k in zip(M, counts):
            pr *= (S.gamma * S.q[m]) ** k / math.factorial(k)
        pr *= p_other ** (S.K - y)
        out.append((dict(zip(M, counts)), pr))
    return out


def evaluate(S):
    """Forward pass eqs. (13)-(17), arrivals first: in every minislot the requests arrive,
    then the router decides from the state, which already holds them (Section IV-B).
    Returns dict of V, E, SAT, HR, J."""
    pat_cache = {}

    def pats(C):
        M = tuple(n for n in range(S.N) if n not in C)
        if M not in pat_cache:
            pat_cache[M] = arrival_patterns(S, M)
        return pat_cache[M]

    def arrive(layer):
        """Add one minislot's arrivals (eq. 9) to every uncached item's PIT count."""
        out = {}
        for (b, i, C), mu in layer.items():
            for y, py in pats(C):
                inew = list(i)
                for m, k in y.items():
                    inew[m] += k
                s = (b, tuple(inew), C)
                out[s] = out.get(s, 0.0) + mu * py
        return out

    # s^0 = (w, i^0, {}): the first minislot's arrivals, prob. (9) over all items
    layer = arrive({(tuple([0] * S.N), tuple([0] * S.N), ()): 1.0})
    V = served = hits = probes = 0.0
    for t in range(S.T_D):
        post = {}                                           # after the action, before t+1's arrivals
        for (b, i, C), mu in layer.items():
            a = S.policy(b, i, C, t)
            hit_t = sum(S.d[c] for c in C)
            R = hit_t                                       # eq. (12), first term
            if a is not None:
                bl = S.belief(a, b[a]) * S.ell[a]           # eq. (8)
                R += bl * i[a]                              # eq. (12), second term
            V += mu * (S.T_D - t) * R
            served += mu * R
            hits += mu * hit_t
            probes += mu * (a is not None)
            if t == S.T_D - 1:
                continue
            if a is None:
                branches = [((b, i, C), 1.0)]
            else:
                br, ir = list(b), list(i)                   # reply: b_a = 1, i_a = 0, CS update
                br[a], ir[a] = AWAKE, 0
                Cr, _ = S.admit(C, a)
                bf = list(b)                                # failure: belief eq. (5), requests stay
                bf[a] = b[a] + 1 if b[a] != AWAKE else AWAKE
                branches = [((tuple(br), tuple(ir), Cr), bl), ((tuple(bf), i, C), 1 - bl)]
            for s, p in branches:
                post[s] = post.get(s, 0.0) + mu * p
        if t < S.T_D - 1:
            layer = arrive(post)                            # eq. (10): arrivals of t+1 over M^{t+1}
    reqs = S.T_D * S.d.sum()
    return dict(V=V, E=probes / S.T_D, SAT=served / reqs, HR=hits / reqs, J=V / reqs,
                states=len(layer))
