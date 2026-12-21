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



# The energy axis is the realised-energy target E* (spec.ENERGY_X): its nominal point and ends.
from spec import ENERGY_X, NOMINAL_ENERGY
NOM_X = str(NOMINAL_ENERGY)
E_LO, E_HI = str(ENERGY_X[0]), str(ENERGY_X[-1])

def put(name, value, fmt="{:.3f}"):
    v = fmt.format(value) if isinstance(value, float) else str(value)
    # a value that rounds to zero prints as 0, not "-0.0"
    if v.startswith("-") and v.lstrip("-").replace("0", "").replace(".", "") == "":
        v = v[1:]
    macros[name] = v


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
    nom_energy: dict[str, float] = {}

    # --- the nominal operating point: the energy sweep at E* = NOMINAL_ENERGY (0.4 probes per
    #     minislot), whose lambda is the nominal calibration the fixed-lambda sweeps hold ---
    for arm, tag in (("proposed", "Preface"), ("fresh", "Fresh"), ("la", "La")):
        rows = runs.get(("energy", NOM_X, arm), [])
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
        put(f"nomDelay{tag}", mean(rows, "mean_delay_slots"), "{:.3g}")
        hit_frac = [float(r["hits"]) / float(r["served"]) for r in rows if float(r["served"])]
        if hit_frac and max(hit_frac) < 1.0:
            fetch = [float(r["mean_delay_slots"]) / (1.0 - float(r["hits"]) / float(r["served"]))
                     for r in rows if float(r["served"])]
            put(f"nomFetchDelay{tag}", sum(fetch) / len(fetch))
        nom_energy[tag] = mean(rows, "mean_energy_per_slot")
        put(f"nomEnergy{tag}", nom_energy[tag], "{:.2f}")
    if ("energy", NOM_X, "proposed") in runs and ("energy", NOM_X, "fresh") in runs:
        gap = mean(runs[("energy", NOM_X, "proposed")], "SAT") - mean(runs[("energy", NOM_X, "fresh")], "SAT")
        put("nomSATgap", gap)
        # tab:headline is one population; its relative lead is quoted beside the population
        # mean so the text can say which of the two numbers is the headline
        put("nomSATRel", 100.0 * gap / mean(runs[("energy", NOM_X, "fresh")], "SAT"), "{:.1f}")

    # --- PreFACE at the radio's ceiling (E* = 1), the row of tab:headline that LA and BestRoute,
    #     which take no energy price and run at the ceiling, are compared with at equal energy.
    #     Read off the same energy sweep as the nominal row (2026-11-24 mixed rule). ---
    _ceil = runs.get(("energy", "1.0", "proposed"), [])
    if _ceil:
        put("ceilSATPreface", mean(_ceil, "SAT"))
        put("ceilHRPreface", mean(_ceil, "HR"))
        put("ceilRToFPreface", mean(_ceil, "RToF"), "{:.1f}")
        put("ceilDelayPreface", mean(_ceil, "mean_delay_slots"), "{:.3g}")
        put("ceilEnergyPreface", mean(_ceil, "mean_energy_per_slot"), "{:.2f}")
        _la = runs.get(("energy", NOM_X, "la"), [])
        if _la:
            put("ceilSATOverLa", 100.0 * (mean(_ceil, "SAT") / mean(_la, "SAT") - 1.0), "{:.1f}")

    # the same nominal comparison read off the single-population sweeps, which is what the
    # figures plot and what the population figures are contrasted against
    for metric in ("SAT", "HR", "RToF"):
        pa, fr = runs.get(("energy", NOM_X, "proposed")), runs.get(("energy", NOM_X, "fresh"))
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

    # the two ends of the energy axis: the tight target and the radio's ceiling. The macro
    # names keep the B=1 / B=10 tags of the five-probe campaign, so the draft cites one name.
    for x, tag in ((E_LO, "Bone"), (E_HI, "Bten")):
        # "RToF" is the run field holding J per issued request, the scale (21) defines the
        # objective on; it is emitted as advJ* because that is what the paper calls it.
        for metric, mtag in (("SAT", "SAT"), ("HR", "HR"), ("RToF", "J")):
            v = adv("energy", x, metric)
            if v is not None:
                put(f"adv{mtag}{tag}", v, "{:.1f}")
    if adv("energy", E_LO, "SAT") is not None and adv("energy", E_HI, "SAT") is not None:
        put("advDecaySAT", adv("energy", E_LO, "SAT") - adv("energy", E_HI, "SAT"), "{:.1f}")
    put("nBudgets", 10)

    # --- the skew control: the advantage at the two skews Section X-D quotes ---
    for x, tag in (("0.8", "SEight"), ("1.5", "SOneFive")):
        for metric, mtag in (("SAT", "SAT"), ("HR", "HR")):
            v = adv("skew", x, metric)
            if v is not None:
                put(f"skew{tag}{mtag}Rel", v, "{:.1f}")
    # is the trend monotone in skew? the caption claimed it was. s=0 is the control, where the
    # two rules coincide, so the range quoted "away from s=0" leaves it out.
    _sk = [(float(x), adv("skew", x, "SAT")) for x in ("0.2", "0.4", "0.6", "0.8", "1.0", "1.2", "1.5")]
    _sk = [(x, v) for x, v in _sk if v is not None]
    if _sk:
        put("skewAdvLo", min(v for _, v in _sk), "{:.1f}")
        put("skewAdvHi", max(v for _, v in _sk), "{:.1f}")
        put("skewAdvArgHi", max(_sk, key=lambda t: t[1])[0], "{:g}")

    # --- delivered freshness per *served* request, the alternative normalization X-A points at ---
    for arm, tag in (("proposed", "Preface"), ("fresh", "Fresh"), ("la", "La")):
        rows = runs.get(("energy", NOM_X, arm))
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
        # tab:sweeps sweeps capacity to 30, so its hit-rate cell ends there too
        top, ftop = hr_at(fig, 30, "proposed"), hr_at(fig, 30, "fresh")
        if top is not None and ftop:
            put(f"cacheAdvThirty{tag}", 100.0 * (top - ftop) / ftop, "{:.1f}")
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

    # --- the fairness floor: the Pareto front and the baseline it is read against --------
    #
    # Section VI quoted 0.577 / 0.297 / 14.7% as literals. The series carries the demand-
    # agnostic baseline as its own row (f = "fresh"), so all three are generated here.
    _ff = DATA / "2026_1forwarding_fairness_floor.csv"
    if _ff.exists():
        with _ff.open() as _fh:
            _rows = {r["X_rho_floor"]: r for r in csv.DictReader(_fh)}
        if "0" in _rows:
            put("fairHeadSAT", float(_rows["0"]["Y_head_SAT"]))
            put("fairTailSAT", float(_rows["0"]["Y_tail_SAT"]))
        if "1.5" in _rows and "fresh" in _rows:
            _f15, _fr = _rows["1.5"], _rows["fresh"]
            put("fairFloorSAT", float(_f15["Y_SAT"]))
            put("fairFloorJain", float(_f15["Y_Jain"]))
            put("fairFreshSAT", float(_fr["Y_SAT"]))
            put("fairFreshJain", float(_fr["Y_Jain"]))
            put("fairFloorGain",
                100.0 * (float(_f15["Y_SAT"]) - float(_fr["Y_SAT"])) / float(_fr["Y_SAT"]),
                "{:.1f}")

    # --- the shared-price comparison Section VI quotes ----------------------------------
    #
    # This was four literals (4.55 / 1.98 / 0.598 / 0.499) that no committed CSV supported.
    # shared_lambda.csv is that experiment: both arms at PreFACE's own price, nominal config,
    # so the sentence rests on a run anyone can repeat rather than on remembered figures.
    _sl = OUT / "shared_lambda.csv"
    if _sl.exists():
        _by: dict[str, list[dict]] = {}
        with _sl.open() as _fh:
            for _r in csv.DictReader(_fh):
                _by.setdefault(_r["arm"], []).append(_r)
        for _arm, _tag in (("proposed", "Pa"), ("fresh", "Fresh")):
            if _by.get(_arm):
                put(f"sharedLam{_tag}SAT", mean(_by[_arm], "SAT"))
                put(f"sharedLam{_tag}E", mean(_by[_arm], "mean_energy_per_slot"), "{:.2f}")
        if _by.get("fresh") and _by.get("proposed"):
            _ef = mean(_by["fresh"], "mean_energy_per_slot")
            _ep = mean(_by["proposed"], "mean_energy_per_slot")
            if _ep:
                put("sharedLamRatio", _ef / _ep, "{:.1f}")

    # --- accuracy of the closed forms against the packet-level simulator ----------------
    #
    # Section V quoted "126 points ... 16.4%" as literals. Neither reproduces from the
    # committed series under any natural selection, so the comparison is defined here and
    # generated: every (simulated, analytical) pair on the five sweep axes and three metrics,
    # both arms, which is what the plotted data carries.
    import glob as _glob
    _by: dict[str, list[float]] = {}
    _relx: list[float] = []
    _signed: list[float] = []
    for _f in sorted(_glob.glob(str(DATA / "2026_1forwarding_*.csv"))):
        with open(_f) as _fh:
            _head = _fh.readline()
        if "analytical" not in _head or "fixedratio" in _f or "turnover" in _f:
            continue
        _metric = "Sat" if "_SAT_" in _f else "HR" if "_HR_" in _f else "RToF"
        with open(_f) as _fh:
            _rows = list(csv.DictReader(_fh))
        for _arm in ("proposed", "fresh"):
            _sim, _ana = f"Y_{_arm}", f"Y_{_arm}_analytical"
            if not _rows or _sim not in _rows[0] or _ana not in _rows[0]:
                continue
            for _r in _rows:
                try:
                    _v, _a = float(_r[_sim]), float(_r[_ana])
                except (TypeError, ValueError):
                    continue
                if _v:
                    _by.setdefault(_metric, []).append(abs(_a - _v) / abs(_v))
                    _signed.append((_a - _v) / abs(_v))
                    try:
                        _relx.append(abs(float(_r[f"Y_{_arm}_relaxed"]) - _v) / abs(_v))
                    except (KeyError, TypeError, ValueError):
                        pass
    if _relx:
        # the relaxed forms (radio relaxed to its average), on the same pairs: what ignoring
        # the one-probe limit costs (make_analytical.py writes them as Y_*_relaxed)
        put("modelRelaxedMare", 100.0 * st.mean(_relx), "{:.1f}")
    if _by:
        _all = [e for v in _by.values() for e in v]
        put("modelPoints", len(_all))
        put("modelMare", 100.0 * st.mean(_all), "{:.1f}")
        for _m, _v in _by.items():
            put(f"modelMare{_m}", 100.0 * st.mean(_v), "{:.1f}")
        # signed: the model sits above ndnSIM on average by this much
        put("modelBias", 100.0 * st.mean(_signed), "{:.1f}")
    # NFD management Interests counted in every run's 'issued' (MGMT in
    # analysis_finite_cs/evaluate.py, which removes them for the retention suite). The sweeps
    # above keep them; their share of the sweeps' issued requests is what they can bias by.
    import re as _re
    _ev = (REPO / "python_code" / "2026_Forwarding" / "analysis_finite_cs" / "evaluate.py").read_text()
    _mgmt = int(_re.search(r"^MGMT = (\d+)", _ev, _re.M).group(1))
    _sw = [float(r["issued"]) for k, v in runs.items()
           if k[0] in ("energy", "cache", "producers", "producers_fixedratio", "skew", "gamma")
           and k[2] in ("proposed", "fresh") for r in v if r.get("issued")]
    if _sw:
        put("mgmtShareSweeps", 100.0 * st.mean(_mgmt / i for i in _sw), "{:.1f}")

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
        # signed: the energy-matched sweep leads at |Prod|=100 where the fixed-price one trailed
        put("prodSATHundred", dict(sat)[100], "{:.1f}")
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

        # The operating envelope, not just its edge: the lead is large and significant
        # across the deployable range, so quote its size where the range ends rather than
        # leaving the crossing to speak for the whole axis.
        put("prodSATSixty", dict(sat)[60], "{:.1f}")
        lead = [x for x, v in sat if v > 0]
        put("prodSATLeadTo", max(lead) if lead else 0)
        j = [(x, relgap("producers", x, "RToF")) for x in PRODX]
        j = [(x, v) for x, v in j if v is not None]
        if j:
            put("prodJSixty", dict(j)[60], "{:.1f}")
            hi = max(j, key=lambda t: t[1])
            put("prodJMax", hi[1], "{:.1f}")
            put("prodJMaxAt", hi[0])

        # The catalogue sweep holds the cache absolute, so |Prod| and cache pressure move
        # together. The fixed-ratio repeat (H = 0.2|Prod|) is the control that separates
        # them; quote its crossing so the confound is answered with a number, not a claim.
        fr_csv = DATA / "2026_1forwarding_SAT_producers_fixedratio.csv"
        if fr_csv.exists():
            with fr_csv.open() as fh:
                pts = []
                for row in csv.DictReader(fh):
                    pa, fr = float(row["Y_proposed"]), float(row["Y_fresh"])
                    pts.append((float(row["X_num_producers"]), 100.0 * (pa - fr) / fr))
            cross = None
            for (x0, v0), (x1, v1) in zip(pts, pts[1:]):
                if v0 > 0 >= v1:
                    cross = x0 + (x1 - x0) * v0 / (v0 - v1)
                    break
            if cross:
                put("prodCrossSATFixedRatio", cross, "{:.1f}")
            put("prodSATFixedRatioNom", dict(pts)[50.0], "{:.1f}")
            put("prodSATFixedRatioLo", min(v for _, v in pts), "{:.1f}")
            put("prodSATFixedRatioHi", max(v for _, v in pts), "{:.1f}")

    # --- what the fixed-price sweeps cost in comparability -------------------------------
    #
    # skew, producers and gamma all hold lambda at LAM_FIXED (harness.py), so the two arms are
    # compared at a fixed price, NOT at matched realized energy. The energy gap that opens up
    # is large and moves with the axis, so it has to be reported beside the advantage rather
    # than left for a reader to derive: at s=0 PreFACE simply spends more, which is the whole
    # of the gap the sweep shows there.
    def energy_gap(fig, x):
        pa, fr = runs.get((fig, str(x), "proposed")), runs.get((fig, str(x), "fresh"))
        if not pa or not fr:
            return None
        a, b = mean(pa, "mean_energy_per_slot"), mean(fr, "mean_energy_per_slot")
        return 100.0 * (a - b) / b if b else None

    # Since the publication-clock campaign these sweeps are energy-matched per point, so the
    # gap is calibration tolerance; its largest size over all four is what the text quotes.
    _gaps = [abs(energy_gap(f, x)) for (f, x, _a) in runs
             if f in ("producers", "producers_fixedratio", "skew", "gamma") and _a == "proposed"
             and energy_gap(f, x) is not None]
    if _gaps:
        put("matchedEnergyGapMax", max(_gaps), "{:.1f}")
    # the same tolerance per axis, for tab:sweeps
    for fig, tag in (("energy", "Energy"), ("cache", "Cache"), ("producers", "Producers"),
                     ("skew", "Skew"), ("gamma", "Gamma")):
        g = [abs(energy_gap(f, x)) for (f, x, _a) in runs
             if f == fig and _a == "proposed" and energy_gap(f, x) is not None]
        if g:
            put(f"matchedEnergyGap{tag}", max(g), "{:.1f}")
    for name, fig, x in (("skewZeroEnergyGap", "skew", "0.0"),
                         ("skewOneFiveEnergyGap", "skew", "1.5"),
                         ("prodEnergyGapTen", "producers", "10"),
                         ("prodEnergyGapHundred", "producers", "100"),
                         ("gammaLowEnergyGap", "gamma", "0.01")):
        g = energy_gap(fig, x)
        if g is not None:
            put(name, g, "{:.1f}")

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
        put("skewZeroHRRel", rel("skew", "0.0", "HR"), "{:+.1f}")

    from spec import FIGURES as _FIG
    GAMX = [str(x) for x in _FIG["gamma"]["xs"]]
    pts = [(float(x), rel("gamma", x, "SAT")) for x in GAMX]
    pts = [(x, v) for x, v in pts if v is not None]
    if pts:
        put("gammaLowAdv", pts[0][1], "{:.1f}")
        put("gammaHighAdv", pts[-1][1], "{:.1f}")
        hrs = [(float(x), rel("gamma", x, "HR")) for x in GAMX]
        hrs = [(x, v) for x, v in hrs if v is not None]
        if hrs:
            put("gammaLowHRAdv", hrs[0][1], "{:.1f}")
            put("gammaHighHRAdv", hrs[-1][1], "{:.1f}")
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
            # On the common period PreFACE's frontier tops out just below the baselines' full-duty
            # energy (0.988 at lambda = 0.05 against 1.0): within 2% above its top it is read at
            # its top, i.e. at slightly less energy than the baseline, which can only understate it.
            if pts and pts[-1]["E"] < e <= pts[-1]["E"] * 1.02:
                return pts[-1][field]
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
            put("brHR", d["HR"])
            put("brDelay", d["delay"], "{:.0f}")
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
            nom = runs.get(("energy", NOM_X, "proposed"))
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
        # the prices themselves, which Section VI quotes. LA carries a lambda field but its
        # rule never reads it (harness.LAM_FIXED), so it is a default and not a calibration.
        for arm, tag in (("proposed", "Preface"), ("fresh", "Fresh"), ("la", "La")):
            if rows[arm]:
                lams = {float(r["lam"]) for r in rows[arm]}
                if len(lams) == 1:
                    put(f"nomLam{tag}", lams.pop(), "{:.2f}")

        # The three rules are each calibrated to their OWN realized energy, so the nominal row
        # is budget-matched, not energy-matched. Quote the spread rather than asserting a
        # match: the widest pair (PreFACE against LA) is what a reviewer will measure.
        nom_e = {t: v for t, v in nom_energy.items() if v}
        if len(nom_e) > 1:
            put("nomEnergySpread", 100.0 * (max(nom_e.values()) / min(nom_e.values()) - 1.0), "{:.1f}")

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
        # the retention suite's energy-matching tolerance: at each point the largest realized
        # energy over the six rules against the smallest, the worst point over the suite
        _eg = []
        for f, x in {(k[0], k[1]) for k in cach}:
            es = [mean(v, "mean_energy_per_slot") for k, v in cach.items() if k[:2] == (f, x)]
            if len(es) > 1 and min(es) > 0:
                _eg.append(100.0 * (max(es) / min(es) - 1))
        if _eg:
            put("cachingEnergyGapMax", max(_eg), "{:.1f}")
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
        # CALU against the two reference rules, on both caching axes. These were literals in
        # Section VI; the paper quotes them in the abstract and the conclusion too, so they
        # belong in the generated set like every other campaign number.
        def sat(fig, x, rule):
            rows = cach.get((fig, str(x), rule))
            return mean(rows, "SAT") if rows else None

        def rel(fig, x, a, b):
            u, v = sat(fig, x, a), sat(fig, x, b)
            return 100.0 * (u - v) / v if (u is not None and v) else None

        caps = [x for x in range(1, 11) if rel("retention_matched", x, "calu", "cfpc") is not None]
        if caps:
            g = [rel("retention_matched", x, "calu", "cfpc") for x in caps]
            put("caluOverCfpcLo", min(g), "{:.1f}")
            put("caluOverCfpcHi", max(g), "{:.1f}")
            put("caluOverCfpcOne", rel("retention_matched", 1, "calu", "cfpc"), "{:.1f}")
            put("caluOverCfpcTen", rel("retention_matched", 10, "calu", "cfpc"), "{:.1f}")
            l = [rel("retention_matched", x, "calu", "lru") for x in caps]
            put("caluOverLruLo", min(l), "{:.1f}")
            put("caluOverLruHi", max(l), "{:.1f}")
        # the channel axis is quoted from n_max = 0.2 upward, where the ordering has settled
        link = [x for x in ("0.2", "0.35", "0.5", "0.65", "0.8")
                if rel("link_sweep", x, "calu", "cfpc") is not None]
        if link:
            g = [rel("link_sweep", x, "calu", "cfpc") for x in link]
            put("caluOverCfpcLinkLo", min(g), "{:.1f}")
            put("caluOverCfpcLinkHi", max(g), "{:.1f}")
            # CALU over LRU on the same axis: what pricing retention buys over recency
            l = [rel("link_sweep", x, "calu", "lru") for x in link]
            put("caluOverLruLinkHi", max(l), "{:.1f}")

        # PFC, the admission-side reference. Its capacity-axis margin over CFPC is quoted from
        # cH = 2, since at cH = 1 there is no history for its admission bar to act on.
        pcaps = [x for x in caps if rel("retention_matched", x, "calu", "pfc") is not None]
        if pcaps:
            g = [rel("retention_matched", x, "calu", "pfc") for x in pcaps]
            put("caluOverPfcLo", min(g), "{:.1f}")
            put("caluOverPfcHi", max(g), "{:.1f}")
            g = [rel("retention_matched", x, "pfc", "cfpc") for x in pcaps if x >= 2]
            put("pfcOverCfpcLo", min(g), "{:.1f}")
            put("pfcOverCfpcHi", max(g), "{:.1f}")
            # the capacity past which PFC stops filling: its hit rate no longer moves
            hr = {x: mean(cach[("retention_matched", str(x), "pfc")], "HR") for x in pcaps}
            put("pfcHRPlateau", hr[max(pcaps)], "{:.3f}")
            put("pfcFallsBelowLru", min(x for x in pcaps
                                        if rel("retention_matched", x, "pfc", "lru") < 0))
        plink = [x for x in link if rel("link_sweep", x, "calu", "pfc") is not None]
        if plink:
            g = [rel("link_sweep", x, "calu", "pfc") for x in plink]
            put("caluOverPfcLinkLo", min(g), "{:.1f}")
            put("caluOverPfcLinkHi", max(g), "{:.1f}")
            put("pfcUnderCfpcLinkTop", -rel("link_sweep", "0.8", "pfc", "cfpc"), "{:.1f}")
            put("pfcOverCfpcLinkTop", rel("link_sweep", "0.8", "pfc", "cfpc"), "{:.1f}")
            put("pfcOverLruLinkTop", rel("link_sweep", "0.8", "pfc", "lru"), "{:.1f}")

        # the six rules at the link ceiling the caching suite runs at
        for rule in ("lru", "lfu", "cfpc", "pfc", "lu", "calu"):
            rows = cach.get(("link_sweep", "0.8", rule))
            if rows:
                put(f"retSAT{rule.capitalize()}", mean(rows, "SAT"))

        # Seed-paired SAT gaps for the alpha and LU-over-LRU prose. These were literals left
        # from the Python engine; every rule sees the same traffic seed, so the pair is exact.
        # A gap is "resolved" at two paired standard errors.
        def paired(fig, x, a, b, m="SAT"):
            A = {r["seed"]: float(r[m]) for r in cach.get((fig, str(x), a), [])}
            B = {r["seed"]: float(r[m]) for r in cach.get((fig, str(x), b), [])}
            d = [A[s] - B[s] for s in sorted(set(A) & set(B))]
            se = st.stdev(d) / len(d) ** 0.5
            return st.mean(d), (st.mean(d) / se if se else 0.0)  # identical runs: no gap

        def xs(fig):
            return sorted({k[1] for k in cach if k[0] == fig}, key=float)

        def tie_from(fig, a, b):
            # the smallest x from which the gap stays unresolved at every larger x
            pts = xs(fig)
            for i, x in enumerate(pts):
                if all(abs(paired(fig, y, a, b)[1]) < 2 for y in pts[i:]):
                    return x

        def resolved_from(fig, a, b):
            pts = xs(fig)
            for i, x in enumerate(pts):
                if all(paired(fig, y, a, b)[1] >= 2 for y in pts[i:]):
                    return x

        cap = xs("retention_matched")
        put("caluLuShortSigmaMax", max(abs(paired("retention_matched", x, "calu", "lu")[1])
                                       for x in cap), "{:.1f}")
        lpts = xs("link_sweep")
        flat = resolved_from("link_sweep", "calu", "lu")
        put("caluLuLinkFlatTo", lpts[lpts.index(flat) - 1])
        put("caluLuLinkTop", paired("link_sweep", lpts[-1], "calu", "lu")[0], "{:.4f}")
        put("caluLuLinkTopSigma", paired("link_sweep", lpts[-1], "calu", "lu")[1], "{:.1f}")
        put("luOverLruShortHi", max(rel("retention_matched", x, "lu", "lru") for x in cap), "{:.1f}")
        put("luTiesLruFrom", tie_from("retention_matched", "lu", "lru"))
        # past C_H~6 LRU overtakes LU on hit rate; report where that lead is resolved, and its top
        put("lruLeadsLuHRFrom", next(x for i, x in enumerate(cap)
                                     if all(paired("retention_matched", y, "lru", "lu", "HR")[1] >= 2
                                            for y in cap[i:])))
        put("lruOverLuHRTop", max(100.0 * (mean(cach[("retention_matched", x, "lru")], "HR")
                                               / mean(cach[("retention_matched", x, "lu")], "HR") - 1)
                                        for x in cap),
            "{:.1f}")
        put("lruOverLuHRTopSigma", max(paired("retention_matched", x, "lru", "lu", "HR")[1]
                                       for x in cap), "{:.1f}")
        put("luOverLruLinkHi", max(rel("link_sweep", x, "lu", "lru") for x in lpts), "{:.1f}")
        iso = [paired("isolated_cap", x, "calu", "lu") for x in xs("isolated_cap")]
        put("caluLuIsoLo", min(g for g, _ in iso), "{:.3f}")
        put("caluLuIsoHi", max(g for g, _ in iso), "{:.3f}")
        put("caluLuIsoSigmaLo", min(z for _, z in iso), "{:.1f}")
        put("caluLuIsoSigmaHi", max(z for _, z in iso), "{:.1f}")
        put("caluLuIsoLinkFrom", resolved_from("isolated_link", "calu", "lu"))
        # fig:retention row 3: the skew sweep at R_D=10T_D, C_H=6, beta in [0.01, 0.8]
        sk = xs("skew_sweep")
        if sk:
            for m, tag in (("SAT", "SAT"), ("HR", "HR"), ("RToF", "J")):
                g = []
                for x in sk:
                    mu = {r: mean(cach[("skew_sweep", x, r)], m) for r in ("cfpc", "pfc", "lru", "lfu")}
                    best = max(mu, key=mu.get)
                    g.append(100.0 * (mean(cach[("skew_sweep", x, "calu")], m) / mu[best] - 1))
                put(f"skCaluBest{tag}Lo", min(g), "{:.1f}")
                put(f"skCaluBest{tag}Hi", max(g), "{:.1f}")
            mid = [x for x in sk if float(x) <= 0.6]
            lu = [paired("skew_sweep", x, "calu", "lu") for x in mid]
            rel_lu = [100.0 * paired("skew_sweep", x, "calu", "lu")[0]
                      / mean(cach[("skew_sweep", x, "lu")], "SAT") for x in mid]
            put("skCaluLuSATLo", min(rel_lu), "{:.1f}")
            put("skCaluLuSATHi", max(rel_lu), "{:.1f}")
            put("skCaluLuSigmaLo", min(z for _, z in lu), "{:.1f}")
            put("skCaluLuTo", mid[-1])
        # fig:retention row 1: capacity at R_D=10T_D, beta in [0.01, 0.8]
        cl = xs("cap_long")
        if cl:
            for m, tag in (("SAT", "SAT"), ("HR", "HR"), ("RToF", "J")):
                g, z = [], []
                for x in cl:
                    mu = {r: mean(cach[("cap_long", x, r)], m) for r in ("cfpc", "pfc", "lru", "lfu")}
                    best = max(mu, key=mu.get)
                    g.append(100.0 * (mean(cach[("cap_long", x, "calu")], m) / mu[best] - 1))
                    z.append(paired("cap_long", x, "calu", best, m)[1])
                put(f"clCaluBest{tag}Lo", min(g), "{:.1f}")
                put(f"clCaluBest{tag}Hi", max(g), "{:.1f}")
                put(f"clCaluBest{tag}Resolved", sum(v >= 2 for v in z))
            put("clPoints", len(cl))
            for rival, tag in (("cfpc", "Cfpc"), ("pfc", "Pfc")):
                put(f"clCaluOver{tag}Hi", max(rel("cap_long", x, "calu", rival) for x in cl), "{:.1f}")
            # the oracle ablation: LU/CALU ranking by demand estimated as CFPC estimates it
            if all(cach.get(("cap_long", x, "calu_est")) for x in cl):
                for rule, tag in (("calu_est", "CaluEst"), ("lu_est", "LuEst")):
                    for rival, rtag in (("cfpc", "Cfpc"), ("pfc", "Pfc")):
                        g = [rel("cap_long", x, rule, rival) for x in cl]
                        put(f"cl{tag}Over{rtag}Lo", min(g), "{:.1f}")
                        put(f"cl{tag}Over{rtag}Hi", max(g), "{:.1f}")
                g = [rel("cap_long", x, "calu_est", "calu") for x in cl]
                put("clCaluEstVsOracleLo", min(g), "{:.1f}")
                put("clCaluEstVsOracleHi", max(g), "{:.1f}")
            # fig:retention's caption: seeds per point, and how close the rules sit below the
            # first plotted point of rows 2 and 3
            put("clSeeds", min(len(cach[("cap_long", x, r)]) for x in cl
                               for r in ("lru", "lfu", "cfpc", "pfc", "lu", "calu")))
            def spread(fig, below):
                out = []
                for x in xs(fig):
                    if float(x) < below:
                        v = [sat(fig, x, r) for r in ("lru", "lfu", "cfpc", "pfc", "lu", "calu")]
                        v = [u for u in v if u is not None]
                        if v:
                            out.append(100.0 * (max(v) / min(v) - 1))
                return max(out) if out else 0.0
            put("retLowSpread", max(spread("link_sweep", 0.35), spread("skew_sweep", 0.2)), "{:.1f}")
        rm = xs("retention_matched")
        if rm and all(cach.get(("retention_matched", x, "calu_est")) for x in rm):
            for rival, rtag in (("cfpc", "Cfpc"), ("pfc", "Pfc")):
                g = [rel("retention_matched", x, "calu_est", rival) for x in rm]
                put(f"caluEstOver{rtag}Lo", min(g), "{:.1f}")
                put(f"caluEstOver{rtag}Hi", max(g), "{:.1f}")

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
            # the 95% interval the prose quotes as popMeanSAT +- this
            put("popCIninetyfiveSAT", 1.96 * st.stdev(nom) / math.sqrt(len(nom)), "{:.2f}")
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
                         ("gamma0.02", "GamLow"), ("tight", "Bone"),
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
