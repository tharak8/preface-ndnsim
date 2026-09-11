"""R28 -- PreFACE against the NDN forwarding strategies actually deployed.

Assumption 2 gives one next hop per name, so what distinguishes NFD's strategies
here is not interface ranking -- degenerate with a single face -- but how each
one retransmits an unsatisfied Interest:

  BestRoute   suppression interval starting at RETX_INTERVAL, multiplied by
              RETX_MULT per retransmission, capped at RETX_MAX. NFD's defaults
              are 10 ms / x2 / 250 ms; one slot is one retrieval round trip
              (~10 ms), so 1 / x2 / 25 slots.
  ASF         ranks faces by smoothed RTT and probes alternatives at 5% of
              traffic. With one face the ranking and the probing are both
              inert, and its retransmission timer is RTT-derived, i.e. one
              slot: ASF coincides with Multicast here, and is reported as such
              rather than as a separate row we cannot honestly distinguish.
  Multicast   no suppression -- retransmit every slot until the lifetime ends.
  LA          learning automata: one attempt per duty-cycle period, then give
              up (an existing baseline, kept for continuity).

None of them prices energy, so each lands wherever its retransmission policy
puts it. Comparing at those natural points would compare policies at different
budgets, so every comparison below is repeated with PreFACE and FRESH bisected to
the baseline's own realised energy. A strategy that wins by spending more is
not winning.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import FRESH, LA, NFD, ORACLE, run_simulation
from preface.world import make_world

from .common import write_csv
from .common_rev import agg, run_many

N_SEEDS = 10
METRICS = ["SAT", "HR", "J_norm", "mean_energy"]


def series(cfg, world, policy):
    runs = run_many([(cfg, world, policy, s) for s in range(N_SEEDS)])
    return {m: agg([r[m] for r in runs]) for m in METRICS}


def calibrate(cfg, world, policy, target, lo=0.0, hi=40.0, iters=22, seed=0):
    for _ in range(iters):
        mid = (lo + hi) / 2
        e = run_simulation(cfg.with_(LAM=mid), world, policy, seed=seed)["mean_energy"]
        lo, hi = (mid, hi) if e > target else (lo, mid)
    return (lo + hi) / 2


def main():
    cfg0 = forwarding_suite()
    world = make_world(cfg0, np.random.default_rng(0))

    baselines = {
        "BestRoute (NFD default)": (cfg0.with_(RETX_BACKOFF=True, RETX_INTERVAL=1), NFD),
        "Multicast / ASF":         (cfg0.with_(RETX_INTERVAL=1), NFD),
        "BestRoute (supp. 20)":    (cfg0.with_(RETX_INTERVAL=20), NFD),
        "LA":                      (cfg0, LA),
    }

    print("=== each strategy at its own configuration ===", flush=True)
    print(f"{'strategy':<26}{'energy':>8}{'SAT':>9}{'HR':>9}{'J':>8}", flush=True)
    res = {}
    for name, (cfg, pol) in baselines.items():
        res[name] = series(cfg, world, pol)
        r = res[name]
        print(f"{name:<26}{r['mean_energy'][0]:>8.3f}{r['SAT'][0]:>9.4f}"
              f"{r['HR'][0]:>9.4f}{r['J_norm'][0]:>8.2f}", flush=True)
    preface_nom = series(cfg0.with_(LAM=1.5930), world, ORACLE)
    print(f"{'PreFACE (nominal)':<26}{preface_nom['mean_energy'][0]:>8.3f}"
          f"{preface_nom['SAT'][0]:>9.4f}{preface_nom['HR'][0]:>9.4f}"
          f"{preface_nom['J_norm'][0]:>8.2f}", flush=True)

    print("\n=== PreFACE and FRESH bisected to each baseline's realised energy ===",
          flush=True)
    headers = ["X_baseline", "Y_energy"]
    for who in ("base", "preface", "fresh"):
        for m in ("SAT", "HR", "J_norm"):
            headers += [f"Y_{who}_{m}", f"Y_{who}_{m}_error"]
    rows = []
    for name, (cfg, pol) in baselines.items():
        target = res[name]["mean_energy"][0]
        lam_p = calibrate(cfg0, world, ORACLE, target)
        lam_f = calibrate(cfg0, world, FRESH, target)
        pa = series(cfg0.with_(LAM=lam_p), world, ORACLE)
        fr = series(cfg0.with_(LAM=lam_f), world, FRESH)
        row = [name, f"{target:.17g}"]
        for st in (res[name], pa, fr):
            for m in ("SAT", "HR", "J_norm"):
                row += [f"{st[m][0]:.17g}", f"{st[m][1]:.17g}"]
        rows.append(row)
        print(f"\n  at {target:.3f} probes/slot (set by {name})", flush=True)
        print(f"    {'':<10}{'SAT':>9}{'HR':>9}{'J':>8}", flush=True)
        for lbl, st in ((name[:10], res[name]), ("PreFACE", pa), ("FRESH", fr)):
            print(f"    {lbl:<10}{st['SAT'][0]:>9.4f}{st['HR'][0]:>9.4f}"
                  f"{st['J_norm'][0]:>8.2f}", flush=True)
        for m, lab in (("SAT", "SAT"), ("HR", "HR"), ("J_norm", "J")):
            d = pa[m][0] - res[name][m][0]
            s = float(np.hypot(pa[m][1], res[name][m][1])) or 1e-12
            print(f"    PreFACE-{lab:<4} {d:+.4f} ({d/s:+.1f} sigma, "
                  f"{100*(pa[m][0]/res[name][m][0]-1):+.1f}%)", flush=True)
    write_csv("forwarding/2026_1forwarding_strategies.csv", headers, rows)


if __name__ == "__main__":
    main()
