"""Checks for the publication clock in ndnSIM (2026-10-28).

legacy : the rebuilt binary with --freshnessClock=episode must reproduce the binary and
         library from before the change, SUMMARY line for SUMMARY line.
match  : with the publication clock, ndnSIM must agree with the Python engine
         (preface/engine.py, FRESHNESS_CLOCK="publication") at the nominal point.
"""
import os, re, subprocess, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import binary, flags_for

OLD = Path(os.environ.get("OLD_BIN_DIR", ""))
_SUMMARY = re.compile(r"^SUMMARY (.*)$", re.M)


def summary(cmd, env=None):
    p = subprocess.run(cmd, capture_output=True, text=True, env=env)
    m = _SUMMARY.search(p.stdout)
    if not m:
        raise RuntimeError((p.stderr or p.stdout)[-600:])
    return dict(kv.split("=", 1) for kv in m.group(1).split())


def legacy():
    env = dict(os.environ, DYLD_LIBRARY_PATH=str(OLD / "lib"))
    sim_new, sim_old = str(binary()), str(OLD / "ns3.35-ndn-preface-simulation-optimized")
    con_new = sim_new.replace("preface-simulation", "preface-contention")
    con_old = str(OLD / "ns3.35-ndn-preface-contention-optimized")
    cases = []
    for arm in ("proposed", "fresh", "la"):
        f = flags_for(arm, 3.3142 if arm != "fresh" else 20.9045, seed=3, nSlots=3000)
        args = [f"--{k}={v}" for k, v in f.items()]
        cases.append((f"simulation {arm}", [sim_old] + args, [sim_new] + args + ["--freshnessClock=episode"]))
    for strat in ("preface", "fresh"):
        args = [f"--strategy={strat}", "--simSeconds=40"]
        cases.append((f"contention {strat}", [con_old] + args, [con_new] + args + ["--freshnessClock=episode"]))
    for name, old_cmd, new_cmd in cases:
        a, b = summary(old_cmd, env), summary(new_cmd)
        diff = {k: (a[k], b.get(k)) for k in a if a[k] != b.get(k)}
        print(f"{name:22s} {'identical' if not diff else 'DIFFERENT ' + str(diff)[:300]}", flush=True)


def match(seeds):
    lam = {"proposed": 3.1868, "fresh": 15.7433}
    for arm in ("proposed", "fresh"):
        rows = []
        for s in seeds:
            f = flags_for(arm, lam[arm], seed=s)
            rows.append(summary([str(binary())] + [f"--{k}={v}" for k, v in f.items()]))
        g = lambda k: np.mean([float(r[k]) for r in rows])
        print(f"ndnSIM {arm:8s} SAT={g('SAT'):.4f} RToF={g('RToF'):.3f} HR={g('HR'):.4f} "
              f"energy={g('energy_per_slot') if 'energy_per_slot' in rows[0] else float('nan'):.4f}"
              f"  keys={[k for k in rows[0] if 'nerg' in k]}", flush=True)


if __name__ == "__main__":
    legacy() if sys.argv[1] == "legacy" else match(range(1, 1 + int(sys.argv[2])))
