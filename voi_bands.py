"""THE STANDARD VOL/OI METRIC AT THE ARTICLE'S OWN THRESHOLDS.

qntcore.ai proposes: normal accumulation 3-5x, earnings plays 8-10x, scan at
10x minimum, >50x "immediate attention", >100x "extraordinary".

This is CONTRACT-DAY VOLUME divided by the PRIOR session's open interest - the
standard UOA ratio. Not what we tested before: `exceeds_own_OI` used ORDER SIZE
over OI, a different and smaller number, and it fired on 57% of cases.

Rules respected:
  dOI/OI lag: OI for the ratio is the PRIOR session's (oi-lag-and-missing-data)
  open_interest <= 0 is MISSING, never zero (oi-zeros-are-missing)
  anchor-session rows dropped FIRST (feedback-drop-anchor-day-rows)
  precision ALWAYS printed beside the pool's own base rate
  a band must be a MINORITY to be a signal (frozen-combo-failed)
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, random, statistics as st
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
MULTI={"f","g","i","j","o","h","p"}
def f(x,d=0.0):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
GAP={}
for p in ("broad_gaps.json","broad_gaps_10pct.json","earn5m_draw.json","sched_draw.json",
          "PLAY148_sealed.json","SCHED_PLAY80_sealed.json","BATCH1_sealed.json",
          "TEST328_sealed.json","HOLDOUT_sealed.json","BATCH2_sealed.json"):
    try:
        d=json.load(open(H/p))
        for c in (d if isinstance(d,list) else []):
            if isinstance(c,dict) and c.get("gap") is not None: GAP[(c["sym"],c["anchor"])]=f(c["gap"])
    except Exception: pass
VOL=defaultdict(dict); OI=defaultdict(dict); CLOSE=defaultdict(dict)
for g in ("oi_exact.csv","oi15.csv"):
    try: rdr=list(csv.DictReader(open(H/g)))
    except FileNotFoundError: continue
    for r in rdr:
        k=(r["sym"],iso(r["expiry"]),f(r["strike"]),r["side"]); d=iso(r["date"])
        v=f(r.get("volume"),-1)
        if v>=0: VOL[k][d]=v
        o_=f(r.get("open_interest"),-1)
        if o_>0: OI[k][d]=o_          # <=0 is MISSING
        c=f(r.get("close"),-1)
        if c>0: CLOSE[k][d]=c
# which (sym,anchor) each contract belongs to, and the side/moneyness from the tape
TAPE=defaultdict(lambda: {"otm":None,"pkgshare":[0,0]})
for t in ("ticks_set.csv","batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv","p3_ticks.csv","p4_ticks.csv"):
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        k=(r["sym"],r["anchor"],iso(r["date"]),iso(r["expiry"]),f(r["strike"]),r["side"])
        d=TAPE[k]
        o_=f(r.get("otm_at_trade"),-999)
        if o_!=-999: d["otm"]=o_
        d["pkgshare"][1]+=1
        if r.get("cond") in MULTI: d["pkgshare"][0]+=1
rows=[]
for k,v in TAPE.items():
    sym,anch,date,exp,strike,side=k
    g=GAP.get((sym,anch))
    if g is None or date>=anch: continue
    ck=(sym,exp,strike,side)
    vol=VOL.get(ck,{}).get(date)
    ser=OI.get(ck,{})
    prior=[d for d in ser if d<date]
    if vol is None or vol<=0 or not prior: continue
    oi=ser[max(prior)]
    cl=CLOSE.get(ck,{})
    on=[x for x in cl if x>=anch]
    pxd=cl.get(date)
    mult=(cl[min(on)]/pxd) if (on and pxd and pxd>0) else None
    rows.append(dict(sym=sym,anch=anch,date=date,exp=exp,strike=strike,side=side,
                     vol=vol,oi=oi,voi=vol/oi,otm=v["otm"],gap=g,mult=mult,
                     pkg=v["pkgshare"][0]/v["pkgshare"][1] if v["pkgshare"][1] else 0,
                     notional=vol*(pxd or 0)*100.0))
ALL={(r["sym"],r["anch"]) for r in rows}
base=sum(1 for c in ALL if GAP[c]>=10)/len(ALL)
print("  %d contract-days with BOTH a day volume and a PRIOR open interest" % len(rows))
print("  %d cases, baseline P(gap >= +10%%) = %.0f%%" % (len(ALL),100*base))
print()
print("  THE ARTICLE'S OWN BANDS  (contract-day volume / prior OI)")
print("  %-24s%10s%8s%11s%11s%8s%9s"
      % ("band","contr-days","cases","fire rate","precision","lift","med pkg%"))
BANDS=[(3,5,"3-5x  'normal accum'"),(5,8,"5-8x"),(8,10,"8-10x 'earnings plays'"),
       (10,50,"10-50x 'scan here'"),(50,100,"50-100x 'attention'"),(100,1e18,">100x 'extraordinary'")]
for lo,hi,lab in BANDS:
    s=[r for r in rows if lo<=r["voi"]<hi]
    fc={(r["sym"],r["anch"]) for r in s}
    if not fc: print("  %-24s%10d  none" % (lab,len(s))); continue
    prec=sum(1 for c in fc if GAP[c]>=10)/len(fc)
    print("  %-24s%10d%8d%10.0f%%%10.0f%%%7.2fx%8.0f%%"
          % (lab,len(s),len(fc),100*len(fc)/len(ALL),100*prec,prec/base,
             100*st.median([r["pkg"] for r in s])))
print()
print("  CUMULATIVE, as a scanner would use it (>= threshold)")
print("  %-16s%10s%8s%11s%11s%8s%12s"
      % ("threshold","contr-days","cases","fire rate","precision","lift","$ mult"))
for T in (3,5,10,20,50,100,250):
    s=[r for r in rows if r["voi"]>=T]
    fc={(r["sym"],r["anch"]) for r in s}
    if not fc: continue
    prec=sum(1 for c in fc if GAP[c]>=10)/len(fc)
    pm=[r["mult"] for r in s if r["mult"] is not None]
    print("  %-16s%10d%8d%10.0f%%%10.0f%%%7.2fx%11s"
          % (">= %dx"%T,len(s),len(fc),100*len(fc)/len(ALL),100*prec,prec/base,
             ("%.2fx"%st.median(pm)) if pm else "-"))
print()
print("  AND THE CONTROL THE ARTICLE DOES NOT RUN: is a high ratio just a PACKAGE?")
for T in (10,50,100):
    s=[r for r in rows if r["voi"]>=T]
    if not s: continue
    out=[r for r in s if r["pkg"]<0.5]; pk=[r for r in s if r["pkg"]>=0.5]
    for lab,g in (("outright",out),("package-dominated",pk)):
        fc={(r["sym"],r["anch"]) for r in g}
        if len(fc)<4: continue
        prec=sum(1 for c in fc if GAP[c]>=10)/len(fc)
        print("    >=%3dx  %-20s %4d contract-days, %3d cases, precision %3.0f%%  lift %.2fx"
              % (T,lab,len(g),len(fc),100*prec,prec/base))
