"""CEILING TEST ON 5-MINUTE DATA, with a permuted baseline.

Every null so far is at DAILY resolution, where one worked order is averaged
into a bar with everything else that traded. The open question is whether finer
data has a higher ceiling.

At 96 cases a freely-fitted multi-feature score reaches a high AUC on noise
alone, so the ceiling is only meaningful against a PERMUTED ceiling - the same
free fitting on shuffled outcomes.

INTRADAY-ONLY FEATURES (invisible in a daily bar):
  burst      largest single-bar put volume / the case's total put volume
  conc       share of put volume in the top 3 bars
  late       share of put volume in the last hour of the last pre-event session
  askspread  ask share in the top-volume bar minus ask share overall
  nbars      number of distinct bars with put volume
  clipmax    largest bar's volume/count
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, math, pathlib, random, statistics as st, sys
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
PANEL = H / (sys.argv[1] if len(sys.argv) > 1 else "panel_parts.csv")
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
bars = defaultdict(list); gap = {}; grp = {}
for r in csv.DictReader(open(PANEL)):
    if r["date"] >= r["anchor"] or r["side"] != "P": continue
    k = (r["sym"], r["anchor"])
    gap[k] = f(r["gap"]); grp[k] = r["grp"]
    bars[k].append(dict(ts=r["ts"], date=r["date"], v=f(r["volume"]),
        cnt=f(r["count"]) if "count" in r else 0.0,
        a=f(r["ask_volume"]), b=f(r["bid_volume"]), c=f(r["close"])))
rows = []
for k, bs in bars.items():
    bs = [x for x in bs if x["v"] > 0]
    if len(bs) < 20: continue
    tot = sum(x["v"] for x in bs)
    if tot <= 0: continue
    byts = defaultdict(float)
    for x in bs: byts[x["ts"]] += x["v"]
    ordered = sorted(byts.values(), reverse=True)
    top = max(byts, key=byts.get)
    topb = [x for x in bs if x["ts"] == top]
    ta = sum(x["a"] for x in topb); tb = sum(x["b"] for x in topb)
    aa = sum(x["a"] for x in bs); ab = sum(x["b"] for x in bs)
    last = max(x["date"] for x in bs)
    lastbars = sorted({x["ts"] for x in bs if x["date"] == last})
    lateset = set(lastbars[-12:])
    rows.append(dict(case=k, grp=grp[k], down=(gap[k] <= -10),
        burst=ordered[0]/tot,
        conc=sum(ordered[:3])/tot,
        late=sum(x["v"] for x in bs if x["ts"] in lateset)/tot,
        askspread=((ta/(ta+tb)) if ta+tb else 0.5) - ((aa/(aa+ab)) if aa+ab else 0.5),
        nbars=len(byts),
        clipmax=max((x["v"]/x["cnt"]) for x in bs if x["cnt"] > 0) if any(x["cnt"]>0 for x in bs) else 0.0))
K = ["burst","conc","late","askspread","nbars","clipmax"]
nd = sum(r["down"] for r in rows)
print("  %s: %d cases with >=20 put bars   %d DOWN / %d UP\n"
      % (PANEL.name, len(rows), nd, len(rows)-nd))
def auc(v,l):
    p=[x for x,y in zip(v,l) if y]; q=[x for x,y in zip(v,l) if not y]
    if not p or not q: return None
    return sum((1.0 if a>b else 0.5 if a==b else 0.0) for a in p for b in q)/(len(p)*len(q))
lab=[r["down"] for r in rows]
print("  SINGLE INTRADAY FEATURES, in-sample AUC")
for k in K:
    a=auc([r[k] for r in rows],lab)
    print("    %-12s%8.3f" % (k,a))
def fit(lb):
    sg={k:0 for k in K}; cur=0.5
    for _ in range(3):
        for k in K:
            for s in (-1,0,1):
                t=dict(sg); t[k]=s
                a=auc([sum(t[j]*r[j] for j in K) for r in rows],lb)
                if a and abs(a-0.5)>abs(cur-0.5): cur=a; sg=t
    return cur,sg
real,sgn=fit(lab)
rnd=random.Random(5); perm=[]
for _ in range(200):
    rnd.shuffle(lab)
    perm.append(abs(fit(lab)[0]-0.5))
    lab=[r["down"] for r in rows]
    rnd.shuffle(lab)
perm.sort()
print("\n  CEILING fitted freely           AUC %.3f   (|AUC-0.5| = %.3f)" % (real,abs(real-0.5)))
print("  PERMUTED ceiling, same freedom  median %.3f   95th pct %.3f"
      % (0.5+st.median(perm), 0.5+perm[int(.95*len(perm))]))
print("  p = %.3f" % ((sum(1 for x in perm if x>=abs(real-0.5))+1)/(len(perm)+1)))
print("\n  VERDICT: %s" % ("the intraday ceiling BEATS what free fitting on noise produces"
      if abs(real-0.5)>perm[int(.95*len(perm))] else
      "the ceiling is within what free fitting on SHUFFLED outcomes reaches - no information"))
