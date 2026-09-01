import csv, json, math, statistics as st

CH = [1,2,5,10,15,20,30,50]
ARMS = ("proposed","fresh")

py = json.load(open('/Users/tharak/ndnSIM/results/matched_check_v2/python_30seed.json'))
ns = [r for r in csv.DictReader(open('/Users/tharak/ndnSIM/results/matched_check_v2/ndnsim_10seed.csv'))
      if r['rc'] == '0']
P, N = {}, {}
for r in py: P.setdefault((r['X'], r['arm']), []).append(r)
for r in ns:
    d = {k: (float(v) if v not in ('', None) else float('nan')) for k, v in r.items() if k not in ('arm','figure')}
    d['arm'] = r['arm']
    N.setdefault((int(r['X']), r['arm']), []).append(d)

def ms(rows, f, g=None):
    v = [g(r) if g else r[f] for r in rows]
    return st.mean(v), (st.stdev(v)/math.sqrt(len(v)) if len(v) > 1 else 0.0), len(v)

print("== SAT: Python (30 seeds) vs ndnSIM (10 seeds), mean +- SEM, 95% CI on the difference ==")
print(f"{'C_H':>4} {'arm':>8} | {'python SAT':>16} {'ndnSIM SAT':>16} | {'diff':>8} {'95% CI':>18} {'':>4}")
diffs = []
for ch in CH:
    for arm in ARMS:
        pm, pe, pn = ms(P[(ch,arm)], 'SAT'); nm, ne, nn = ms(N[(ch,arm)], 'SAT')
        d = nm - pm; se = math.hypot(pe, ne); lo, hi = d-1.96*se, d+1.96*se
        sig = "*" if lo > 0 or hi < 0 else ""
        diffs.append(d)
        print(f"{ch:>4} {arm:>8} | {pm:8.4f} +-{pe:.4f} {nm:8.4f} +-{ne:.4f} | {d:+8.4f} [{lo:+.4f},{hi:+.4f}] {sig:>3}")
print(f"\nmean |dSAT| = {st.mean(map(abs,diffs)):.4f}   mean signed = {st.mean(diffs):+.4f}   max |d| = {max(map(abs,diffs)):.4f}")

print("\n== HR ==")
hd = []
for ch in CH:
    for arm in ARMS:
        pm, pe, _ = ms(P[(ch,arm)], 'HR'); nm, ne, _ = ms(N[(ch,arm)], 'HR')
        d = nm-pm; se = math.hypot(pe,ne); hd.append(d)
        sig = "*" if abs(d) > 1.96*se else ""
        print(f"{ch:>4} {arm:>8} | {pm:8.4f} +-{pe:.4f} {nm:8.4f} +-{ne:.4f} | {d:+8.4f} {sig}")
print(f"mean |dHR| = {st.mean(map(abs,hd)):.4f}  mean signed = {st.mean(hd):+.4f}")

print("\n== SAT decomposition: SAT = hits/issued + servedByFetch/issued ==")
print(f"{'C_H':>4} {'arm':>8} | {'d(hits/iss)':>12} {'d(fetch/iss)':>13} {'dSAT':>8}")
for ch in CH:
    for arm in ARMS:
        ph, _, _ = ms(P[(ch,arm)], None, lambda r: r['hits']/r['issued'])
        pf, _, _ = ms(P[(ch,arm)], None, lambda r: (r['served']-r['hits'])/r['issued'])
        nh, _, _ = ms(N[(ch,arm)], None, lambda r: r['hits']/r['issued'])
        nf, _, _ = ms(N[(ch,arm)], None, lambda r: (r['served']-r['hits'])/r['issued'])
        print(f"{ch:>4} {arm:>8} | {nh-ph:+12.4f} {nf-pf:+13.4f} {(nh-ph)+(nf-pf):+8.4f}")

print("\n== mechanism-level (base point C_H=10) ==")
rows = [('issued','issued',None), ('episodes_started','episodes_started',None),
        ('episodes_fetched','episodes_fetched',None), ('episodes_gave_up','episodes_gave_up',None),
        ('probes','probes',None), ('probe success rate', None, lambda r: r['episodes_fetched']/max(r['probes'],1)),
        ('hits per fetch', None, lambda r: r['hits']/max(r['episodes_fetched'],1)),
        ('mean delay (slots)', None, None)]
for arm in ARMS:
    print(f"-- {arm} --")
    for label, f, g in rows:
        if label.startswith('mean delay'):
            pm,pe,_ = ms(P[(10,arm)],'mean_delay'); nm,ne,_ = ms(N[(10,arm)],'mean_delay_slots')
        else:
            pm,pe,_ = ms(P[(10,arm)], f, g); nm,ne,_ = ms(N[(10,arm)], f, g)
        rel = (nm-pm)/pm*100 if pm else float('nan')
        print(f"  {label:>20}: python {pm:10.4f} +-{pe:7.4f}   ndnSIM {nm:10.4f} +-{ne:7.4f}   {rel:+7.1f}%")

print("\n== ordering (proposed - fresh) SAT, both sides ==")
for ch in CH:
    pp,ppe,_ = ms(P[(ch,'proposed')],'SAT'); pf_,pfe,_ = ms(P[(ch,'fresh')],'SAT')
    np_,npe,_ = ms(N[(ch,'proposed')],'SAT'); nf,nfe,_ = ms(N[(ch,'fresh')],'SAT')
    dp, dn = pp-pf_, np_-nf
    sp, sn = math.hypot(ppe,pfe), math.hypot(npe,nfe)
    print(f"  C_H={ch:>2}: python {dp:+.4f} +-{sp:.4f} {'sig' if dp>1.96*sp else '   '} | "
          f"ndnSIM {dn:+.4f} +-{sn:.4f} {'sig' if dn>1.96*sn else '   '}")

print(f"\nndnSIM runs used: {len(ns)} (nonzero rc excluded: {sum(1 for r in csv.DictReader(open('/Users/tharak/ndnSIM/results/matched_check_v2/ndnsim_10seed.csv')) if r['rc']!='0')})")
