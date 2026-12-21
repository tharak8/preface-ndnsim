import sys, pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
RULES=[("calu","CALU","#2a78d6","o"),("lu","LU","#eb6834","s"),("cfpc","CFPC","#1baf7a","^"),
       ("lfu","LFU","#eda100","D"),("lru","LRU","#e87ba4","v")]
ROWS=[("cap","cache capacity K"),("link","link quality β_max"),("skew","popularity skew z")]
MET=[("SAT","satisfaction SAT"),("HR","hit rate HR"),("J","delivered freshness J")]
def fig(csv,title,out):
    d=pd.read_csv(csv)
    f,ax=plt.subplots(3,3,figsize=(12,9.2),constrained_layout=True)
    for i,(row,xl) in enumerate(ROWS):
        g=d[d.row==row]
        for j,(m,yl) in enumerate(MET):
            a=ax[i,j]
            for r,lab,c,mk in RULES:
                s=g[g.rule==r].groupby("X")[m]; mu=s.mean(); se=s.std(ddof=1)/np.sqrt(s.count())
                a.errorbar(mu.index,mu.values,yerr=se.values,color=c,marker=mk,ms=6,lw=2,
                           capsize=2,label=lab,mfc="white" if r not in("calu",) else c,mew=1.5)
            a.set_xlabel(xl,fontsize=9,color="#555"); a.set_ylabel(yl,fontsize=9,color="#555")
            a.grid(True,color="#e6e6e3",lw=0.8); a.tick_params(labelsize=8,colors="#555")
            for sp in ("top","right"): a.spines[sp].set_visible(False)
            for sp in ("left","bottom"): a.spines[sp].set_color("#bbb")
    h,l=ax[0,0].get_legend_handles_labels()
    f.legend(h,l,loc="upper center",ncol=5,frameon=False,bbox_to_anchor=(0.5,1.06),fontsize=10)
    f.suptitle(title,y=1.10,fontsize=12)
    f.savefig(out,dpi=130,bbox_inches="tight",facecolor="white"); print("wrote",out)
fig("runs_td100.csv","Python engine, retention suite, T_D=100, R_D=T_D (10 seeds, energy-matched to LU)","fig14_td100_rdtd.png")
fig("runs_rd1000_td100.csv","Python engine, retention suite, T_D=100, R_D=10T_D=1000 (10 seeds, energy-matched to LU)","fig14_td100_rd10.png")
fig("runs_rd2000.csv","Python engine, retention suite, T_D=20, R_D=100T_D=2000 (10 seeds, energy-matched to LU)","fig14_td20_rd100.png")
