"""reach_w on a HOLDOUT: panel_intra.csv - different period, different interval.

panel_parts is Aug-Oct 2026 at 5-minute. panel_intra is Jan-Oct 2026 at hourly.
reach_w is a premium-weighted STRIKE measure, so the bar interval does not enter
it - this is a genuine out-of-sample test of the same statistic.

NO FITTING. The threshold and the sign were fixed on panel_parts. One run.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, math, pathlib, random, statistics as st, sys
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
px = json.loads((H / "broad_daily.json").read_text())
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
def ed(s):
    import datetime as dt
    return dt.date.fromisoformat(s) if "-" in s else dt.date(2000+int(s[:2]),int(s[2:4]),int(s[4:6]))
def build(fn):
    R=defaultdict(list); gap={}
    for r in csv.DictReader(open(H/fn)):
        if r["date"]>=r["anchor"] or r["side"]!="P": continue
        k=(r["sym"],r["anchor"]); gap[k]=f(r["gap"]); R[k].append(r)
    out=[]
    for k,rs in R.items():
        sp=px.get(k[0]) or {}
        wr=[]; wt=[]
        for x in rs:
            v=f(x["volume"]); a=f(x["ask_volume"]); b=f(x["bid_volume"]); c=f(x["close"])
            if v<=0 or c<=0 or a+b<=0 or a/(a+b)<0.75: continue
            S=sp.get(x["date"]); iv=f(x["iv"])
            try: dte=max((ed(x["expiry"])-ed(x["date"])).days,1)
            except Exception: continue
            if not S or iv<=0.03: continue
            im=S*iv*math.sqrt(dte/365.0)
            if im<=0: continue
            wr.append((S-f(x["strike"]))/im); wt.append(v*c*100)
        if len(wr)<10 or sum(wt)<=0: continue
        out.append(dict(case=k, down=(gap[k]<=-10),
                        reach_w=sum(a*b for a,b in zip(wr,wt))/sum(wt)))
    return out
def auc(v,l):
    p=[x for x,y in zip(v,l) if y]; q=[x for x,y in zip(v,l) if not y]
    if not p or not q: return None
    return sum((1.0 if a>b else 0.5 if a==b else 0.0) for a in p for b in q)/(len(p)*len(q))
rnd=random.Random(7)
for fn,lbl in (("panel_parts.csv","panel_parts  (where it was found)"),
               ("panel_intra.csv","panel_intra  HOLDOUT"),
               ("panel_hourly_oos.csv","panel_hourly_oos  HOLDOUT"),
               ("panel_oos1h.csv","panel_oos1h  HOLDOUT")):
    try: rows=build(fn)
    except FileNotFoundError: continue
    nd=sum(r["down"] for r in rows)
    if len(rows)<20 or nd<5 or nd==len(rows):
        print("  %-36s%4d cases  too few" % (lbl,len(rows))); continue
    lab=[r["down"] for r in rows]
    a=auc([r["reach_w"] for r in rows],lab)
    bs=[]
    for _ in range(3000):
        s=[rows[rnd.randrange(len(rows))] for _ in rows]
        x=auc([r["reach_w"] for r in s],[r["down"] for r in s])
        if x: bs.append(x)
    bs.sort()
    lo10=[r for r in rows if r["reach_w"]<0.10]
    d10=sum(1 for r in lo10 if r["down"])
    print("  %-36s%4d cases  %2d DOWN/%2d UP   AUC %.3f  [%.3f,%.3f]   reach<0.10: %d/%d = %.0f%% down (base %.0f%%)"
          % (lbl,len(rows),nd,len(rows)-nd,a,bs[75],bs[2924],
             d10,len(lo10),100*d10/max(len(lo10),1),100*nd/len(rows)))
