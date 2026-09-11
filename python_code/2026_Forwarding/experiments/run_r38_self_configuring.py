"""R38 -- the fully self-configuring system, end to end.

Referee M2: "the evaluation that produces the headline numbers is an
oracle-parameter, oracle-price evaluation, and the one evaluation of the
deployable configuration shows the advantage largely disappearing."

The charge is correct and understates the problem. Until DUAL_ONLINE existed,
*no* configuration in this codebase ran an online price: Section X-K's learned
policy estimates (n_i, d_i, rho_c) online but still receives a lambda produced
by offline bisection over completed runs. So the deployable system -- online
parameters AND online price, no oracle anywhere -- had never been simulated.

This runs the 2x2 that decomposes the loss:

    oracle params + offline price   the paper's headline configuration
    learned params + offline price  Section X-K
    oracle params + online price    isolates the controller alone
    learned params + online price   the deployable system

FRESH is carried through the same 2x2 so every comparison stays like-for-like:
a self-configuring PreFACE must be judged against a self-configuring baseline,
not against an oracle one. All arms are held to the same energy target, the
offline arms by bisection and the online arms by the controller, so the
comparison is matched-energy by construction rather than by calibration.
"""
from __future__ import annotations

import numpy as np

from preface.config import forwarding_suite
from preface.engine import FRESH, LA, LEARNED, LEARNED_FRESH_WEIGHTING, ORACLE

from .common import write_csv
from .common_rev import agg, calibrate_parallel, run_many, world_factory

N_WORLDS = 20
N_SEEDS = 3
TARGET_ENERGY = 2.0
HORIZONS = [20_000, 500_000]     # nominal, and Section X-K's long horizon
METRICS = ("SAT", "HR", "J_norm", "mean_energy")

# (label, policy, price_online, extra config overrides)
#
# Run under RETENTION="lu" -- Eq. (11) -- because that is the rule the paper's
# headline figures are quoted under. The suite default is "lru", and running
# the default here is what made the abstract's margin disagree with X-A's.
#
# The self-configuring arms carry the remedies of Remark 8 as well as the
# online price, since a deployment would: the price alone leaves the
# identifiability feedback untreated. FRESH gets the same remedies, so the
# like-for-like comparison stays like-for-like.
EPS = dict(EXPLORE="epsilon")
ARMS = [
    ("preface_oracle_offline",     ORACLE,                  False, {}),
    ("preface_learned_offline",    LEARNED,                 False, {}),
    ("preface_oracle_online",      ORACLE,                  True,  {}),
    ("preface_learned_online",     LEARNED,                 True,  {}),
    ("preface_learned_online_eps", LEARNED,                 True,  EPS),
    ("fresh_oracle_offline",     FRESH,                   False, {}),
    ("fresh_learned_online",     LEARNED_FRESH_WEIGHTING, True,  {}),
    ("fresh_learned_online_eps", LEARNED_FRESH_WEIGHTING, True,  EPS),
    # reference floor: LA has no budget, no belief, no demand weight, but it
    # probes every producer once per period and so never starves its own
    # estimates. Carried here because it currently outscores the learned
    # policy, which the paper has to either explain or fix (item 2c).
    ("la_reference",             LA,                      False, {}),
]


def main():
    base = forwarding_suite()
    acc: dict = {}

    for T in HORIZONS:
        cfg_T = base.with_(T_SLOTS=T, RETENTION="lu")
        for w in range(N_WORLDS):
            world = world_factory(cfg_T, w)
            # offline arms need a price; calibrate on the same horizon they run at
            lam = {}
            for pol in (ORACLE, FRESH, LEARNED):
                lam[pol.name] = calibrate_parallel(cfg_T, world, pol, TARGET_ENERGY)

            tasks, index = [], []
            for label, pol, price_online, over in ARMS:
                if price_online:
                    cfg = cfg_T.with_(DUAL_ONLINE=True, DUAL_TARGET=TARGET_ENERGY,
                                      DUAL_STEP_MODE="sqrt", DUAL_STEP0=0.05, **over)
                elif pol is LA:
                    cfg = cfg_T.with_(**over)          # LA has no price to set
                else:
                    cfg = cfg_T.with_(LAM=lam[pol.name], **over)
                for s in range(N_SEEDS):
                    tasks.append((cfg, world, pol, s))
                    index.append(label)
            res = run_many(tasks)

            grouped: dict = {}
            for k, out in zip(index, res):
                grouped.setdefault(k, []).append(out)
            for label, *_ in ARMS:
                for met in METRICS:
                    acc.setdefault((T, label, met), []).append(
                        float(np.mean([o[met] for o in grouped[label]])))
            print(f"T={T} world {w} done", flush=True)

    rows = []
    for T in HORIZONS:
        print(f"\n=== horizon {T:,} slots, {N_WORLDS} populations ===")
        print(f"{'arm':<24} {'SAT':>16} {'HR':>16} {'J_norm':>16} {'energy':>7}")
        for label, *_ in ARMS:
            cells = []
            for met in ("SAT", "HR", "J_norm"):
                m, se, ci = agg(acc[(T, label, met)])
                cells.append(f"{m:>9.4f}+/-{ci:<5.4f}")
            e = float(np.mean(acc[(T, label, "mean_energy")]))
            print(f"{label:<24} " + " ".join(cells) + f" {e:>7.3f}")
            row = [T, label]
            for met in METRICS:
                row += list(agg(acc[(T, label, met)]))
            rows.append(row)

        # the two comparisons that matter
        for lo, hi, name in (("fresh_oracle_offline", "preface_oracle_offline", "headline (both oracle/offline)"),
                             ("fresh_learned_online", "preface_learned_online", "deployable, price only"),
                             ("fresh_learned_online_eps", "preface_learned_online_eps", "deployable, price+explore"),
                             ("la_reference", "preface_learned_online_eps", "deployable vs LA reference")):
            for met in ("SAT", "HR", "J_norm"):
                a = np.array(acc[(T, hi, met)]); b = np.array(acc[(T, lo, met)])
                d = a - b
                _, _, ci = agg(d)
                sig = "resolved" if abs(d.mean()) > ci else "NOT resolved"
                print(f"  {name:<38} {met:<7} {100*(a.mean()/b.mean()-1):>+7.2f}%  "
                      f"diff {d.mean():>+8.4f} +/-{ci:.4f}  {sig}")

    headers = ["X_horizon", "X_arm"]
    for met in METRICS:
        headers += [f"Y_{met}", f"Y_{met}_error", f"Y_{met}_ci95"]
    write_csv("forwarding/2026_1forwarding_self_configuring.csv", headers, rows)


if __name__ == "__main__":
    main()
