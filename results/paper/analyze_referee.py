"""Aggregate the three referee-response campaigns into paper-ready numbers.

  delay_percentiles/curves_runs.csv  -> M4: time-to-service distribution on the frontier
  contention/contention_runs.csv     -> B3: does the ordering survive a contended medium
  wake/wake_runs.csv                 -> B4: how much survives a misspecified belief update

Prints a block per campaign; nothing is written until the numbers are checked by hand.
"""
from __future__ import annotations

import csv, math, statistics as st
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


from harness import LEGACY_ARM

def load(p):
    p = HERE / p
    if not p.exists():
        return None
    return [r for r in csv.DictReader(open(p)) if r.get("rc") == "0"]


def f(r, k):
    try:
        return float(r[k])
    except (KeyError, ValueError, TypeError):
        return float("nan")


def mean_sem(v):
    v = [x for x in v if x == x]
    if not v:
        return float("nan"), float("nan")
    return st.mean(v), (st.stdev(v) / math.sqrt(len(v)) if len(v) > 1 else 0.0)


def m4():
    rows = load("delay_percentiles/curves_runs.csv")
    if not rows:
        print("M4: no rows yet\n"); return
    d = defaultdict(list)
    for r in rows:
        d[(r["arm"], r["X"])].append(r)
    print(f"=== M4: time to service, {len(rows)} runs ===")
    print(f"{'arm':11s} {'knob':>6} {'n':>3} {'E':>6} {'SAT':>7} {'HR':>7} "
          f"{'mean':>8} {'p50':>8} {'p95':>8} {'p99':>8}")
    for k in sorted(d, key=lambda k: (k[0], float(k[1]))):
        v = d[k]
        cols = [mean_sem([f(r, c) for r in v])[0] for c in
                ("mean_energy_per_slot", "SAT", "HR", "mean_delay_slots",
                 "p50_delay_slots", "p95_delay_slots", "p99_delay_slots")]
        print(f"{k[0]:11s} {k[1]:>6} {len(v):>3} " + " ".join(f"{c:7.3f}" for c in cols))
    print()


def frontier(rows, arm_key, energy_key):
    """(energy, SAT, HR, J) per knob setting, averaged over seeds."""
    d = defaultdict(list)
    for r in rows:
        d[(LEGACY_ARM.get(r[arm_key], r[arm_key]), r.get("lam", r.get("X")))].append(r)
    out = defaultdict(list)
    for (arm, knob), v in d.items():
        out[arm].append((mean_sem([f(r, energy_key) for r in v])[0],
                         mean_sem([f(r, "SAT") for r in v])[0],
                         mean_sem([f(r, "HR") for r in v])[0],
                         mean_sem([f(r, "RToF") for r in v])[0], knob, len(v)))
    for a in out:
        out[a].sort()
    return out


def b3():
    rows = load("contention/contention_runs.csv")
    if not rows:
        print("B3: no rows yet\n"); return
    fr = frontier(rows, "arm", "probes_out")
    print(f"=== B3: contended 802.15.4 medium, {len(rows)} runs ===")
    for arm in sorted(fr):
        print(f"  {arm}")
        print(f"    {'E(Interests)':>13} {'SAT':>7} {'HR':>7} {'RToF':>8} {'lambda':>8} {'n':>3}")
        for e, sat, hr, rtof, knob, n in fr[arm]:
            print(f"    {e:13.0f} {sat:7.4f} {hr:7.4f} {rtof:8.3f} {str(knob):>8} {n:>3}")
    # ordering check: at every PreFACE energy, is there a FRESH point at <= that energy doing better?
    if "preface" in fr and "fresh" in fr:
        wins = losses = 0
        for e, sat, hr, rtof, knob, n in fr["preface"]:
            cand = [x for x in fr["fresh"] if x[0] <= e * 1.05]
            if not cand:
                continue
            best = max(c[1] for c in cand)
            wins += sat > best
            losses += sat <= best
        print(f"  PreFACE ahead of the best FRESH point at or below its own energy: "
              f"{wins} of {wins + losses} settings")
    print()


def b4():
    rows = load("wake/wake_runs.csv")
    if not rows:
        print("B4: no rows yet\n"); return
    d = defaultdict(lambda: defaultdict(list))
    for r in rows:
        d[r["schedule"]][r["arm"]].append(r)
    print(f"=== B4: wake schedule, {len(rows)} runs ===")
    print(f"{'schedule':15s} {'arm':9s} {'n':>3} {'E':>6} {'SAT':>16} {'HR':>16} {'RToF':>8}")
    for s in ("bernoulli", "deterministic", "jittered"):
        if s not in d:
            continue
        for arm in ("proposed", "fresh"):
            v = d[s].get(arm, [])
            if not v:
                continue
            e, _ = mean_sem([f(r, "mean_energy_per_slot") for r in v])
            sat, sate = mean_sem([f(r, "SAT") for r in v])
            hr, hre = mean_sem([f(r, "HR") for r in v])
            rt, _ = mean_sem([f(r, "RToF") for r in v])
            print(f"{s:15s} {arm:9s} {len(v):>3} {e:6.2f} "
                  f"{sat:7.4f}+-{sate:<7.4f} {hr:7.4f}+-{hre:<7.4f} {rt:8.3f}")
        p, q = d[s].get("proposed"), d[s].get("fresh")
        if p and q:
            for metric in ("SAT", "HR", "RToF"):
                pm, pe = mean_sem([f(r, metric) for r in p])
                fm, fe = mean_sem([f(r, metric) for r in q])
                comb = math.hypot(pe, fe)
                rel = 100 * (pm - fm) / fm if fm else float("nan")
                sig = (pm - fm) / comb if comb else float("inf")
                print(f"{'':15s} -> {metric:6s} {rel:+7.1f}%  at {sig:6.1f} combined SE")
    print()


if __name__ == "__main__":
    m4(); b3(); b4()
