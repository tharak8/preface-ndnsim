"""Section V's stopping analysis, checked against the packet-level forwarder.

The closed forms of Section V (the belief, the stopping index M*, the per-fetch delay) are
statements about one item within one duty-cycle period. The SUMMARY line aggregates over items
and periods and cannot test them, so every run here writes the per-event log of
--probeLogFile, and make_stopping_numbers.py reconstructs periods and episodes from it.

Two arms, both PreFACE with oracle parameters on the forwarding suite's configuration:
  price -- the nominal population at three fixed prices, to check that the measured probes per
           period track M*(lambda) as the price moves;
  link  -- every link set to one value n, to isolate the prediction that a better link earns
           fewer identification probes, with duty cycle and demand left as they are.

    python3 run_stopping.py --workers 40
"""
from __future__ import annotations

import argparse, csv
from concurrent.futures import ProcessPoolExecutor, as_completed

from harness import OUT, SEEDS, flags_for, run_sim

LOGS = OUT / "stopping"
RUNS_CSV = OUT / "stopping_runs.csv"
PRICES = [1.6571, 3.3142, 6.6284]   # half, nominal and twice the nominal price
LINKS = [0.3, 0.5, 0.7, 0.9]
NOMINAL_LAM = 3.3142


def jobs():
    for lam in PRICES:
        for seed in SEEDS:
            yield ("price", lam, None, seed)
    for n in LINKS:
        for seed in SEEDS:
            yield ("link", NOMINAL_LAM, n, seed)


def one(job):
    arm, lam, n, seed = job
    tag = f"{arm}_lam{lam}" + (f"_n{n}" if n is not None else "") + f"_s{seed}"
    f = flags_for("proposed", lam, seed)
    if n is not None:
        f.update(linkLow=n, linkHigh=n)
    f["probeLogFile"] = str(LOGS / f"{tag}.log")
    row = dict(arm=arm, lam=lam, link=n if n is not None else "", seed=seed, log=f"{tag}.log")
    row.update(run_sim(f))
    print(f"[{tag}] rc={row['rc']} SAT={row.get('SAT')} probes={row.get('probes')}", flush=True)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    LOGS.mkdir(parents=True, exist_ok=True)
    rows = []
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for fu in as_completed([pool.submit(one, j) for j in jobs()]):
            rows.append(fu.result())
    keys = sorted({k for r in rows for k in r}, key=lambda k: (k not in ("arm", "lam", "link",
                                                                         "seed"), k))
    with open(RUNS_CSV, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["arm"], r["lam"], str(r["link"]), r["seed"])))
    print(f"wrote {RUNS_CSV} ({len(rows)} runs)")


if __name__ == "__main__":
    main()
