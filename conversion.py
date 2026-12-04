"""CONVERSION: did the day's volume actually CREATE positions? (next-day OI)

The user, 2026-11-09: "Classical vol/oi measures today's volume to yesterday's
oi and the interpretation is the bigger is the more unusual. I think for our
purposes we look to next day oi, no?"

Correct, and it is a different quantity from anything tested here.

  classical    volume(d) / OI(d-1)   "how big was today against what existed"
               -> measured BACKWARDS on this data: lift 0.90x -> 0.55x as the
                  ratio rises, and >100x is 67% packages. It is a THINNESS
                  measure, because a huge ratio needs a tiny denominator.
  clause j     dOI / ORDER size      whether ONE order was created or handed over
  THIS         dOI / volume(d)       what FRACTION of the day's trading ended up
                                     as new open interest

Mechanism: an informed buyer OPENS and HOLDS, so their volume converts to open
interest. Market makers and day traders churn - volume with no OI to show for
it. High conversion marks position building; low or negative marks churn or
closing.

    dOI = OI(d+1) - OI(d), the one-session lag convention
    OI <= 0 is MISSING, never zero (oi-zeros-are-missing)
    anchor-session rows dropped
Sparsity is carried alongside because the orphan work just showed chain
sparsity is a precondition for one mechanism and a confound for others.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, math, pathlib, random, statistics as st
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
HARD={(v["sym"],v["anchor"]) for v in json.load(open(H/"EXCLUDE.json")).values()
      if any(r["reason"] in ("TRUNCATED","NO_TICKS") for r in v["reasons"])}
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
GAP={}
for p in ("broad_gaps.json","broad_gaps_10pct.json","SCHED_PLAY80_sealed.json","PLAY148_sealed.json",
          "BATCH1_sealed.json","HOLDOUT_sealed.json","BATCH2_sealed.json","ARM18_sealed.json","earn5m_draw.json"):
    try:
        d=json.load(open(H/p))
        for c in (d if isinstance(d,list) else []):
            if isinstance(c,dict) and c.get("gap") is not None: GAP[(c["sym"],c["anchor"])]=f(c["gap"])
    except Exception: pass
# contract-day: volume, close, OI series
VOL=defaultdict(dict); OI=defaultdict(dict); CL=defaultdict(dict); ANC={}
for g in ("oi_exact.csv","oi15.csv"):
    try: rdr=list(csv.DictReader(open(H/g)))
    except FileNotFoundError: continue
    for r in rdr:
        c=(r["sym"],r["anchor"])
        if c in HARD or c not in GAP: continue
        k=(c[0],c[1],iso(r["expiry"]),f(r["strike"]),r["side"]); d=iso(r["date"])
        v=f(r.get("volume"),-1)
        if v is not None and v>=0: VOL[k][d]=v
        o=f(r.get("open_interest"),-1)
        if o is not None and o>0: OI[k][d]=o
        cc=f(r.get("close"),-1)
        if cc is not None and cc>0: CL[k][d]=cc
        ANC[k]=c[1]
rows=[]
for k,vv in VOL.items():
    anch=ANC[k]
    ser=OI[k]
    for d,vol in vv.items():
        if d>=anch or vol<=0: continue
        nxt=sorted(x for x in ser if x>d)
        if d not in ser or not nxt: continue
        doi=ser[nxt[0]]-ser[d]
        rows.append(dict(case=(k[0],k[1]),exp=k[2],strike=k[3],side=k[4],date=d,
                         vol=vol,doi=doi,conv=doi/vol,oi=ser[d],
                         prem=vol*(CL[k].get(d) or 0)*100.0,gap=GAP[(k[0],k[1])]))
cases=sorted({r["case"] for r in rows})
print("  %d contract-days with volume AND OI on d and d+1, %d cases"
      % (len(rows),len(cases)))
print("    conversion dOI/volume:  median %.2f   p10 %.2f   p90 %.2f"
      % (st.median([r["conv"] for r in rows]),
         sorted(r["conv"] for r in rows)[len(rows)//10],
         sorted(r["conv"] for r in rows)[9*len(rows)//10]))
print("    (1.0 = every contract traded became new open interest; 0 = pure churn;")
print("     negative = positions were CLOSED)")
print()
# per case: conversion of the biggest contract-day by premium, and premium-weighted
PC={}
for c in cases:
    rs=[r for r in rows if r["case"]==c]
    if not rs: continue
    big=max(rs,key=lambda r:r["prem"])
    tp=sum(r["prem"] for r in rs)
    PC[c]=dict(gap=GAP[c],
               big_conv=big["conv"],big_prem=big["prem"],
               wavg=sum(r["conv"]*r["prem"] for r in rs)/tp if tp>0 else None,
               ncd=len(rs),nstr=len({(r["exp"],r["strike"],r["side"]) for r in rs}))
print("  DOES CONVERSION RANK THE OUTCOME?  (AUC, UP10 vs the rest)")
def auc(key,thr=10.0,sub=None):
    S=[v for c,v in PC.items() if (sub is None or c in sub) and v.get(key) is not None]
    a=[v[key] for v in S if v["gap"]>=thr]; b=[v[key] for v in S if v["gap"]<thr]
    if len(a)<8 or len(b)<8: return None,len(a),len(b)
    n=t=0
    for x in a:
        for y in b: t+=1; n+= 1 if x>y else (0.5 if x==y else 0)
    return n/t,len(a),len(b)
print("  %-34s%8s%8s%9s" % ("feature","n up","n rest","AUC"))
for key,lab in (("big_conv","conversion of the biggest contract-day"),
                ("wavg","premium-weighted conversion, whole case")):
    v,na,nb=auc(key)
    print("  %-34s%8d%8d%9s" % (lab,na,nb,("%.3f"%v) if v else "-"))
sparse={c for c,v in PC.items() if v["nstr"]<15}
dense={c for c,v in PC.items() if v["nstr"]>=15}
for key in ("big_conv","wavg"):
    for nm,sub in (("sparse chains",sparse),("dense chains",dense)):
        v,na,nb=auc(key,10.0,sub)
        if v: print("  %-34s%8d%8d%9.3f" % ("  %s, %s"%(key,nm),na,nb,v))
print()
print("  AS A RARE MARK: high conversion on a large contract-day")
print("  %-40s%7s%7s%10s%8s%8s%10s"
      % ("rule","fires","cases","precision","base","lift","P(>=hits)"))
allc=set(PC)
base=sum(1 for c in allc if PC[c]["gap"]>=10)/len(allc)
for cmin in (0.5,0.8,1.0):
    for pmin in (25000,100000):
        fc={r["case"] for r in rows if r["conv"]>=cmin and r["prem"]>=pmin}
        fc&=allc
        if len(fc)<4: continue
        h=sum(1 for c in fc if PC[c]["gap"]>=10); nf=len(fc)
        pv=sum(math.comb(nf,i)*base**i*(1-base)**(nf-i) for i in range(h,nf+1))
        print("  conv >= %.1f and contract-day >= $%-9s%7d%7d%9.0f%%%7.0f%%%7.2fx%10.2f"
              % (cmin,f"{pmin:,.0f}",nf,nf,100*h/nf,100*base,(h/nf)/base,pv))
