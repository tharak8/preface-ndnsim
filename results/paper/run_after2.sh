#!/bin/sh
# The gamma axis's last point: the released CSV carries X=0.12 and the first sweep grid stopped
# at 0.1, so the pivot refused to write a column it could not fill from ndnSIM.
cd "$(dirname "$0")"
while pgrep -f 'run_all.sh|run_worlds.py|run_caching.py|run_grid.py|run_curves.py' > /dev/null; do sleep 60; done
export PREFACE_BIN="$PWD/bin/sim-v4"
python3 run_grid.py gamma --workers 50 && echo "=== gamma 0.12 done ==="
