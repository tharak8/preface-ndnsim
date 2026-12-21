"""Shared plumbing for the ndnSIM runs that back PreFACE.tex's figures.

Every figure in the short paper is regenerated from this scenario binary. See
docs/PAPER_RESULTS.md for the campaign protocol and TUTORIAL.md for the pipeline it feeds.

Two things here are protocol, not convenience, and both mirror the reference experiments:

* **One world, ten traffic seeds.** experiments/run_r11_cache_matched.py draws the producer
  population once (`make_world(cfg0, rng(0))`) and varies only the per-run seed, so its error
  bars are over traffic realisations, not populations. `--worldSeed`/`--trafficSeed` reproduce
  that: WORLD_SEED is held fixed and only the traffic seed moves. Varying ns-3's RngRun alone
  (what the earlier sweep scripts did) redraws the population too, which is a different
  experiment with wider, non-comparable error bars.
* **Where lambda comes from is per figure.** The energy and producers sweeps hold it at the
  E5 baseline calibration (run_r6_analytical.py's LAM_PROPOSED/LAM_FRESH); the cache sweep and
  fig:mcrank recalibrate it by bisection to a target realised energy (run_r11, run_supplemental).
"""
from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
# PREFACE_OUT redirects every output (runs.csv, lambda.json, mcrank/) elsewhere, so a smoke
# test at a short horizon cannot leave rows in the real sweep's resume state.
OUT = Path(os.environ.get("PREFACE_OUT", REPO / "results" / "paper"))
OUT.mkdir(parents=True, exist_ok=True)

# The optimized build is ~an order of magnitude faster and is what the sweeps run on; the
# debug build is kept as a fallback so a fresh checkout still works without reconfiguring.
_BUILD = REPO / "ns-3" / "build" / "src" / "ndnSIM" / "examples"
_CANDIDATES = [_BUILD / "ns3.35-ndn-preface-simulation-optimized",
               _BUILD / "ns3.35-ndn-preface-simulation-debug"]


def binary() -> Path:
    """The scenario binary. PREFACE_BIN pins a specific one.

    Long sweeps snapshot the binary and pin to the copy (results/paper/bin/), because ./waf
    replaces the build output in place: a rebuild part-way through a multi-hour sweep would
    silently split it across two binaries, with the runs before and after the rebuild not
    strictly comparable. Pinning lets later phases be developed and built while a sweep runs.
    """
    env = os.environ.get("PREFACE_BIN")
    if env:
        return Path(env)
    for c in _CANDIDATES:
        if c.exists():
            return c
    raise SystemExit(f"no ndn-preface-simulation binary found; looked in {_BUILD}")


# forwarding_suite(): N=50, C=200, GAMMA=0.05, S=0.8, T_D=40, C_H=10, T_SLOTS=20000, and one
# radio that makes one transmission per minislot (probeBudget = radioCap = 1). Campaigns
# recorded before 2026-10-23 ran B=5 probes per slot; see docs/PAPER_RESULTS.md.
BASE = dict(nProducers=50, nConsumers=200, gamma=0.05, zipfS=0.8, slotMs=10, tdSlots=40,
            nSlots=20000, cacheSize=10, probeBudget=1, radioCap=1, cachePolicy="lru")

# The baseline calibration: each arm's lambda bisected at the nominal point to the nominal
# energy target (spec.NOMINAL_ENERGY, 0.4 probes/minislot), lambda.json["nominal:0.4:<arm>"],
# calibrate.py; run_b2_chain.sh writes it here (2026-10-28, sim-v7, publication clock). The
# runners that take one nominal price read it (curves, learned, nominal_satd, shared_lambda);
# the sweeps are energy-matched per point since this campaign. (sim-v6 held 3.3142 / 20.9045,
# the B=5 campaign E5's 1.5930 / 12.2131.) LA has no price, so its entry is inert.
# 2026-11-23: the nominal target is now E* = 1, the radio's ceiling. Realized energy never exceeds
# 1, so every bisection to it halves the upper end each step and returns the same price,
# 200 / 2**15, for every arm and configuration; it is used directly, with no calibration runs.
CEILING_LAM = 200.0 / 2 ** 15
LAM_FIXED = {"proposed": 1.9714, "fresh": 13.1653, "la": 2.0, "best-route": 1.9714}
NFD_ARMS = ("best-route", "multicast", "asf")   # lambda is inert for these, as for LA
PRICELESS_ARMS = ("la",) + NFD_ARMS

WORLD_SEED = 1          # the single producer population every forwarding sweep runs on
SEEDS = list(range(1, 11))   # traffic realisations (Python's seed=0..9)


WORLD_SEEDS = list(range(1, 31))   # producer populations, for the world-averaged fig:mcrank

# The scheme was renamed PACER -> PreFACE on 2026-09-11. Campaign CSVs recorded before then
# label the proposed strategy "pacer", and they are kept exactly as the runs wrote them; new
# runs write "preface". Every generator reads the arm through arm_label(), so old and new runs
# land under one key. To reproduce a recorded sweep bit for bit, check out the commit before
# the rename: the pinned binaries in bin/ take the old flag values.
LEGACY_ARM = {"pacer": "preface"}


def arm_label(row: dict) -> str:
    """The row's arm, with the pre-rename label mapped to the current one."""
    return LEGACY_ARM.get(row["arm"], row["arm"])



def flags_for(arm: str, lam: float, seed: int, world: int | None = None, **overrides) -> dict:
    """Full flag set for one run: base suite + arm + seed protocol + per-figure overrides.

    `seed` is the traffic realisation and `world` the producer population; passing `world`
    overrides the single fixed population the sweeps otherwise share (see the module note).
    """
    f = dict(BASE)
    f.update(overrides)
    f["lambda"] = lam
    # LA (engine.py's forward_step_la) has no marginal-gain threshold and no probe budget, so
    # lambda and demandWeighted are inert for it; run_r11_cache_matched.py likewise leaves LA
    # at cfg.LAM rather than calibrating it.
    if arm in NFD_ARMS:
        # NFD's own strategies (run_curves.py's deployed points): no price, no probe budget;
        # they retransmit an unsatisfied Interest every retxInitialMs, the NFD default 10 ms.
        # With one face per producer BestRoute, Multicast and ASF coincide (curves_runs.csv,
        # within 0.1% on SAT), so the sweeps run BestRoute for all three.
        f["strategy"] = arm
        f.setdefault("retxInitialMs", 10)
        # 2026-11-26: the stock baselines run one-shot -- one probe per PIT entry, never
        # re-forwarded on later arrivals, the entry dropped at its producer's period end
        # (NFD/daemon/fw/one-shot.hpp). The re-forwarding runs are archived in archive-reforward/.
        f.setdefault("oneShot", "true")
    f["policy"] = "la" if arm == "la" else "preface"
    f["demandWeighted"] = "true" if arm in ("proposed", "la") else "false"
    f["worldSeed"] = WORLD_SEED if world is None else world
    f["trafficSeed"] = seed
    f["rngRun"] = seed
    return f


_SUMMARY = re.compile(r"^SUMMARY (.*)$", re.M)


def run_sim(flags: dict, log: Path | None = None) -> dict:
    """Run one simulation and return its SUMMARY fields plus rc/wall_s.

    The SUMMARY line is the only output read: it reports issued/served/hits/SAT/HR/J/RToF on
    preface/engine.py::_summarize()'s definitions. ndnSIM's own tracers measure different
    quantities (CsTracer is a stub in this release, AppDelayTracer undercounts deliveries --
    docs/CORRECTNESS.md, point 10) and are left off.
    """
    cmd = [str(binary())] + [f"--{k}={v}" for k, v in flags.items()]
    t0 = time.time()
    # PREFACE_LIB pins the ndnSIM dylib too (a pinned binary links ns-3/build/lib by absolute
    # path). It is passed as DYLD_LIBRARY_PATH to the child directly: macOS strips DYLD_*
    # from the environment of /usr/bin/python3 itself, so exporting it in the shell is not
    # enough.
    lib = os.environ.get("PREFACE_LIB")
    env = dict(os.environ, DYLD_LIBRARY_PATH=lib) if lib else None
    p = subprocess.run(cmd, capture_output=True, text=True, env=env)
    row = {"rc": p.returncode, "wall_s": round(time.time() - t0, 1)}
    if log is not None:
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(p.stdout + p.stderr)
    m = _SUMMARY.search(p.stdout)
    if m:
        for kv in m.group(1).split():
            k, v = kv.split("=", 1)
            # Not every field is numeric: the line also carries the strategy and cache-policy
            # names, so a value that will not parse is kept verbatim rather than aborting the
            # run's row (and, through the pool, the whole sweep).
            try:
                row[k] = float(v) if ("." in v or "nan" in v or "inf" in v or "e" in v) else int(v)
            except ValueError:
                row[k] = v
    else:
        row["error"] = (p.stderr or p.stdout)[-400:].replace("\n", " | ")
    return row
