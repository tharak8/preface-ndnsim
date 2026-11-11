# The B = 5 campaign (archived 2026-10-23)

Everything here was produced under the earlier model, in which the edge router could make up to
B = 5 probes per slot (one per producer), the caching suite up to 50. On 2026-10-23 the system
model was fixed at **one transmission per minislot** (B = 1, plus a radio gate on the router that
holds the stock NFD strategies to the same rate; `--radioCap`, sim-v6), and every campaign was
re-run from scratch in `results/paper/`.

These files are kept, unmodified, as the record of the B = 5 results. The binaries that produced
them (bin/sim-v2..v5) link the shared ndnSIM library in ns-3/build/lib and no longer run against
the rebuilt one; reproduce them from the git history before that date.
