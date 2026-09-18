# Pre-pass-2 attempt (Aug 27 2026) — do not compare against

The 64 rows in `full_sweeps.csv` here are the aborted first attempt at the full-scale grid.
Every one has `crashed=True` (the NFD PIT assertion, since resolved — see
`docs/CORRECTNESS.md` pass 2), the run was killed at ~23 minutes with 0 of 520 combos
complete, and the columns are the old tracer-derived metrics that measure different
quantities from `preface/engine.py`'s. Kept only as the record of what the pre-fix state was.

Moved aside so a rerun of `run_full_grid.py` starts clean: its resume logic would otherwise
read these as exhausted retry attempts and skip those combos, and append new-schema rows
under the old header.
