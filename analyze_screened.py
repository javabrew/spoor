"""WITHIN THE DORMANCY-SCREENED DRAW: UP_SOME and DN_SOME against FLAT.

The user asked "Why not also get UP_SOME, DOWN_SOME?" and the answer is that
they should never have been dropped. Two reasons:

1. THEY ARE ALREADY VOLATILITY-MATCHED. UP_SOME, DN_SOME and FLAT all came out
   of the SAME dormancy-screened BATCH1 draw, so median w17 is 4.06 / 4.12 /
   3.91 - a ratio of 1.04x. The confound that makes UP10-vs-FLAT unreadable
   (2.20x) simply does not exist here, and no new collection is needed.

2. DOSE-RESPONSE IS STRONGER EVIDENCE THAN A BINARY SPLIT. If a feature carries
   real information it should scale with the size of the move. A monotone
   FLAT < UP_SOME < UP10 pattern is far more convincing than one contrast, and
   monotonicity is part of why reach_w was worth freezing.

Scored against each feature's OWN permuted ceiling, never against 0.5.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, math, pathlib, random, statistics as st
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
TAPES = ["batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv","p3_ticks.csv","p4_ticks.csv"]
STOCKS = ["batch1_stock.csv","p1_stock.csv","p2_stock.csv","p3_stock.csv","p4_stock.csv"]
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 else e
def d2(d):  return "%s-%s-%s" % (d[:4],d[4:6],d[6:8]) if len(d)==8 else d

sealed = {(c["sym"],c["anchor"]): c for c in json.load(open(H/"PLAY148_sealed.json"))}
OI, VOL = {}, {}
for r in csv.DictReader(open(H/"oi_exact.csv")):
    k=(r["sym"], r["expiry"][:10], f(r["strike"]), r["side"], r["date"])
    oi=f(r["open_interest"], -1)
    if oi>0: OI[k]=oi                      # <=0 is MISSING, not zero
    if r["volume"]: VOL[k]=f(r["volume"])
SDV=defaultdict(dict)
for fn in STOCKS:
    try:
        for r in csv.DictReader(open(H/fn)):
            SDV[r["sym"]][r["date"]]=SDV[r["sym"]].get(r["date"],0.0)+f(r["price"])*f(r["size"])
    except FileNotFoundError: pass

orders=defaultdict(lambda: {"size":0.0,"prem":0.0,"spot":0.0})
for t in TAPES:
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        k=(r["sym"],r["anchor"],r["date"],r["ts"],r["expiry"],f(r["strike"]),r["side"])
        o=orders[k]; o["size"]+=f(r["size"]); o["prem"]+=f(r["prem"])
        sp=f(r.get("spot_at_trade"))
        if sp>0: o["spot"]=sp
per=defaultdict(lambda: dict(max_prem=0.0,max_clip=None,expo=None,size_oi=None))
for k,v in orders.items():
    sym,anch,date,ts,exp,strike,side=k
    if side!="C": continue
    c=per[(sym,anch)]
    c["max_prem"]=max(c["max_prem"], v["prem"])
    ck=(sym,iso(exp),strike,"C",d2(date))
    dv=VOL.get(ck); prior=OI.get(ck)
    if dv:
        ser=[VOL[(s2,e2,k2,r2,d)] for (s2,e2,k2,r2,d) in VOL
             if (s2,e2,k2,r2)==(sym,iso(exp),strike,"C") and d!=d2(date)]
        ser=[x for x in ser if x>0]
        if ser:
            base=st.median(ser)
            if base>0: c["max_clip"]=max(c["max_clip"] or 0, v["size"]/base)
    if prior and prior>0:
        c["size_oi"]=max(c["size_oi"] or 0, v["size"]/prior)
        nxt=sorted(d for (s2,e2,k2,r2,d) in OI if (s2,e2,k2,r2)==(sym,iso(exp),strike,"C") and d>d2(date))
        if nxt and dv:
            build=OI[(sym,iso(exp),strike,"C",nxt[0])]-prior
            sdv=SDV.get(sym,{}).get(date); spot=v["spot"]
            if build>0 and build<=dv+0.5 and sdv and spot>0:
                mny=strike/spot
                delta=0.5 if mny<=1 else max(0.05,0.5*math.exp(-6*(mny-1)))
                c["expo"]=max(c["expo"] or 0, 100*(build*delta*100*spot)/sdv)

def lab(g):
    g=f(g)
    if g>=10: return "UP10"
    if g>=3: return "UP_SOME"
    if g>-3: return "FLAT"
    if g>-10: return "DN_SOME"
    return "DOWN10"
# EVENT TYPE. UP_SOME is 45% earnings while FLAT is 6% (8-K item 2.02 within 4
# days of the anchor). Earnings cases carry elevated pre-event option activity
# for entirely known reasons, so a raw UP_SOME-vs-FLAT contrast can be an
# earnings artefact. Earnings is also the cell where detection has already come
# back null (AUC 0.506) while unscheduled gave 0.661, so the UNSCHEDULED subset
# is both the cleaner and the more interesting test.
import datetime as _dt
_cal = json.loads((H/"data/earn_cal.json").read_text())
def _sched(sym, anchor, days=4):
    e = _cal.get(sym)
    if e is None: return None
    a = _dt.date.fromisoformat(anchor); best = None
    for d, _ts in e.get("ev", []):
        try: x = _dt.date.fromisoformat(d)
        except Exception: continue
        k = abs((a-x).days)
        if best is None or k < best: best = k
    if best is None: return False
    return best <= days
by=defaultdict(list); by_u=defaultdict(list)
for k,c in sealed.items():
    if c.get("ctrl_matched"): continue        # not part of the screened draw
    if k not in per: continue
    row=dict(per[k], case=k, sched=_sched(k[0],k[1]))
    by[lab(c.get("gap"))].append(row)
    if row["sched"] is False: by_u[lab(c.get("gap"))].append(row)
print("  WITHIN THE DORMANCY-SCREENED DRAW (volatility already held constant)")
print("  collected: " + "  ".join("%s %d" % (l,len(by[l])) for l in ("UP10","UP_SOME","FLAT","DN_SOME")))

def auc(v,l):
    p=[x for x,y in zip(v,l) if y]; q=[x for x,y in zip(v,l) if not y]
    if not p or not q: return None
    return sum((1.0 if a>b else 0.5 if a==b else 0.0) for a in p for b in q)/(len(p)*len(q))
rnd=random.Random(41)
KEYS=["max_prem","max_clip","expo","size_oi"]
for pos in ("UP_SOME","DN_SOME"):
    sub=[dict(r,hit=True) for r in by[pos]]+[dict(r,hit=False) for r in by["FLAT"]]
    nu=sum(1 for r in sub if r["hit"])
    print("\n" + "="*70)
    print("  %s vs FLAT  —  %d vs %d   (same screened draw, w17 ratio ~1.04x)"
          % (pos,nu,len(sub)-nu))
    print("="*70)
    print("  %-12s%6s%6s%9s%22s%10s" % ("feature","nPOS","nFL","AUC","permuted ceiling","p"))
    for key in KEYS:
        ss=[r for r in sub if r.get(key) is not None]
        a_u=sum(1 for r in ss if r["hit"]); a_f=len(ss)-a_u
        if a_u<4 or a_f<4:
            print("  %-12s%6d%6d   n/a   (too thin)"%(key,a_u,a_f)); continue
        v=[r[key] for r in ss]; l=[r["hit"] for r in ss]
        a=auc(v,l); perm=[]
        for _ in range(3000):
            rnd.shuffle(l); x=auc(v,l)
            if x is not None: perm.append(abs(x-0.5))
        perm.sort(); p95=perm[int(.95*len(perm))]
        pv=(sum(1 for x in perm if x>=abs(a-0.5))+1)/(len(perm)+1)
        flag=" ***" if abs(a-0.5)>p95 else ""
        print("  %-12s%6d%6d%9.3f   median %.3f / 95th %.3f%8.3f%s"
              % (key,a_u,a_f,a,0.5+st.median(perm),0.5+p95,pv,flag))

for pos in ("UP_SOME","DN_SOME"):
    sub=[dict(r,hit=True) for r in by_u[pos]]+[dict(r,hit=False) for r in by_u["FLAT"]]
    nu=sum(1 for r in sub if r["hit"])
    print("\n" + "="*70)
    print("  %s vs FLAT, UNSCHEDULED ONLY  —  %d vs %d" % (pos,nu,len(sub)-nu))
    print("  earnings cases removed from BOTH arms, so a scheduled-event")
    print("  positioning effect cannot drive the result")
    print("="*70)
    if nu<4 or len(sub)-nu<4:
        print("  too thin to score"); continue
    print("  %-12s%6s%6s%9s%22s%10s" % ("feature","nPOS","nFL","AUC","permuted ceiling","p"))
    for key in KEYS:
        ss=[r for r in sub if r.get(key) is not None]
        a_u=sum(1 for r in ss if r["hit"]); a_f=len(ss)-a_u
        if a_u<4 or a_f<4:
            print("  %-12s%6d%6d   n/a   (too thin)"%(key,a_u,a_f)); continue
        v=[r[key] for r in ss]; l=[r["hit"] for r in ss]
        a=auc(v,l); perm=[]
        for _ in range(3000):
            rnd.shuffle(l); x=auc(v,l)
            if x is not None: perm.append(abs(x-0.5))
        perm.sort(); p95=perm[int(.95*len(perm))]
        pv=(sum(1 for x in perm if x>=abs(a-0.5))+1)/(len(perm)+1)
        flag=" ***" if abs(a-0.5)>p95 else ""
        print("  %-12s%6d%6d%9.3f   median %.3f / 95th %.3f%8.3f%s"
              % (key,a_u,a_f,a,0.5+st.median(perm),0.5+p95,pv,flag))

print("\n" + "="*70)
print("  DOSE-RESPONSE: does the measure scale with the size of the move?")
print("="*70)
print("  %-12s%12s%12s%12s%12s" % ("feature","FLAT","UP_SOME","UP10","monotone?"))
for key in KEYS:
    row=[]
    for l in ("FLAT","UP_SOME","UP10"):
        v=[r[key] for r in by[l] if r.get(key) is not None]
        row.append(st.median(v) if len(v)>=4 else None)
    if any(x is None for x in row):
        print("  %-12s%12s" % (key,"insufficient data in one arm")); continue
    mono = "YES up" if row[0]<row[1]<row[2] else ("YES down" if row[0]>row[1]>row[2] else "no")
    print("  %-12s%12.3f%12.3f%12.3f%12s" % (key,row[0],row[1],row[2],mono))
print("\n  monotone across FLAT < UP_SOME < UP10 is stronger evidence than any")
print("  single contrast. UP10's own volatility is higher, so read the")
print("  FLAT->UP_SOME step as the clean part of the gradient.")
