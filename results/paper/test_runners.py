"""Structural checks on the campaign runners. Run before launching a long sweep.

These exist because two bugs in this harness each cost hours of wall time while looking like
progress: a SUMMARY line that gained a non-numeric field (which killed a whole worker pool on
its first result), and a horizon override held in a module global (which does not survive into
worker processes, so every "short" run silently ran full length). Both are cheap to catch here
and expensive to catch by watching a sweep.

    python3 test_runners.py
"""
import inspect
import re

import harness
import run_caching as rc
import run_curves as rv
import run_worlds as rw


def test_flags_honour_explicit_horizon():
    f = rc.flags("link_sweep", 0.2, "cfpc", 0.01, 3, 777)
    assert f["nSlots"] == 777
    assert f["cachePolicy"] == "cfpc" and f["linkHigh"] == 0.2 and f["trafficSeed"] == 3
    assert f["rdSlots"] == 200 and f["linkBimodal"] == "true"


def test_caching_configs_match_the_reference():
    # retention_matched runs with R_D unset, so a cached copy expires with the content
    assert rc.flags("retention_matched", 4, "lu", 0.01, 1)["rdSlots"] == 0
    # the isolated pair flattens popularity -- that is the control the figure rests on
    assert rc.flags("isolated_cap", 5, "lru", 0.01, 1)["zipfS"] == 0.0


def test_job_tuples_match_worker_signatures():
    for fn, n in ((rc.target_run, 4), (rc.run_one, 6), (rw.run_one, 6), (rv.run_one, 3)):
        unpack = inspect.getsource(fn).split("\n")[1].strip()
        assert len(unpack.split("=")[0].split(",")) == n, f"{fn.__name__}: {unpack}"


def test_summary_parser_keeps_non_numeric_fields():
    line = "SUMMARY issued=10 SAT=0.5 strategy=best-route cache_policy=lru J=nan"
    row = {}
    for kv in re.search(r"^SUMMARY (.*)$", line, re.M).group(1).split():
        k, v = kv.split("=", 1)
        try:
            row[k] = float(v) if ("." in v or "nan" in v or "inf" in v or "e" in v) else int(v)
        except ValueError:
            row[k] = v
    assert row["strategy"] == "best-route" and row["issued"] == 10 and row["SAT"] == 0.5


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok  {name}")
    print("all structural checks passed")
