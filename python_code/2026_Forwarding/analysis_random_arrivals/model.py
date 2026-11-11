"""Re-derived per-item analysis under random (Binomial) arrivals, checked by Monte Carlo.

Model (per item c, producer i): periods of T minislots, producer on w.p. d (held for the
period), probe success n if on, arrivals A_t ~ Bin(C, gamma p_c) iid per slot, copy residual
T - t (publication at the period start, R_D = T), Interests unserved at the period end are
dropped. Radio relaxed (each item may probe every slot). c in H: the first success makes every
later request in the period a hit. c not in H: later requests are re-fetched from a producer
known to be on.
"""
import sys
import numpy as np

sys.path.insert(0, "/Users/tharak/ndnSIM/python_code/2026_Forwarding")
from preface.config import SimConfig  # noqa: E402
from preface.world import make_world  # noqa: E402


def belief_seq(d, n, K):
    b = np.empty(K)
    x = d
    for j in range(K):
        b[j] = x
        x = x * (1 - n) / (x * (1 - n) + 1 - x)
    return b


def v_exact(s, t, T, rho, m):
    """E[value of the first success at t | first request at s], c in H."""
    r = T - t
    return (m + rho * (t - s)) * r + rho * r * (r - 1) / 2


def allowance(d, n, T, lam, credit):
    """M(s): consecutive probes from s with  b_j n credit(s, s+j) >= lam."""
    b = belief_seq(d, n, T + 1)
    M = np.zeros(T, dtype=int)
    for s in range(T):
        j = 0
        while s + j < T and b[j] * n * credit(s, s + j) >= lam:
            j += 1
        M[s] = j
    return M


def refetch_tables(n, T, q, m, rho, lam, credit_conf):
    """Confirmed phase (c not in H): F, FX, FJ from slot t with nothing pending.
    A run opened at u probes consecutively while n*credit_conf(u, t) >= lam."""
    F = np.zeros(T + 2); FX = np.zeros(T + 2); FJ = np.zeros(T + 2)
    for t in range(T - 1, -1, -1):
        f = fx = fj = 0.0
        for u in range(t, T):
            pu = (1 - q) ** (u - t) * q
            K = 0
            while u + K < T and n * credit_conf(u, u + K) >= lam:
                K += 1
            rs = rx = rj = 0.0
            for k in range(K):
                pk = n * (1 - n) ** k
                rs += pk * (m + rho * k + F[u + k + 1])
                rx += pk * (k + 1 + FX[u + k + 1])
                rj += pk * ((m + rho * k) * (T - u - k) + FJ[u + k + 1])
            rx += (1 - n) ** K * K
            f += pu * rs; fx += pu * rx; fj += pu * rj
        F[t], FX[t], FJ[t] = f, fx, fj
    return F, FX, FJ


def item_exact(d, n, T, rho, m, lam, cached, credit, credit_conf):
    q = rho / m
    M = allowance(d, n, T, lam, credit)
    if not cached:
        F, FX, FJ = refetch_tables(n, T, q, m, rho, lam, credit_conf)
    out = dict(served=0.0, hits=0.0, fresh=0.0, probes=0.0, ps=0.0)
    for s in range(T):
        ps = q * (1 - q) ** s
        Ms = M[s]
        out["ps"] += ps * d * (1 - (1 - n) ** Ms)
        out["probes"] += ps * (d * (1 - (1 - n) ** Ms) / n + (1 - d) * Ms)
        for j in range(Ms):
            pj = ps * d * n * (1 - n) ** j
            t = s + j
            if cached:
                out["served"] += pj * (m + rho * (T - 1 - s))
                out["hits"] += pj * rho * (T - 1 - t)
                out["fresh"] += pj * v_exact(s, t, T, rho, m)
            else:
                out["served"] += pj * (m + rho * j + F[t + 1])
                out["probes"] += pj * FX[t + 1]
                out["fresh"] += pj * ((m + rho * j) * (T - t) + FJ[t + 1])
    return out


def item_mc(d, n, T, C, gp, lam, cached, credit, credit_conf, periods, rng):
    """Direct simulation of the same per-item model, slot by slot."""
    out = dict(served=0.0, hits=0.0, fresh=0.0, probes=0.0, ps=0.0)
    b = belief_seq(d, n, T + 1)
    for _ in range(periods):
        on = rng.random() < d
        A = rng.binomial(C, gp, size=T)
        pend = 0; s = None; mfail = 0; confirmed = False; got_first = False
        dead = False; run_start = None
        for t in range(T):
            a = A[t]
            if confirmed and cached:
                out["served"] += a; out["hits"] += a; out["fresh"] += a * (T - t)
                continue
            pend += a
            if pend == 0:
                continue
            if s is None:
                s = t
            if not confirmed:
                if dead or b[mfail] * n * credit(s, t) < lam:
                    dead = True
                    continue
                out["probes"] += 1
                if on and rng.random() < n:
                    got_first = True; confirmed = True
                    out["served"] += pend; out["fresh"] += pend * (T - t); pend = 0
                else:
                    mfail += 1
            else:
                if run_start is None:
                    run_start = t
                if n * credit_conf(run_start, t) < lam:
                    continue
                out["probes"] += 1
                if rng.random() < n:
                    out["served"] += pend; out["fresh"] += pend * (T - t); pend = 0
                    run_start = None
        out["ps"] += got_first
    return {k: v / periods for k, v in out.items()}


if __name__ == "__main__":
    cfg = SimConfig(N=50, C=200, GAMMA=0.05, S=0.8, T_D=40, C_ENERGY=1.0, B=1.0, LAM=3.3142,
                    C_H=10, T_SLOTS=20_000)
    w = make_world(cfg, np.random.default_rng(0))
    T = cfg.T_D
    lam = 3.3142
    order = np.argsort(-w.RHO)
    rng = np.random.default_rng(7)
    print("c  cached  rho    | exact: ps served fresh probes | MC: ps served fresh probes")
    for c in [order[0], order[3], order[9], order[10], order[25], order[49]]:
        rho = w.RHO[c]; gp = cfg.GAMMA * w.p_pop[c]
        m = rho / (1 - (1 - gp) ** cfg.C)
        cached = c in order[:cfg.C_H]
        cr = lambda s, t, rho=rho: rho * (T - t)          # PreFACE credit, publication clock
        ex = item_exact(w.D_TRUE[c], w.N_LINK[c], T, rho, m, lam, cached, cr, cr)
        mc = item_mc(w.D_TRUE[c], w.N_LINK[c], T, cfg.C, gp, lam, cached, cr, cr, 40000, rng)
        print(c, cached, f"{rho:.3f} |", " ".join(f"{ex[k]:.4f}" for k in ("ps", "served", "fresh", "probes")),
              "|", " ".join(f"{mc[k]:.4f}" for k in ("ps", "served", "fresh", "probes")))
