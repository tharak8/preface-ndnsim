#!/bin/sh
# The three top-ups, run directly rather than behind a wait loop.
#
# The previous version had each of these poll `pgrep -f 'run_worlds.py|...'` until the campaign
# finished. That deadlocks: pgrep's own argv contains the pattern, so every waiter saw the other
# waiters' pgrep processes and none ever started. Sequencing them here needs no polling at all.
cd "$(dirname "$0")"
export PREFACE_BIN="$PWD/bin/sim-v4"
set -x
python3 run_curves.py --workers 50   || exit 1   # baselines, now with measured delay
python3 run_grid.py gamma --workers 50 || exit 1 # the released grid's last point, 0.12
python3 run_worlds.py --workers 50   || exit 1   # budget1 + nominal_lu populations
echo "=== TOP-UPS COMPLETE ==="
