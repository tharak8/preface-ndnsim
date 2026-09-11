"""R40 -- single vs joint correction of the index (referee M5).

Section IV-B decomposes the factor-of-22 gap between lambda* and dJ*/dB into
two causes: crediting one slot's arrival rate instead of the aggregated batch,
and omitting the continuation value of the cache entry a success creates. The
paper corrects neither, and reports that correcting a *third* thing (the
router's pending count) makes the policy worse -- which the referee reasonably
reads as evidence that the economics are not what drives performance.

R39 supplies the missing mechanism. Against the exact Whittle index, the
deployed rule agrees on 81.7% of states and its disagreement is entirely
one-directional: it over-probes in 18.3% of states and under-probes in none.
A systematically over-eager index must be calibrated back by an inflated
price, so lambda is doing double duty -- shadow price and correction factor.
Correcting one term while lambda still compensates for the total error breaks
the compensation, which predicts that every *single* correction degrades the
policy and that correcting the terms *together* should not.

This tests that prediction. All arms are recalibrated to the same realised
energy, so no arm can win by spending more.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import ORACLE

from .common import write_csv
from .common_rev import agg, calibrate_parallel, run_many, world_factory

N_WORLDS = 10
N_SEEDS = 3
TARGET_ENERGY = 2.0
METRICS = ("SAT", "HR", "J_norm")

ARMS = [
    ("none",        dict(INDEX="rho")),
    ("batch",       dict(INDEX="batch")),
    ("pending",     dict(INDEX="pending")),
    ("batch+cont",  dict(INDEX="batch_cont")),
]


def main():
    base = forwarding_suite()
    acc: dict = {}
    lams: dict = {}

    for w in range(N_WORLDS):
        world = world_factory(base, w)
        tasks, index = [], []
        for label, over in ARMS:
            cfg = base.with_(**over)
            lam = calibrate_parallel(cfg, world, ORACLE, TARGET_ENERGY)
            lams.setdefault(label, []).append(lam)
            for s in range(N_SEEDS):
                tasks.append((cfg.with_(LAM=lam), world, ORACLE, s))
                index.append(label)
        res = run_many(tasks)
        grouped: dict = {}
        for k, out in zip(index, res):
            grouped.setdefault(k, []).append(out)
        for label, _ in ARMS:
            for met in METRICS + ("mean_energy",):
                acc.setdefault((label, met), []).append(
                    float(np.mean([o[met] for o in grouped[label]])))
        print(f"world {w} done", flush=True)

    base_sat = np.array(acc[("none", "SAT")])
    rows = []
    print(f"\n{'correction':<12} {'lambda*':>9} {'SAT':>18} {'vs none':>9} "
          f"{'worlds ahead':>13} {'energy':>7}")
    for label, _ in ARMS:
        a = np.array(acc[(label, "SAT")])
        m, se, ci = agg(acc[(label, "SAT")])
        d = a - base_sat
        _, _, dci = agg(d)
        rel = 100 * (a.mean() / base_sat.mean() - 1)
        ahead = float((d > 0).mean()) if label != "none" else float("nan")
        e = float(np.mean(acc[(label, "mean_energy")]))
        lam = float(np.mean(lams[label]))
        flag = "" if label == "none" else ("  resolved" if abs(d.mean()) > dci else "  not resolved")
        print(f"{label:<12} {lam:>9.3f} {m:>10.4f}+/-{ci:<6.4f} {rel:>+8.2f}% "
              f"{ahead:>12.0%} {e:>7.3f}{flag}")
        row = [label, lam]
        for met in METRICS:
            row += list(agg(acc[(label, met)]))
        row += [e, rel, ahead]
        rows.append(row)

    headers = ["X_correction", "Y_lambda"]
    for met in METRICS:
        headers += [f"Y_{met}", f"Y_{met}_error", f"Y_{met}_ci95"]
    headers += ["Y_mean_energy", "Y_rel_vs_none_pct", "Y_frac_worlds_ahead"]
    write_csv("forwarding/2026_1forwarding_joint_correction.csv", headers, rows)


if __name__ == "__main__":
    main()
