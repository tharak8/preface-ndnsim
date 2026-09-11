#!/bin/sh
# The remaining campaign, in cost order: everything the short paper's figures need first, then
# tab:worlds, which is one table and by far the largest sweep.
#
# Each stage is preceded by a one-run smoke test at a short horizon. A whole stage dying on its
# first result -- which is what a bad SUMMARY field did once -- otherwise costs however long it
# takes anyone to notice.
cd "$(dirname "$0")"
export PREFACE_BIN="$PWD/bin/sim-v3"
set -x

python3 run_curves.py --workers 50                                  || exit 1
python3 calibrate.py cache_lru --calSlots=4000 --workers 50         || exit 1
python3 run_grid.py cache_lru --arms proposed fresh la --workers 50 || exit 1
python3 run_grid.py skew gamma --workers 50                         || exit 1
python3 run_caching.py --workers 50                                 || exit 1
python3 run_worlds.py --workers 50                                  || exit 1
echo "=== CAMPAIGN COMPLETE ==="
