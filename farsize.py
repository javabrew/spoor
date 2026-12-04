"""FAR-OTM SIZE: the non-circular version of "absence in the FLATS".

The user, 2026-11-08: "The absence of those in FLATS will help a lot also."

Labelling by REALISED MULTIPLE cannot answer that: a flat stock cannot make a
call 5x, so zero snipers in flats is arithmetic. But the sniper trades share an
ENTRY property that owes nothing to the outcome - real size in a FAR OTM call,
where the leverage that produces a 16x lives. BRZE's winner was +15% OTM paid
at $0.80 for 487 lots. That is visible at the trade, before anything happens.

So: does meaningful size in the far band appear in UP cases and NOT in flats?
Measured at entry only. Outcome used solely to split the rows afterwards.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, random, statistics as st, sys
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
exec(open("sniper.py").read().split("att=defaultdict(int); snipe=[]")[0].replace(
    'MINX=float(sys.argv[1]) if len(sys.argv)>1 else 5.0','MINX=5.0'))
FAR_LO,FAR_HI=float(sys.argv[1]) if len(sys.argv)>1 else 10.0, 25.0
def seg(g):
    return "UP10" if g>=10 else "UP_SOME" if g>=3 else "FLAT" if g>-3 else "DN_SOME" if g>-10 else "DOWN10"
cases=defaultdict(lambda: {"far":0.0,"farlots":0.0,"n":0,"best":None,"all":0.0})
for k,v in o.items():
    sym,anch,date,ts,exp,strike,side=k
    g=GAP.get((sym,anch))
    if g is None: continue
    c=cases[(sym,anch)]
    if side=="C" and v["otm"] is not None and v["otm"]>0: c["all"]+=v["prem"]
    if side!="C" or (v["cond"] & CX): continue
    if v["otm"] is None or not (FAR_LO<=v["otm"]<=FAR_HI): continue
    c["far"]+=v["prem"]; c["farlots"]+=v["size"]; c["n"]+=1
    if c["best"] is None or v["prem"]>c["best"]["prem"]:
        c["best"]=dict(prem=v["prem"],lots=v["size"],otm=v["otm"],px=v["px"],date=date,
                       strike=strike,exp=iso(exp),cond=v["cond"])
rows=[dict(sym=k[0],anch=k[1],gap=GAP[k],seg=seg(GAP[k]),**v) for k,v in cases.items() if v["all"]>0]
print("  FAR BAND = calls %.0f-%.0f%% OTM, outright.  %d cases with any OTM call premium"
      % (FAR_LO,FAR_HI,len(rows)))
print()
for THR in (10000,25000,50000,100000):
    print("  THRESHOLD: >= $%s of outright far-OTM call premium in the case" % f"{THR:,.0f}")
    print("    %-10s%8s%8s%9s%12s" % ("segment","cases","fire","fire rate","med far $"))
    tot=0; hit=0
    for s2 in ("UP10","UP_SOME","FLAT","DN_SOME","DOWN10"):
        s=[r for r in rows if r["seg"]==s2]
        if not s: continue
        f_=[r for r in s if r["far"]>=THR]
        tot+=len(s); hit+=len(f_)
        print("    %-10s%8d%8d%8.0f%%%12s"
              % (s2,len(s),len(f_),100*len(f_)/len(s),
                 f"{st.median([r['far'] for r in s]):,.0f}"))
    up=[r for r in rows if r["seg"]=="UP10"]; fl=[r for r in rows if r["seg"]=="FLAT"]
    a=sum(1 for r in up if r["far"]>=THR)/len(up) if up else 0
    b=sum(1 for r in fl if r["far"]>=THR)/len(fl) if fl else 0
    rnd=random.Random(13); ds=[]
    for _ in range(10000):
        x=[rnd.choice(up) for _ in up]; y=[rnd.choice(fl) for _ in fl]
        ds.append(sum(1 for r in x if r["far"]>=THR)/len(x)-sum(1 for r in y if r["far"]>=THR)/len(y))
    ds.sort()
    print("    UP10 %.0f%% vs FLAT %.0f%%  difference %+.0f pts  bootstrap 95%% CI [%+.0f, %+.0f]"
          % (100*a,100*b,100*(a-b),100*ds[int(.025*len(ds))],100*ds[int(.975*len(ds))]))
    print()
print("  THE FAR-BAND TRADES IN THE UP10 CASES, read one by one")
print("  %-6s%-12s%7s%-11s%-12s%7s%6s%7s%11s%7s%7s"
      % ("sym","anchor","gap","session","expiry","strike","%OTM","lots","premium","paid","code"))
for r in sorted([r for r in rows if r["seg"]=="UP10" and r["best"]],key=lambda z:-z["best"]["prem"]):
    b=r["best"]; cd=",".join(sorted(c for c in b["cond"] if c)) or "''"
    print("  %-6s%-12s%+6.1f%%%-11s%-12s%7g%6s%7.0f%11s%7.2f%7s"
          % (r["sym"],r["anch"],r["gap"],iso(b["date"]),b["exp"],b["strike"],
             "%+.0f%%"%b["otm"],b["lots"],f"{b['prem']:,.0f}",b["px"],cd))
