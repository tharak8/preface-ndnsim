"""As evaluate.py (one probe per minislot, common period, ndnSIM's in-slot clock) on the wide
channel: links in [0.01, 0.8], the population of the paper's 'cap_long' row, at R_D = T_D. No
ndnSIM runs here, so the reference is the simulation. One lambda for every point (0.0055).

    python3 evaluate_wide.py [--report]
"""
import csv, sys
from concurrent.futures import ProcessPoolExecutor
import evaluate as E

KS = [1, 2, 3, 4, 6, 8, 10]; LAM = 0.0055

def one(job):
    K, rule = job
    return E.run("cap_long", K, rule, LAM, seed=K + 50 * E.RULES[rule])

if __name__ == "__main__":
    if "--report" in sys.argv:
        E.report(list(csv.DictReader(open(E.HERE / "results_wide.csv")))); sys.exit()
    with ProcessPoolExecutor(max_workers=14) as pool:
        rows = list(pool.map(one, [(K, r) for K in KS for r in E.RULES]))
    with open(E.HERE / "results_wide.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    E.report(rows)
