#!/bin/sh
# B5 (2026-11-14): the whole ndnSIM campaign on the system model's common period
# (--stagger=false is now the scenario default), with the retention suite's LU/CALU also run
# on estimated demand (--csRho=estimated) and calibration averaged over 3 seeds at 8000 slots.
# The staggered-phase outputs are in archive-stagger/. Do not rebuild ns-3 while this runs:
# the binaries in bin/sim-v11 link the shared ndnSIM library in ns-3/build/lib.
cd "$(dirname "$0")"
export PREFACE_BIN="$PWD/bin/sim-v11/ns3.35-ndn-preface-simulation-optimized"
export PREFACE_CONTENTION_BIN="$PWD/bin/sim-v11/ns3.35-ndn-preface-contention-optimized"
W=54
set -x
python3 test_runners.py || exit 1
python3 calibrate.py nominal energy cache cache_lru mcrank producers producers_fixedratio skew gamma --workers $W || exit 1
echo "=== B5 CALIBRATION COMPLETE ==="
python3 - <<'PY' || exit 1
import json, re
from pathlib import Path
t = json.loads(Path("lambda.json").read_text())
p, f = t["nominal:0.4:proposed"], t["nominal:0.4:fresh"]
h = Path("harness.py"); s = h.read_text()
new = f'LAM_FIXED = {{"proposed": {p:.4f}, "fresh": {f:.4f}, "la": 2.0}}'
s, n = re.subn(r'^LAM_FIXED = \{.*\}$', new, s, flags=re.M)
assert n == 1
h.write_text(s)
print("LAM_FIXED <-", new)
PY
python3 run_grid.py energy producers producers_fixedratio skew gamma cache cache_lru mcrank mcrank_worlds --workers $W || exit 1
python3 run_curves.py --workers $W                                   || exit 1
mkdir -p delay_percentiles && cp curves_runs.csv delay_percentiles/curves_runs.csv
python3 run_stopping.py --workers $W                                 || exit 1
python3 run_worlds.py --workers $W                                   || exit 1
python3 run_linkcorr.py --workers $W                                 || exit 1
python3 run_caching.py --workers $W                                  || exit 1
python3 run_caching_explore.py --workers $W                          || exit 1
python3 run_caching_skew.py --workers $W                             || exit 1
python3 run_caching_xi.py --workers $W                               || exit 1
python3 run_nominal_satd.py --workers $W                             || exit 1
python3 run_learned.py --workers $W                                  || exit 1
python3 run_shared_lambda.py --workers $W                            || exit 1
python3 run_burst.py --workers $W                                    || exit 1
python3 run_wake.py --workers $W                                     || exit 1
echo "=== B5 CAMPAIGN COMPLETE ==="
