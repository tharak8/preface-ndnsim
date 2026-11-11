#!/bin/sh
# Wait for run_b2.sh, set harness.LAM_FIXED from its nominal lambdas, then run stage 2.
cd "$(dirname "$0")"
while pgrep -f run_b2.sh > /dev/null; do sleep 60; done
grep -q "B2 CALIBRATION COMPLETE" b2_calibrate.log || { echo "calibration did not complete"; exit 1; }
python3 - <<'PY' || exit 1
import json, re
from pathlib import Path
t = json.loads(Path("lambda.json").read_text())
p, f = t["nominal:0.4:proposed"], t["nominal:0.4:fresh"]
h = Path("harness.py"); s = h.read_text()
new = f'LAM_FIXED = {{"proposed": {p:.4f}, "fresh": {f:.4f}, "la": 2.0}}'
s, n = re.subn(r'^LAM_FIXED = \{.*\}$', new, s, flags=re.M)
assert n == 1
