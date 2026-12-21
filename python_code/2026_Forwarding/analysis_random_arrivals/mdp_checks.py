"""Checks for the random-arrival analysis (the note PreFACE-analysis-random-arrivals.tex, removed 2026-11-15; see git history)."""
import sys, time
import numpy as np
sys.path.insert(0, "/Users/tharak/ndnSIM/python_code/2026_Forwarding")
from preface.config import SimConfig
from preface.world import make_world
from preface.arrivals_mdp import solve, evaluate, simulate, QMAX

cfg = SimConfig(N=50, C=200, GAMMA=0.05, S=0.8, T_D=40, C_ENERGY=1.0, B=1.0, LAM=3.3142,
                C_H=10, T_SLOTS=20_000)
w = make_world(cfg, np.random.default_rng(0))
T = cfg.T_D
order = np.argsort(-w.RHO)
H = set(order[: cfg.C_H].tolist())
g = cfg.GAMMA * w.p_pop
mode = sys.argv[1] if len(sys.argv) > 1 else "all"


def item(c, lam, rule):
    cached = c in H
    sol = solve(w.D_TRUE[c], w.N_LINK[c], T, cfg.C, g[c], lam, cached, rule)
    return sol, evaluate(w.D_TRUE[c], w.N_LINK[c], T, sol, cached)


if mode in ("all", "mc"):
    print("== forward recursion vs slot-by-slot simulation (optimal policy, lam=40) ==")
    rng = np.random.default_rng(3)
    for c in (order[0], order[6], order[12], order[30]):
        sol, ex = item(c, 40.0, "opt")
        mc = simulate(w.D_TRUE[c], w.N_LINK[c], T, cfg.C, g[c], sol, c in H, 20000, rng)
        print(f"rank {list(order).index(c)+1:2d} H={c in H!s:5s}",
              " ".join(f"{k}={ex[k]:.3f}/{mc[k]:.3f}" for k in ("ps", "served", "hits", "fresh", "probes")))

if mode in ("all", "struct"):
    print("\n== structure of the optimal policy ==")
    bad = dict(q_H=0, t_H=0, m_H=0, idle_H=0, q_conf=0, q_search_notH=0, t_conf=0)
    for lam in (5.0, 40.0, 150.0):
        for c in range(cfg.N):
            cached = c in H
            sol = solve(w.D_TRUE[c], w.N_LINK[c], T, cfg.C, g[c], lam, cached, "opt")
            P, W = sol["P_search"], sol["W"]
            for t in range(T):
                for m in range(t + 1):
                    row = P[t, m, 1:]
                    if np.any(np.diff(row.astype(int)) < 0):
                        bad["q_H" if cached else "q_search_notH"] += 1
                    if cached:
                        if m + 1 <= t and np.any(P[t, m + 1] & ~P[t, m]): bad["m_H"] += 1
                        if t + 1 < T and m <= t + 1 and np.any(P[t + 1, m] & ~P[t, m]): bad["t_H"] += 1
                        # no idling: where the optimum does not probe (Q>=1), its value is 0
                        if np.any(W[t, m, 1:][~row] > 1e-9): bad["idle_H"] += 1
            if not cached:
                Pc = sol["P_conf"]
                for t in range(T):
                    if np.any(np.diff(Pc[t, 1:].astype(int)) < 0): bad["q_conf"] += 1
                    if t + 1 < T and np.any(Pc[t + 1] & ~Pc[t]): bad["t_conf"] += 1
    print("violations:", bad)
    c = order[4]
    sol = solve(w.D_TRUE[c], w.N_LINK[c], T, cfg.C, g[c], 40.0, True, "opt")
    P = sol["P_search"]
    print(f"Q*(t,m) for rank-5 item (d={w.D_TRUE[c]:.2f}, n={w.N_LINK[c]:.2f}), lam=40:")
    for m in range(4):
        row = []
        for t in range(m, m + 30, 3):
            ok = np.flatnonzero(P[t, m, 1:])
            row.append(str(ok[0] + 1) if ok.size else "-")
        print(f"  m={m}: t={m},{m+3},..: ", " ".join(row))

if mode in ("all", "agg"):
    print("\n== network metrics at matched energy (relaxed radio) ==")
    def totals(lam, rule):
        tot = dict(served=0.0, hits=0.0, fresh=0.0, probes=0.0, issued=0.0)
        for c in range(cfg.N):
            _, o = item(c, lam, rule)
            for k in tot: tot[k] += o[k]
        I = tot["issued"]
        return dict(SAT=tot["served"] / I, HR=tot["hits"] / I, J=tot["fresh"] / I, E=tot["probes"] / T)
    for E in (0.1, 0.2, 0.4):
        for rule in ("opt", "myopic", "preface"):
            lo, hi = 1e-2, 1e4
            for _ in range(32):
                mid = np.sqrt(lo * hi)
                if totals(mid, rule)["E"] > E: lo = mid
                else: hi = mid
            r = totals(hi, rule)
            print(f"E*={E} {rule:8s} lam={hi:9.3f} SAT={r['SAT']:.4f} HR={r['HR']:.4f} J={r['J']:.3f} E={r['E']:.3f}", flush=True)
