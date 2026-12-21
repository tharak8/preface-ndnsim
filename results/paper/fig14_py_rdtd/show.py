import sys, pandas as pd, numpy as np
d=pd.read_csv(sys.argv[1])
R=["calu","lu","lru","lfu","cfpc"]
for row in ["cap","link","skew"]:
  g=d[d.row==row]
  for m in ["SAT","HR"]:
    print(f"\n[{row}] {m}   x  |"+"".join(f"{r:>7s}" for r in R)+" | CALU-LU (σ)      | CALU vs best rival     | E")
    for x,gx in g.groupby("X"):
      p=gx.pivot(index="seed",columns="rule",values=m); mean=p.mean()
      def rel(a,b):
        dd=p[a]-p[b]; se=dd.std(ddof=1)/np.sqrt(len(dd))
        return f"{100*dd.mean()/p[b].mean():+5.1f}% ({dd.mean()/se if se>0 else 0:+5.1f}σ)"
      best=mean[["lru","lfu","cfpc"]].idxmax(); E=gx.groupby("rule").E.mean()
      print(f"   {x:5.2f} |"+"".join(f"{mean[r]:7.3f}" for r in R)+f" | {rel('calu','lu')} | {rel('calu',best)} vs {best:4s} | {E.min():.2f}-{E.max():.2f}")
