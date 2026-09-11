"""C_H=0 isolation: no cache at all, so SAT is purely the forwarding path
(served = requests aggregated behind fetched episodes). Separates "does the
threshold/probe machinery match" from "does the cache match"."""
import csv, json, re, subprocess, sys, math, statistics as st
sys.path.insert(0, "/Users/tharak/ndnSIM/python_code/2026_Forwarding")
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from preface.config import forwarding_suite
from preface.world import make_world
from preface.engine import run_simulation, ORACLE, FRESH

BIN = "/Users/tharak/ndnSIM/ns-3/build/src/ndnSIM/examples/ns3.35-ndn-preface-simulation-debug"
LAM = {"proposed": 1.5930, "fresh": 12.2131}
BASE = dict(nProducers=50, nConsumers=200, gamma=0.05, zipfS=0.8,
            slotMs=10, tdSlots=40, nSlots=2000, probeBudget=5, cacheSize=0)

def ndnsim(job):
    arm, seed = job
    cmd = [BIN] + [f"--{k}={v}" for k, v in BASE.items()]
    cmd += [f"--lambda={LAM[arm]}", f"--demandWeighted={'true' if arm=='proposed' else 'false'}",
            f"--rngRun={seed}"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    m = re.search(r"^SUMMARY (.*)$", p.stdout, re.M)
    row = {"arm": arm, "seed": seed, "rc": p.returncode}
    if m:
        for kv in m.group(1).split():
            k, v = kv.split("="); row[k] = float(v)
    return row

def pyrun(job):
    arm, s = job
    cfg = forwarding_suite(T_SLOTS=2000, C_H=0)
    w = make_world(cfg, np.random.default_rng(1000 + s))
    o = run_simulation(cfg.with_(LAM=LAM[arm]), w, ORACLE if arm == "proposed" else FRESH, seed=s)
    return dict(arm=arm, seed=s, **{k: o[k] for k in ("SAT","HR","issued","served","hits",
                "episodes_started","episodes_fetched","episodes_gave_up","mean_energy","mean_delay","energy_spent")})

if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=20) as pool:
        ns = list(pool.map(ndnsim, [(a, s) for a in ("proposed","fresh") for s in range(1, 11)]))
    py = [pyrun((a, s)) for a in ("proposed","fresh") for s in range(30)]
    json.dump({"ndnsim": ns, "python": py}, open("/Users/tharak/ndnSIM/results/matched_check_v2/ch0_isolation.json","w"), indent=1)

    def ms(rows, f):
        v=[r[f] for r in rows]; return st.mean(v), st.stdev(v)/math.sqrt(len(v))
    print("C_H=0 (cache disabled) -- SAT is pure forwarding")
    for arm in ("proposed","fresh"):
        P=[r for r in py if r["arm"]==arm]; N=[r for r in ns if r["arm"]==arm and r["rc"]==0]
        print(f"-- {arm} (python n={len(P)}, ndnSIM n={len(N)})")
        for pf, nf in (("SAT","SAT"),("issued","issued"),("episodes_started","episodes_started"),
                       ("episodes_fetched","episodes_fetched"),("episodes_gave_up","episodes_gave_up"),
                       ("energy_spent","probes"),("mean_energy","mean_energy_per_slot"),
                       ("mean_delay","mean_delay_slots")):
            pm,pe=ms(P,pf); nm,ne=ms(N,nf)
            d=nm-pm; se=math.hypot(pe,ne)
            print(f"   {pf:>18}: python {pm:10.4f} +-{pe:7.4f} | ndnSIM {nm:10.4f} +-{ne:7.4f} | "
                  f"diff {d:+9.4f} ({'sig' if abs(d)>1.96*se else 'n.s.'}) {d/pm*100 if pm else 0:+7.1f}%")
