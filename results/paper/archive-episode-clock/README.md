# The episode-clock campaign (archived 2026-10-28)

Everything here was produced by bin/sim-v6, whose forwarder counted an item's residual freshness
from the request that opened its episode. On 2026-10-28 the forwarder, the producers and both
scenarios were changed to count it from the producer's publication at the period boundary
(Eq. rtof; `--freshnessClock=publication`, the default from sim-v7), and the fixed-lambda sweeps
(producers, producers_fixedratio, skew, gamma) were made energy-matched: lambda bisected per
(point, arm) to the nominal energy, as fig:energy and fig:cache already were. Every campaign was
then re-run from scratch in results/paper/.

`--freshnessClock=episode` on sim-v7 reproduces sim-v6 SUMMARY line for SUMMARY line
(check_clock.py legacy). These files are kept, unmodified, as the record of those results.
- orphan-data/2026_1forwarding_HR_cache.csv: an old fig:cache HR series no generator writes and no draft plots; removed from data/ 2026-10-29 because make_numbers' model-error scan counted it.
