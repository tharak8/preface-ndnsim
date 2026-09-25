"""Generate preface-numbers.tex: every prose number the ndnSIM results determine.

Section VII quotes roughly a hundred numbers as literal text. They are not in the figure data
path, so regenerating a figure leaves the sentence beside it stating the old simulator's value
-- the single most likely way for this substitution to end up self-contradictory. Every such
number is emitted here as a macro instead, so text and figures move together.

Macros are named \prefaceN<Thing>. A number the ndnSIM campaign does not determine (the learning
subsection, the analytical predictions) is deliberately absent: those stay literal in the
manuscript and are labelled there as reference-model output.

    python3 make_numbers.py     # -> python_code/2026_Forwarding/results/preface-numbers.tex
"""
from __future__ import annotations

import csv
import statistics as st
from collections import defaultdict

from harness import OUT, REPO, SEEDS, WORLD_SEEDS, arm_label
from spec import BUDGET_LEVELS

DATA = REPO / "python_code" / "2026_Forwarding" / "data"
OUTTEX = REPO / "python_code" / "2026_Forwarding" / "results" / "preface-numbers.tex"

macros: dict[str, str] = {}


def put(name, value, fmt="{:.3f}"):
    macros[name] = fmt.format(value) if isinstance(value, float) else str(value)


def load(path, keyfn):
    by = defaultdict(list)
    if not path.exists():
        return by
    for r in csv.DictReader(open(path)):
        if r.get("rc") == "0":
            by[keyfn(r)].append(r)
    return by


def mean(rows, field):
    vals = [float(r[field]) for r in rows if r.get(field) not in (None, "", "nan")]
    return st.mean(vals) if vals else float("nan")


def main():
    runs = load(OUT / "runs.csv", lambda r: (r["figure"], r["X"], r["arm"]))
    nom_sat_raw: dict[str, float] = {}

    # --- the nominal operating point: the energy sweep at B=5, which is the suite default ---
    for arm, tag in (("proposed", "Preface"), ("fresh", "Fresh"), ("la", "La")):
        rows = runs.get(("energy", "5", arm), [])
        if not rows:
            continue
        nom_sat_raw[tag] = mean(rows, "SAT")
        put(f"nomSAT{tag}", nom_sat_raw[tag])
        put(f"nomHR{tag}", mean(rows, "HR"))
        put(f"nomRToF{tag}", mean(rows, "RToF"), "{:.1f}")
        # Two delays, over two populations of deliveries, and the paper reports both.
        #
        # mean_delay_slots is a fetch-only accumulator divided by `served`, which counts cache
        # hits (ndn-preface-simulation.cpp: only EpisodeEnd::FETCHED touches it), so it is delay
        # per SERVED REQUEST with a hit entering as an exact zero. The p50/p95/p99 fields
        # beside it come from delaySamples, populated in that same branch, so they are per
        # FETCH. Quoting the two together as one distribution is what made the reported mean
        # (0.46) fall below the reported median (0.69), which no nonnegative right-skewed
        # distribution can do. Dividing back by the served-hit fraction recovers the fetch
        # mean, exactly rather than approximately, and puts it on the percentiles' population.
        put(f"nomDelay{tag}", mean(rows, "mean_delay_slots"))
        hit_frac = [float(r["hits"]) / float(r["served"]) for r in rows if float(r["served"])]
        if hit_frac and max(hit_frac) < 1.0:
            fetch = [float(r["mean_delay_slots"]) / (1.0 - float(r["hits"]) / float(r["served"]))
                     for r in rows if float(r["served"])]
            put(f"nomFetchDelay{tag}", sum(fetch) / len(fetch))
        put(f"nomEnergy{tag}", mean(rows, "mean_energy_per_slot"), "{:.2f}")
    if ("energy", "5", "proposed") in runs and ("energy", "5", "fresh") in runs:
        gap = mean(runs[("energy", "5", "proposed")], "SAT") - mean(runs[("energy", "5", "fresh")], "SAT")
        put("nomSATgap", gap)

    # the same nominal comparison read off the single-population sweeps, which is what the
    # figures plot and what the population figures are contrasted against
    for metric in ("SAT", "HR", "RToF"):
        pa, fr = runs.get(("energy", "5", "proposed")), runs.get(("energy", "5", "fresh"))
        if pa and fr:
            a, b = mean(pa, metric), mean(fr, metric)
            if b:
                put(f"oneWorld{metric}Rel", 100.0 * (a - b) / b, "{:.1f}")

    # --- the energy axis: PreFACE's advantage over FRESH, relative, at each end ---
    def adv(fig, x, metric):
        pa, fr = runs.get((fig, str(x), "proposed")), runs.get((fig, str(x), "fresh"))
        if not pa or not fr:
            return None
        a, b = mean(pa, metric), mean(fr, metric)
        return 100.0 * (a - b) / b if b else None

    for x, tag in ((1, "Bone"), (10, "Bten")):
        # "RToF" is the run field holding J per issued request, the scale (21) defines the
        # objective on; it is emitted as advJ* because that is what the paper calls it.
        for metric, mtag in (("SAT", "SAT"), ("HR", "HR"), ("RToF", "J")):
            v = adv("energy", x, metric)
            if v is not None:
                put(f"adv{mtag}{tag}", v, "{:.1f}")
    if adv("energy", 1, "SAT") is not None and adv("energy", 10, "SAT") is not None:
        put("advDecaySAT", adv("energy", 1, "SAT") - adv("energy", 10, "SAT"), "{:.1f}")
    put("nBudgets", 10)

    # --- the skew control: the advantage at the two skews Section X-D quotes ---
    for x, tag in (("0.8", "SEight"), ("1.5", "SOneFive")):
        for metric, mtag in (("SAT", "SAT"), ("HR", "HR")):
            v = adv("skew", x, metric)
            if v is not None:
                put(f"skew{tag}{mtag}Rel", v, "{:.1f}")
    # is the trend monotone in skew? the caption claimed it was
    _sk = [(float(x), adv("skew", x, "SAT")) for x in ("0.0", "0.2", "0.4", "0.6", "0.8", "1.0", "1.2", "1.5")]
    _sk = [(x, v) for x, v in _sk if v is not None]
    if _sk:
        put("skewAdvLo", min(v for _, v in _sk), "{:.1f}")
        put("skewAdvHi", max(v for _, v in _sk), "{:.1f}")
        put("skewAdvArgHi", max(_sk, key=lambda t: t[1])[0], "{:g}")

    # --- delivered freshness per *served* request, the alternative normalization X-A points at ---
    for arm, tag in (("proposed", "Preface"), ("fresh", "Fresh"), ("la", "La")):
        rows = runs.get(("energy", "5", arm))
        if rows:
            vals = [float(r["J"]) / float(r["served"]) for r in rows if float(r["served"])]
            if vals:
                put(f"nomServed{tag}", st.mean(vals), "{:.1f}")

    # --- where PreFACE stops leading as the catalogue grows (the paper's operating boundary) ---
    for metric, tag in (("SAT", "SAT"), ("RToF", "RToF")):
        cross = None
        for x in [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]:
            p, f = runs.get(("producers", str(x), "proposed")), runs.get(("producers", str(x), "fresh"))
            if p and f and mean(p, metric) < mean(f, metric):
                cross = x
                break
        if cross:
            put(f"cross{tag}Producers", cross)

    # --- fig:cache: the same axis under both retention rules, which is the coupling claim ---
    def hr_at(fig, x, arm):
        rows = runs.get((fig, str(x), arm))
        return mean(rows, "HR") if rows else None

    for fig, tag in (("cache", "Lu"), ("cache_lru", "Lru")):
        lo, hi = hr_at(fig, 1, "proposed"), hr_at(fig, 10, "proposed")
        flo, fhi = hr_at(fig, 1, "fresh"), hr_at(fig, 10, "fresh")
        if None in (lo, hi, flo, fhi):
            continue
        put(f"cacheAdvOne{tag}", 100.0 * (lo - flo) / flo, "{:.1f}")
        put(f"cacheAdvTen{tag}", 100.0 * (hi - fhi) / fhi, "{:.1f}")
        put(f"cacheHROne{tag}Preface", lo, "{:.4f}")
        put(f"cacheHROne{tag}Fresh", flo, "{:.4f}")
    # what changing the retention rule alone does to each arm at one cache slot
    for arm, tag in (("proposed", "Preface"), ("fresh", "Fresh")):
        a, b = hr_at("cache_lru", 1, arm), hr_at("cache", 1, arm)
        if a and b:
            put(f"cacheRuleMult{tag}", b / a, "{:.2f}")
    # the SAT advantage range the caption quotes, over the plotted capacities
    sats = []
    for x in [1, 2, 5, 10, 15, 20, 30]:
        p_, f_ = runs.get(("cache", str(x), "proposed")), runs.get(("cache", str(x), "fresh"))
        if p_ and f_:
            a, b = mean(p_, "SAT"), mean(f_, "SAT")
            if b:
                sats.append(100.0 * (a - b) / b)
    if sats:
        put("cacheSATLo", min(sats), "{:.1f}")
        put("cacheSATHi", max(sats), "{:.1f}")

    # the price the smallest cache needs to hold the same energy, against the nominal one
    import json as _json
    lampath = OUT / "lambda.json"
    if lampath.exists():
        lam = _json.loads(lampath.read_text())
        if "cache:1:proposed" in lam and "cache:10:proposed" in lam:
            put("cacheLamOne", lam["cache:1:proposed"], "{:.2f}")
            put("cacheLamTen", lam["cache:10:proposed"], "{:.2f}")
            put("cacheLamRatio", lam["cache:1:proposed"] / lam["cache:10:proposed"], "{:.1f}")

    # --- the catalogue axis: relative leads and the interpolated crossings ---
    def relgap(fig, x, metric):
        pa, fr = runs.get((fig, str(x), "proposed")), runs.get((fig, str(x), "fresh"))
        if not pa or not fr:
            return None
        a, b = mean(pa, metric), mean(fr, metric)
        return 100.0 * (a - b) / b if b else None

    PRODX = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
    hr = [(x, relgap("producers", x, "HR")) for x in PRODX]
    hr = [(x, v) for x, v in hr if v is not None]
    if hr:
        put("prodHRTen", dict(hr)[10], "{:.1f}")
        put("prodHRHundred", dict(hr)[100], "{:.1f}")
        lo = min(hr, key=lambda t: t[1])
        put("prodHRMin", lo[1], "{:.1f}")
        put("prodHRMinAt", lo[0])
    sat = [(x, relgap("producers", x, "SAT")) for x in PRODX]
    sat = [(x, v) for x, v in sat if v is not None]
    if sat:
        put("prodSATTen", dict(sat)[10], "{:.1f}")
        put("prodSATHundred", abs(dict(sat)[100]), "{:.1f}")
        # linear interpolation between the bracketing points, as the paper quotes it
        for metric, tag in (("SAT", "SAT"), ("RToF", "J")):
            pts = [(x, relgap("producers", x, metric)) for x in PRODX]
            pts = [(x, v) for x, v in pts if v is not None]
            cross = None
            for (x0, v0), (x1, v1) in zip(pts, pts[1:]):
                if v0 > 0 >= v1:
                    cross = x0 + (x1 - x0) * v0 / (v0 - v1)
                    break
            if cross:
                put(f"prodCross{tag}", cross, "{:.1f}")

    # --- the skew control and the demand-rate boundary ---
    def rel(fig, x, metric):
        pa, fr = runs.get((fig, x, "proposed")), runs.get((fig, x, "fresh"))
        if not pa or not fr:
            return None
        a, b = mean(pa, metric), mean(fr, metric)
        return 100.0 * (a - b) / b if b else None

    v = rel("skew", "0.0", "SAT")
    if v is not None:
        put("skewZeroSAT", v, "{:.1f}")
        # at s=0 the demand weight is a constant and folds into lambda, so the two rules should
        # coincide -- the hit rates are the direct check on that reduction
        pa, fr = runs.get(("skew", "0.0", "proposed")), runs.get(("skew", "0.0", "fresh"))
        put("skewZeroHRPreface", mean(pa, "HR"), "{:.4f}")
        put("skewZeroHRFresh", mean(fr, "HR"), "{:.4f}")
        put("skewZeroHRGap", abs(mean(pa, "HR") - mean(fr, "HR")), "{:.4f}")

    GAMX = ["0.01", "0.02", "0.03", "0.04", "0.05", "0.06", "0.08", "0.1"]
    pts = [(float(x), rel("gamma", x, "SAT")) for x in GAMX]
    pts = [(x, v) for x, v in pts if v is not None]
    if pts:
        put("gammaLowAdv", pts[0][1], "{:.1f}")
        put("gammaHighAdv", pts[-1][1], "{:.1f}")
        for (x0, v0), (x1, v1) in zip(pts, pts[1:]):
            if v0 < 0 <= v1:
                put("gammaCross", x0 + (x1 - x0) * (-v0) / (v1 - v0), "{:.3f}")
                put("gammaCrossLoad", 200 * (x0 + (x1 - x0) * (-v0) / (v1 - v0)), "{:.1f}")
                break

    # --- fig:mcrank's mechanism numbers ---
    # Read back from the published CSV, not recomputed from the raw probe counts: that file is
    # what the figure plots, so deriving the sentences from it makes text and figure agree by
    # construction rather than by both being computed the same way twice.
    mc = DATA / "2026_1forwarding_Mc_rank.csv"
    if mc.exists():
        rows = list(csv.DictReader(open(mc)))
        col = lambda c: {int(float(r["X_rank"])): float(r[c]) for r in rows}
        for level in BUDGET_LEVELS:
            pa, fr = col(f"Y_proposed_{level}"), col(f"Y_fresh_{level}")
            head = lambda c: st.mean(c[r] for r in range(1, 6))
            tail = lambda c: st.mean(c[r] for r in range(46, 51))
            L = level.capitalize()
            put(f"mcHeadRatio{L}", head(pa) / head(fr), "{:.2f}")
            put(f"mcFreshHeadTail{L}", head(fr) / tail(fr) if tail(fr) else float("nan"), "{:.2f}")
            put(f"mcAbandon{L}", sum(1 for r in range(1, 51) if pa[r] < 0.01 * head(pa)))
        import json
        prov = DATA / "PROVENANCE.json"
        if prov.exists():
            ex = json.loads(prov.read_text()).get("2026_1forwarding_Mc_rank.csv", {})
            dropped = ex.get("excluded_populations", {}).get("dropped_populations", [])
            put("mcWorlds", len(WORLD_SEEDS) - len(dropped))
            put("mcWorldsDropped", len(dropped))

    # --- fig:curves: PreFACE's frontier against the stock strategies ---
    curves = load(OUT / "curves_runs.csv", lambda r: (arm_label(r), r["X"]))
    if curves:
        def point(k):
            v = curves[k]
            jn = st.mean(float(r["J"]) / float(r["issued"]) for r in v if float(r["issued"]))
            return dict(E=mean(v, "mean_energy_per_slot"), SAT=mean(v, "SAT"),
                        SATd=mean(v, "SATd"),
                        HR=mean(v, "HR"), J=jn, delay=mean(v, "mean_delay_slots"))

        pac = sorted((point(k) for k in curves if k[0] == "preface"), key=lambda d: d["E"])
        br = sorted((point(k) for k in curves if k[0] == "best-route"), key=lambda d: d["E"])

        def interp(pts, e, field):
            """PreFACE's frontier read at BestRoute's energy, so the two are compared at equal
            cost rather than at whatever operating point each happens to sit on."""
            if not pts or e < pts[0]["E"] or e > pts[-1]["E"]:
                return None
            for a, b in zip(pts, pts[1:]):
                if a["E"] <= e <= b["E"]:
                    if b["E"] == a["E"]:
                        return a[field]
                    t = (e - a["E"]) / (b["E"] - a["E"])
                    return a[field] + t * (b[field] - a[field])
            return None

        for field, tag in (("J", "J"), ("HR", "HR"), ("SATd", "SATd")):
            gaps = []
            for p in br:
                v = interp(pac, p["E"], field)
                if v is not None and p[field]:
                    gaps.append(100.0 * (v - p[field]) / p[field])
            if gaps:
                put(f"curveGap{tag}Lo", min(gaps), "{:.0f}")
                put(f"curveGap{tag}Hi", max(gaps), "{:.0f}")
                put(f"curveGap{tag}Wins", sum(1 for g in gaps if g > 0))
                put(f"curveGap{tag}N", len(gaps))

        # What the deadline costs the persistence-only strategy: the share of its "served"
        # requests that arrive with the content already expired.
        if br:
            d0 = min(br, key=lambda d: abs(d["E"] - 3.2))
            put("brSATdShare", 100.0 * (1.0 - d0["SATd"] / d0["SAT"]), "{:.0f}")
            put("brSATd", d0["SATd"], "{:.3f}")
            put("paEqESATd", interp(pac, d0["E"], "SATd") or float("nan"), "{:.3f}")
        # PreFACE's own deliveries all beat the deadline, so its two satisfactions coincide.
        if pac:
            put("paSATdGapMax", max(abs(d["SAT"] - d["SATd"]) for d in pac), "{:.4f}")

        deployed = {k[0]: point(k) for k in curves if k[0] in ("multicast", "asf", "la")}
        if ("best-route", "10") in curves:
            d = point(("best-route", "10"))
            put("brEnergy", d["E"], "{:.2f}")
            put("brSAT", d["SAT"])
            put("brDelay", d["delay"], "{:.1f}")
            put("brJ", d["J"], "{:.1f}")
            # PreFACE's frontier read at BestRoute's own operating energy
            for f in ("SAT", "HR", "J"):
                v = interp(pac, d["E"], f)
                if v is not None:
                    put(f"paEqE{f}", v, "{:.3f}" if f != "J" else "{:.1f}")
            put("paEqEDelay", interp(pac, d["E"], "delay") or float("nan"), "{:.2f}")
        # the overlapping energy band, and each scheme's range of J and HR across it
        if br and pac:
            lo, hi = br[0]["E"], br[-1]["E"]
            put("curveBandLo", lo, "{:.2f}")
            put("curveBandHi", hi, "{:.2f}")
            for f, tag in (("HR", "HR"), ("J", "J")):
                bvals = [p[f] for p in br]
                pvals = [interp(pac, p["E"], f) for p in br]
                pvals = [v for v in pvals if v is not None]
                if bvals and pvals:
                    fmt = "{:.3f}" if f == "HR" else "{:.1f}"
                    put(f"curveBr{tag}Lo", min(bvals), fmt)
                    put(f"curveBr{tag}Hi", max(bvals), fmt)
                    put(f"curvePa{tag}Lo", min(pvals), fmt)
                    put(f"curvePa{tag}Hi", max(pvals), fmt)
            # does PreFACE lead on SAT anywhere in the band?
            wins = sum(1 for p in br
                       if (interp(pac, p["E"], "SAT") or 0) > p["SAT"])
            put("curveSATWins", wins)

        # the abstract's BestRoute comparison, stated the way it reads there
        if ("best-route", "10") in curves and pac:
            d = point(("best-route", "10"))
            pa_sat = interp(pac, d["E"], "SAT")
            if pa_sat is not None and d["SAT"]:
                put("brSATShortfall", 100.0 * (d["SAT"] - pa_sat) / d["SAT"], "{:.0f}")
            nom = runs.get(("energy", "5", "proposed"))
            if nom:
                put("brEnergyRatio", d["E"] / mean(nom, "mean_energy_per_slot"), "{:.1f}")

        # the satisfaction deficit against BestRoute, at every budget BestRoute reaches.
        # There is no crossing on this metric: the sign never changes, so the paper reports
        # the range rather than a boundary.
        gaps, br_sats = [], []
        for k in curves:
            if k[0] != "best-route":
                continue
            d = point(k)
            v = interp(pac, d["E"], "SAT")
            if v is not None and d["SAT"]:
                gaps.append(100.0 * (v - d["SAT"]) / d["SAT"])
                br_sats.append(d["SAT"])
        if gaps:
            put("curveSATGapLo", abs(max(gaps)), "{:.1f}")   # smallest shortfall
            put("curveSATGapHi", abs(min(gaps)), "{:.1f}")   # largest shortfall
            put("curveSATBrMin", min(br_sats), "{:.3f}")
        if pac:
            best = max(pac, key=lambda r: r["SAT"])
            put("curveSATMax", best["SAT"], "{:.3f}")
            put("curveSATMaxE", best["E"], "{:.2f}")

        for name, tag in (("multicast", "Mc"), ("asf", "Asf"), ("la", "LaPt")):
            if name in deployed:
                put(f"dep{tag}Energy", deployed[name]["E"], "{:.2f}")
                put(f"dep{tag}SAT", deployed[name]["SAT"])

    # --- tab:headline's SAT_D column ------------------------------------------------------
    # A policy whose delay sits far inside the deadline loses nothing to it, so SAT_D and SAT
    # coincide; BestRoute's do not, and that contrast is the point of carrying the column.
    #
    # SAT_D is only measured in the dedicated nominal_satd runs (5 seeds), while the rest of
    # the row comes from the energy sweep at B=5 (10 seeds). Publishing the two means straight
    # put SAT_D 0.0006 ABOVE SAT for two arms, which the definition forbids: SAT_D counts a
    # subset of what SAT counts. The seed sets, not the metrics, disagreed. So measure the
    # DEADLINE GAP (SAT - SAT_D) on the runs that carry both, and apply it to the row's own
    # SAT. The gap is the quantity the column exists to show, and the row stays on one run set.
    satd = OUT / "nominal_satd.csv"
    if satd.exists():
        rows = defaultdict(list)
        for r in csv.DictReader(open(satd)):
            if r["rc"] == "0":
                rows[r["arm"]].append(r)
        for arm, tag in (("proposed", "Preface"), ("fresh", "Fresh"), ("la", "La")):
            if rows[arm] and tag in nom_sat_raw:
                gap = mean(rows[arm], "SAT") - mean(rows[arm], "SATd")
                assert gap >= -1e-9, f"SAT_D exceeds SAT on {arm}: gap={gap}"
                put(f"nomSATd{tag}", nom_sat_raw[tag] - gap)
                put(f"nomSATdGap{tag}", gap, "{:.4f}")

    # --- run accounting, for the methods section ---
    put("nSeeds", len(SEEDS))
    put("nWorldsMcrankDrawn", len(WORLD_SEEDS))
    total = sum(1 for p in (OUT / "runs.csv", OUT / "worlds_runs.csv", OUT / "curves_runs.csv",
                            OUT / "caching_runs.csv") if p.exists()
                for _ in csv.DictReader(open(p)))
    put("nRunsTotal", total)

    # --- fig:retention: the paper's rule against the conventional ones ---
    cach = load(OUT / "caching_runs.csv", lambda r: (r["figure"], r["X"], r["rule"]))
    if cach:
        def hr(x, rule):
            rows = cach.get(("retention_matched", str(x), rule))
            return mean(rows, "HR") if rows else None

        for x, tag in ((1, "One"), (5, "Five"), (10, "Ten")):
            a, b = hr(x, "lu"), hr(x, "lru")
            if a is not None and b:
                put(f"luOverLru{tag}", 100.0 * (a - b) / b, "{:.1f}")
        # provisioning: the smallest store at which CALU matches LRU's hit rate at C_H=10
        target = hr(10, "lru")
        if target:
            for x in range(1, 11):
                v = hr(x, "calu")
                if v is not None and v >= target:
                    put("caluSlotsForLruTen", x)
                    put("caluProvisioning", 10.0 / x, "{:.1f}")
                    break
        # the five rules at the link ceiling the caching suite runs at
        for rule in ("lru", "lfu", "cfpc", "lu", "calu"):
            rows = cach.get(("link_sweep", "0.8", rule))
            if rows:
                put(f"retSAT{rule.capitalize()}", mean(rows, "SAT"))

    # --- tab:worlds: the between-population denominator the paper quotes claims in ---
    wpath = OUT / "worlds_runs.csv"
    if wpath.exists():
        import math
        wby = defaultdict(list)
        for r in csv.DictReader(open(wpath)):
            if r["rc"] == "0":
                wby[(r["config"], int(r["world"]), r["arm"])].append(r)
        wlds = sorted({k[1] for k in wby})

        def paired(cfg, metric):
            """PreFACE - FRESH per population, each arm first averaged over its seeds.

            `metric` is a run-field name, or a callable over the run row for a quantity
            that is not stored directly (J per joule, say). Taking a callable keeps
            derived metrics on the same pairing and the same between-population
            denominator as the stored ones, rather than growing a second code path.
            """
            fn = metric if callable(metric) else (lambda x: float(x[metric]))
            out = []
            for w in wlds:
                pa = [fn(x) for x in wby.get((cfg, w, "proposed"), [])]
                fr = [fn(x) for x in wby.get((cfg, w, "fresh"), [])]
                if pa and fr:
                    out.append((st.mean(pa), st.mean(fr)))
            return out

        def stats(cfg, metric):
            ps = paired(cfg, metric)
            if not ps:
                return None
            d = [a - b for a, b in ps]
            rel = [100.0 * (a - b) / b for a, b in ps if b]
            sem = st.stdev(d) / math.sqrt(len(d)) if len(d) > 1 else float("nan")
            return dict(diff=st.mean(d), rel=st.mean(rel),
                        sigma=abs(st.mean(d)) / sem if sem else float("nan"),
                        ahead=100.0 * sum(1 for v in d if v > 0) / len(d), n=len(d))

        put("nWorlds", len(wlds))
        # between-population vs between-seed spread at the nominal point: the reason this
        # section exists, since the sweeps' error bars are the second of the two
        nom = [st.mean([float(x["SAT"]) for x in wby[("nominal", w, "proposed")]])
               for w in wlds if wby.get(("nominal", w, "proposed"))]
        if len(nom) > 1:
            put("popSemBetween", st.stdev(nom) / math.sqrt(len(nom)), "{:.4f}")
            put("popMeanSAT", st.mean(nom), "{:.2f}")
        seedsems = []
        for w in wlds:
            v = [float(x["SAT"]) for x in wby.get(("nominal", w, "proposed"), [])]
            if len(v) > 1:
                seedsems.append(st.stdev(v) / math.sqrt(len(v)))
        if seedsems:
            put("popSemWithin", st.mean(seedsems), "{:.4f}")
        nomstat = stats("nominal", "SAT")
        if nomstat:
            put("popNomDiff", nomstat["diff"], "{:.4f}")
        for cfg, tag in (("nominal", "Nom"), ("N80", "NEighty"), ("N100", "NHundred"),
                         ("gamma0.02", "GamLow"), ("budget1", "Bone"),
                         ("nominal_lu", "NomLu")):
            for metric in ("SAT", "HR", "RToF"):
                v = stats(cfg, metric)
                if v:
                    put(f"pop{tag}{metric}Rel", v["rel"], "{:.1f}")
                    put(f"pop{tag}{metric}Sigma", v["sigma"], "{:.1f}")
                    put(f"pop{tag}{metric}Ahead", int(round(v["ahead"] / 100 * v["n"])))
                    # The RToF run field is J per issued request -- the objective (8a)
                    # maximizes -- as the comment on the adv* block above says. Emit it
                    # under that name too. The paper reports the objective by name; a
                    # macro called RToF for the quantity the paper calls J went unused
                    # for four drafts while a referee read the manuscript as silent on
                    # its own objective. Both names carry the identical value.
                    if metric == "RToF":
                        put(f"pop{tag}JRel", v["rel"], "{:.1f}")
                        put(f"pop{tag}JSigma", v["sigma"], "{:.1f}")
                        put(f"pop{tag}JAhead", int(round(v["ahead"] / 100 * v["n"])))
            # Delivered freshness per joule, over the same populations and pairing. This
            # corroborates the objective at a green-communications venue; it is not the
            # objective, which stays J -- energy is already matched by construction, so
            # this differs from J only by the residual energy mismatch.
            vj = stats(cfg, lambda x: float(x["RToF"]) / float(x["energy_spent"]))
            if vj:
                put(f"pop{tag}JPerJouleRel", vj["rel"], "{:.1f}")
                put(f"pop{tag}JPerJouleSigma", vj["sigma"], "{:.1f}")
                put(f"pop{tag}JPerJouleAhead", int(round(vj["ahead"] / 100 * vj["n"])))

            # Time to service, over the same populations and pairing. Two quantities, and
            # they run in opposite directions, so both are emitted and the paper reports
            # the decomposition rather than whichever is favourable.
            #
            # The scenario divides a fetch-only delay accumulator by `served`, which counts
            # cache hits, so mean_delay_slots is delay per SERVED REQUEST with a hit
            # entering as an exact zero. Dividing it back by the served-hit fraction
            # recovers delay per FETCH. The inversion is exact, not an approximation: a hit
            # never touches the accumulator (ndn-preface-simulation.cpp, EpisodeEnd::FETCHED).
            #
            # `ahead` counts populations where the difference is POSITIVE, which for a
            # latency is the wrong direction, so it is inverted here rather than left for
            # the prose to reinterpret.
            def per_fetch(x):
                srv, hits = float(x["served"]), float(x["hits"])
                h = hits / srv if srv else 0.0
                return float(x["mean_delay_slots"]) / (1.0 - h) if h < 1.0 else float("nan")

            for key, lbl in ((lambda x: float(x["mean_delay_slots"]), "Delay"),
                             (per_fetch, "FetchDelay")):
                vd = stats(cfg, key)
                if vd and vd["rel"] == vd["rel"]:
                    put(f"pop{tag}{lbl}Rel", vd["rel"], "{:.1f}")
                    put(f"pop{tag}{lbl}Mag", abs(vd["rel"]), "{:.1f}")
                    put(f"pop{tag}{lbl}Sigma", vd["sigma"], "{:.1f}")
                    # lower is better: report populations where PreFACE is FASTER
                    put(f"pop{tag}{lbl}Ahead",
                        vd["n"] - int(round(vd["ahead"] / 100 * vd["n"])))
        # the catalogue size at which the paired SAT difference crosses zero over populations
        pts = []
        for cfg, n in (("nominal", 50), ("N80", 80), ("N90", 90), ("N100", 100)):
            v = stats(cfg, "SAT")
            if v:
                pts.append((n, v["diff"]))
        for (x0, v0), (x1, v1) in zip(pts, pts[1:]):
            if v0 > 0 >= v1:
                put("popCrossSAT", x0 + (x1 - x0) * v0 / (v0 - v1), "{:.0f}")
                break

    lines = ["% Prose numbers, generated by results/paper/make_numbers.py from the ndnSIM runs.",
             "% Do not hand-edit: rerun the generator. See docs/PAPER_RESULTS.md.", ""]
    for k in sorted(macros):
        lines.append(f"\\newcommand{{\\prefaceN{k}}}{{{macros[k]}}}")
    OUTTEX.parent.mkdir(parents=True, exist_ok=True)
    OUTTEX.write_text("\n".join(lines) + "\n")
    print(f"wrote {OUTTEX} ({len(macros)} macros)")
    for k in sorted(macros):
        print(f"  \\prefaceN{k} = {macros[k]}")


if __name__ == "__main__":
    main()
