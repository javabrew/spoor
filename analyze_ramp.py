"""WITHIN-CASE RAMP on the 114 playground. Immune to the control mismatch.

WHY THIS EXISTS. The cross-sectional UP10-vs-FLAT contrast is confounded: the
UP10 arm was drawn without the dormancy screen and the FLAT controls with it, so
UP10 carries ~2.2x the pre-event volatility and every level feature (premium,
clip, exposure, OI) separates the arms for structural reasons.

A RAMP IS A WITHIN-CASE DIFFERENCE. Late-span activity minus early-span
activity, inside the same name, a few sessions apart. The case is its own
baseline, so volatility level, chain width, universe and regime all CANCEL.
That is what makes it readable while the arms remain unmatched.

  late  = sessions T-1..T-3   (closest to the anchor)
  early = sessions T-4..T-6
  ramp  = late - early, on the within-case SHARE of each measure

A DIFFERENCE, NEVER A RATIO - zeros are common, and dropping a zero denominator
while keeping a zero numerator manufactured a false finding on 2026-11-01.

Measures per case: call premium, put premium, call-minus-put premium share,
largest order size. Each normalised by the case's own 6-session total before
differencing, so a 31,117-print name (ORCL) and a 19-print name (TRN) are
comparable - the raw range is four orders of magnitude.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, random, statistics as st
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
TAPES = ["batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv","p3_ticks.csv","p4_ticks.csv"]
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d

sealed = {(c["sym"],c["anchor"]): c for c in json.load(open(H/"PLAY148_sealed.json"))}
# session rank within each case: 1 = closest to the anchor
sess = defaultdict(set)
recs = []
for t in TAPES:
    try: rows = list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        k=(r["sym"],r["anchor"]); sess[k].add(r["date"]); recs.append(r)
rank = {}
for k,v in sess.items():
    for i,d in enumerate(sorted(v, reverse=True), start=1): rank[(k,d)] = i

per = defaultdict(lambda: defaultdict(float))
for r in recs:
    k=(r["sym"],r["anchor"]); i=rank.get((k,r["date"]))
    if i is None or i>6: continue
    half = "late" if i<=3 else "early"
    p=f(r["prem"]); s=f(r["size"])
    per[k][half+"_"+("c" if r["side"]=="C" else "p")] += p
    per[k][half+"_n"] += 1
    per[k]["max_"+half] = max(per[k]["max_"+half], s)
    per[k]["tot"] += p

def lab(g):
    g=f(g)
    if g>=10: return "UP10"
    if g>-3 and g<3: return "FLAT"
    return "OTHER"
rows=[]
skipped=defaultdict(int)
for k,c in sealed.items():
    l=lab(c.get("gap"))
    if l=="OTHER" or k not in per: continue
    d=per[k]
    tot=d["tot"]
    if tot<=0: continue
    lc,ec = d["late_c"], d["early_c"]
    lp,ep = d["late_p"], d["early_p"]
    # BOTH HALVES MUST HAVE ORDERS. Without this, a case with no early-span
    # activity scores ramp_size = +1 by construction. 11 of 37 FLAT cases were
    # in that state against 0 of 20 UP10, which alone produced FLAT's +0.667
    # median and an apparent p=0.002 - a COVERAGE artefact, not a ramp. This is
    # the standing rule (a difference, never a ratio; require activity in both
    # windows) and omitting it manufactured a false finding on 2026-11-01 too.
    if d["late_n"] <= 0 or d["early_n"] <= 0:
        skipped[l] += 1; continue
    rows.append(dict(case=k, up=(l=="UP10"),
        ramp_call=(lc-ec)/tot,
        ramp_put=(lp-ep)/tot,
        ramp_cmp=((lc-lp)-(ec-ep))/tot,
        ramp_size=(d["max_late"]-d["max_early"])/max(d["max_late"]+d["max_early"],1),
        sessions=len(sess[k])))
nu=sum(1 for r in rows if r["up"])
print("  WITHIN-CASE RAMP  —  %d UP10 vs %d FLAT" % (nu, len(rows)-nu))
print("  dropped for having no orders in one half: %d UP10, %d FLAT"
      % (skipped["UP10"], skipped["FLAT"]))
print("  (late = T-1..T-3, early = T-4..T-6, each as a share of the case's own total)")
if nu<5 or len(rows)-nu<5:
    print("  too thin - stop"); raise SystemExit
med = st.median([r["sessions"] for r in rows])
print("  median sessions per case: %.0f" % med)

def auc(v,l):
    p=[x for x,y in zip(v,l) if y]; q=[x for x,y in zip(v,l) if not y]
    if not p or not q: return None
    return sum((1.0 if a>b else 0.5 if a==b else 0.0) for a in p for b in q)/(len(p)*len(q))
rnd=random.Random(23)
print("\n  %-12s%9s%9s%9s%22s%10s" % ("measure","med UP","med FL","AUC","permuted ceiling","p"))
for key in ("ramp_call","ramp_put","ramp_cmp","ramp_size"):
    v=[r[key] for r in rows]; l=[r["up"] for r in rows]
    a=auc(v,l)
    mu=st.median([r[key] for r in rows if r["up"]])
    mf=st.median([r[key] for r in rows if not r["up"]])
    perm=[]
    for _ in range(3000):
        rnd.shuffle(l); x=auc(v,l)
        if x is not None: perm.append(abs(x-0.5))
    perm.sort(); p95=perm[int(.95*len(perm))]
    pv=(sum(1 for x in perm if x>=abs(a-0.5))+1)/(len(perm)+1)
    flag=" ***" if abs(a-0.5)>p95 else ""
    print("  %-12s%+9.3f%+9.3f%9.3f   median %.3f / 95th %.3f%8.3f%s"
          % (key,mu,mf,a,0.5+st.median(perm),0.5+p95,pv,flag))
print("\n  A ramp is a DIFFERENCE within one case, so the arms' volatility")
print("  mismatch cancels - this is readable where the level features are not.")
print("  *** marks a measure beating its own 95th-percentile permuted ceiling.")
