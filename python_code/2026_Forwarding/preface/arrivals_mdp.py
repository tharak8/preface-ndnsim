"""PreFACE analysis built on random arrivals: per-item MDPs with the PIT count in the state.

Per item c (producer i): period of T minislots, offsets t = 0..T-1; producer on w.p. d for the
whole period; a probe of an on producer succeeds w.p. n; A_t ~ Bin(C, gamma p_c) arrive at the
start of slot t, before the slot's probe; residual freshness r_t = T - t (R_D = T_D); requests
pending at the period end are dropped. c in H: after the first success every later request is a
hit. c not in H: each later request needs a re-fetch from the (now known on) producer.
Energy: eps = 1 per probe, priced at lam. The radio is relaxed (one item's probes are free of
the others').
"""
import numpy as np
from scipy.stats import binom

QMAX = 220


def belief_seq(d, n, K):
    b = np.empty(K)
    x = d
    for j in range(K):
        b[j] = x
        x = x * (1 - n) / (x * (1 - n) + 1 - x)
    return b


def arrival_pmf(C, g):
    pa = binom.pmf(np.arange(C + 1), C, g)
    keep = pa > 1e-13
    a = np.arange(C + 1)[keep]
    return a, pa[keep] / pa[keep].sum()


def _ew(V, a, pa):
    """E V[min(Q + A, QMAX)] for every Q (V indexed by Q)."""
    Q = np.arange(QMAX + 1)
    out = np.zeros(QMAX + 1)
    for ai, pi in zip(a, pa):
        out += pi * V[np.minimum(Q + ai, QMAX)]
    return out


def _ew0(V, a, pa):
    """E V[A] (nothing pending, then the next slot's arrivals)."""
    return float(np.sum(pa * V[np.minimum(a, QMAX)]))


def solve(d, n, T, C, g, lam, cached, rule="opt", rho=None):
    """Backward induction. Returns probe tables P_search[t, m, Q], P_conf[t, Q] (bool).

    rule = "opt"     : optimal (count-aware) policy;
           "myopic"  : probe iff p_m * (value of a success now) >= lam;
           "preface" : probe iff p_m * rho * r_t >= lam  (count-oblivious, deployed credit).
    """
    a, pa = arrival_pmf(C, g)
    rho = float(np.sum(a * pa)) if rho is None else rho
    b = belief_seq(d, n, T + 2)
    Q = np.arange(QMAX + 1)
    r = lambda t: T - t
    Bt = lambda t: rho * (T - t) * (T - t - 1) / 2          # expected future hits' freshness

    # confirmed phase (c not in H): U[t, Q]
    U = np.zeros((T + 1, QMAX + 1))
    P_conf = np.zeros((T, QMAX + 1), dtype=bool)
    if not cached:
        for t in range(T - 1, -1, -1):
            wait = _ew(U[t + 1], a, pa) if t + 1 < T else np.zeros(QMAX + 1)
            nxt0 = _ew0(U[t + 1], a, pa) if t + 1 < T else 0.0
            succ = Q * r(t) + nxt0
            probe = -lam + n * succ + (1 - n) * wait
            if rule == "opt":
                act = (probe >= wait) & (Q >= 1)
            elif rule == "myopic":
                act = (n * Q * r(t) >= lam) & (Q >= 1)
            else:
                act = (n * rho * r(t) >= lam) & (Q >= 1)
            P_conf[t] = act
            U[t] = np.where(act, probe, wait)

    W = np.zeros((T + 1, T + 2, QMAX + 1))
    P_search = np.zeros((T, T + 1, QMAX + 1), dtype=bool)
    for t in range(T - 1, -1, -1):
        for m in range(0, t + 1):
            p = b[m] * n
            if t + 1 < T:
                cont_fail = _ew(W[t + 1, m + 1], a, pa)
                wait = _ew(W[t + 1, m], a, pa)
            else:
                cont_fail = wait = np.zeros(QMAX + 1)
            if cached:
                succ = Q * r(t) + Bt(t)
            else:
                succ = Q * r(t) + (_ew0(U[t + 1], a, pa) if t + 1 < T else 0.0)
            probe = -lam + p * succ + (1 - p) * cont_fail
            if rule == "opt":
                act = (probe >= wait) & (Q >= 1)
            elif rule == "myopic":
                act = (p * succ >= lam) & (Q >= 1)
            else:
                act = (p * rho * r(t) >= lam) & (Q >= 1)
            P_search[t, m] = act
            W[t, m] = np.where(act, probe, wait)
    return dict(P_search=P_search, P_conf=P_conf, W=W, U=U, a=a, pa=pa, rho=rho)


def evaluate(d, n, T, sol, cached):
    """Exact per-period metrics of a policy by forward recursion over (Z, phase, m, Q).

    The probability mass is carried jointly with the hidden state Z (on/off), so success
    probabilities are the true ones (n if on, 0 if off)."""
    a, pa = sol["a"], sol["pa"]
    Ps, Pc = sol["P_search"], sol["P_conf"]
    out = dict(served=0.0, hits=0.0, fresh=0.0, probes=0.0, ps=0.0, issued=0.0)
    for Z, wZ in ((1, d), (0, 1 - d)):
        S = np.zeros((T + 2, QMAX + 1))      # searching: mass over (m, Q) *before* arrivals
        S[0, 0] = wZ
        D = 0.0                              # cached & served (c in H)
        K = np.zeros(QMAX + 1)               # confirmed (c not in H), over Q before arrivals
        for t in range(T):
            r = T - t
            # arrivals
            S = np.stack([_shift(S[m], a, pa) for m in range(T + 2)])
            K = _shift(K, a, pa)
            mean_a = float(np.sum(a * pa))
            out["issued"] += wZ * mean_a
            out["served"] += D * mean_a
            out["hits"] += D * mean_a
            out["fresh"] += D * mean_a * r
            # searching decisions
            S_next = np.zeros_like(S)
            Qv = np.arange(QMAX + 1)
            for m in range(0, min(t, T) + 1):
                act = Ps[t, m]
                mass = S[m]
                probed = mass * act
                out["probes"] += probed.sum()
                ps = n if Z == 1 else 0.0
                succ = probed * ps
                out["ps"] += succ.sum()
                out["served"] += float(np.sum(succ * Qv))
                out["fresh"] += float(np.sum(succ * Qv)) * r
                if cached:
                    D += succ.sum()
                else:
                    K[0] += succ.sum()
                S_next[m + 1] += probed * (1 - ps)
                S_next[m] += mass * (~act)
            S = S_next
            if not cached:
                act = Pc[t]
                probed = K * act
                out["probes"] += probed.sum()
                succ = probed * n
                out["served"] += float(np.sum(succ * Qv))
                out["fresh"] += float(np.sum(succ * Qv)) * r
                Kn = K * (~act) + probed * (1 - n)
                Kn[0] += succ.sum()
                K = Kn
    return out


def _shift(V, a, pa):
    out = np.zeros_like(V)
    for ai, pi in zip(a, pa):
        if ai == 0:
            out += pi * V
        else:
            out[ai:] += pi * V[:-ai]
            out[-1] += pi * V[-ai:].sum()      # mass beyond QMAX piles on QMAX
    return out


def simulate(d, n, T, C, g, sol, cached, periods, rng):
    Ps, Pc = sol["P_search"], sol["P_conf"]
    out = dict(served=0.0, hits=0.0, fresh=0.0, probes=0.0, ps=0.0, issued=0.0)
    for _ in range(periods):
        on = rng.random() < d
        A = rng.binomial(C, g, size=T)
        Q = 0; m = 0; phase = "S"
        for t in range(T):
            r = T - t
            out["issued"] += A[t]
            if phase == "D":
                out["served"] += A[t]; out["hits"] += A[t]; out["fresh"] += A[t] * r
                continue
            Q = min(Q + A[t], QMAX)
            if phase == "S" and Ps[t, m, Q]:
                out["probes"] += 1
                if on and rng.random() < n:
                    out["ps"] += 1; out["served"] += Q; out["fresh"] += Q * r; Q = 0
                    phase = "D" if cached else "K"
                else:
                    m += 1
            elif phase == "K" and Pc[t, Q]:
                out["probes"] += 1
                if rng.random() < n:
                    out["served"] += Q; out["fresh"] += Q * r; Q = 0
    return {k: v / periods for k, v in out.items()}
