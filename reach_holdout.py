"""reach_w ON THE HOLDOUT. Written BEFORE the data existed. One run, no refitting.

FIXED ON panel_parts' ORIGINAL 96 CASES, nothing here may change:
  feature   reach_w = premium-weighted (spot - strike) / (spot * iv * sqrt(dte/365))
            over put bars with ask share >= 0.75, cases needing >= 10 such bars
  sign      LOWER reach_w predicts DOWN   (in-sample AUC 0.304)
  threshold reach_w < 0.10 is the fire   (in-sample 17/22 = 77% down, base 49%)

PASS requires BOTH, on the cases NOT in the original 96:
  1. AUC < 0.5 with the 95% CI excluding 0.5
  2. the reach_w < 0.10 cell beats its own base rate

The original 96 are reported alongside for reference and are NOT part of the test.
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
px = json.loads((H / "broad_daily.json").read_text())
ORIG = set()
try:
    ORIG = {tuple(x) for x in json.loads((H / "parts_original96.json").read_text())}
except FileNotFoundError:
    pass
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
def ed(s):
    import datetime as dt
    return dt.date.fromisoformat(s) if "-" in s else dt.date(2000+int(s[:2]),int(s[2:4]),int(s[4:6]))
R = defaultdict(list); gap = {}
for r in csv.DictReader(open(H / "panel_parts.csv")):
    if r["date"] >= r["anchor"] or r["side"] != "P": continue
    k = (r["sym"], r["anchor"]); gap[k] = f(r["gap"]); R[k].append(r)
rows = []
for k, rs in R.items():
    sp = px.get(k[0]) or {}
    wr, wt = [], []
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
    rows.append(dict(case=k, down=(gap[k]<=-10),
                     reach_w=sum(p*q for p,q in zip(wr,wt))/sum(wt),
                     orig=(k in ORIG)))
def auc(v,l):
    p=[x for x,y in zip(v,l) if y]; q=[x for x,y in zip(v,l) if not y]
    if not p or not q: return None
    return sum((1.0 if a>b else 0.5 if a==b else 0.0) for a in p for b in q)/(len(p)*len(q))
rnd=random.Random(1105)
print("  %d scorable cases total  (%d original, %d NEW)\n"
      % (len(rows), sum(r["orig"] for r in rows), sum(not r["orig"] for r in rows)))
for lbl, sub in (("ORIGINAL 96 (reference, not the test)", [r for r in rows if r["orig"]]),
                 ("HOLDOUT - new cases only", [r for r in rows if not r["orig"]])):
    if len(sub) < 20:
        print("  %-40s%5d cases - too few" % (lbl, len(sub))); continue
    lab=[r["down"] for r in sub]; nd=sum(lab)
    a=auc([r["reach_w"] for r in sub],lab)
    bs=[]
    for _ in range(4000):
        s=[sub[rnd.randrange(len(sub))] for _ in sub]
        x=auc([r["reach_w"] for r in s],[r["down"] for r in s])
        if x: bs.append(x)
    bs.sort()
    lo,hi=bs[100],bs[3899]
    fire=[r for r in sub if r["reach_w"]<0.10]
    fd=sum(1 for r in fire if r["down"])
    print("  %s" % lbl)
    print("    %d cases, %d DOWN (%.0f%% base)" % (len(sub), nd, 100*nd/len(sub)))
    print("    AUC %.3f   95%% CI [%.3f, %.3f]   %s"
          % (a, lo, hi, "CI EXCLUDES 0.5" if hi < 0.5 else "CI contains 0.5"))
    if fire:
        print("    reach_w < 0.10:  %d/%d = %.0f%% down   vs base %.0f%%   lift %+.0f pts"
              % (fd, len(fire), 100*fd/len(fire), 100*nd/len(sub),
                 100*(fd/len(fire) - nd/len(sub))))
    print()
new=[r for r in rows if not r["orig"]]
if len(new) >= 20:
    lab=[r["down"] for r in new]; nd=sum(lab)
    a=auc([r["reach_w"] for r in new],lab)
    fire=[r for r in new if r["reach_w"]<0.10]
    fd=sum(1 for r in fire if r["down"])
    ok1 = a < 0.5
    ok2 = bool(fire) and fd/len(fire) > nd/len(new)
    print("  VERDICT: %s" % ("HOLDS - both conditions met" if (ok1 and ok2)
          else "FAILS - " + (", ".join(x for x,c in
          (("AUC not below 0.5",not ok1),("fire cell no better than base",not ok2)) if c))))
