"""IS ACTIVITY ITSELF THE TELL?

The user, 2026-11-08: "Activity is not a 'tell'?"

Right pushback. I have been matching activity away as a confound, which assumes
it is noise. If activity predicts the outcome, matching it away DISCARDS THE
EDGE. So measure it directly, three ways:

  1 MAGNITUDE  does activity rank |gap|?           (a straddle is tradeable)
  2 DIRECTION  does activity rank the SIGN of gap?  (a call is tradeable)
  3 PRICED?    do the busiest cases beat their OWN implied move? Activity that
               only tells you what IV already says is not an edge.

Two honesty constraints:
  - This pool's FLAT cases were DRAWN as controls, partly for NOT moving, so
    activity-vs-|gap| here is partly definitional (control-arm-not-independent).
    Reported, then re-run on the EARNINGS-DRAWN cases only, which were selected
    off the calendar and not off the outcome.
  - Activity must be RELATIVE, not absolute: a mega-cap trades more than a
    small-cap regardless. Used: the case's own EARLY-SPAN premium as baseline,
    which is the within-case form that worked in spoor-within-case-ramp.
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
exec(open("dollar_winner.py").read().split("W=[]")[0])
SCHED=set()
for p in ("SCHED_PLAY80_sealed.json","SCHED_TEST156_sealed.json","TEST328_sealed.json",
          "sched_draw.json","earn5m_draw.json"):
    try:
        d=json.load(open(H/p))
        for c in (d if isinstance(d,list) else []):
            if isinstance(c,dict) and c.get("sym"): SCHED.add((c["sym"],c["anchor"]))
    except Exception: pass
SESS=defaultdict(lambda: defaultdict(float)); SPOT=defaultdict(dict)
for k,v in o.items():
    sym,anch,date,ts,exp,strike,side=k
    SESS[(sym,anch)][iso(date)]+=v["prem"]
for t in TAPES:
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        sp=f(r.get("spot_at_trade"))
        if sp>0: SPOT[(r["sym"],r["anchor"])][iso(r["date"])]=sp
R=[]
for c,ss in SESS.items():
    g=GAP.get(c)
    if g is None or len(ss)<4: continue
    ds=sorted(ss); half=len(ds)//2
    early=[ss[d] for d in ds[:half]]; late=[ss[d] for d in ds[half:]]
    base=st.median(early)
    R.append(dict(case=c,gap=g,absgap=abs(g),
                  total=sum(ss.values()),
                  ramp=(st.median(late)/base) if base>0 else None,
                  last=(ss[ds[-1]]/base) if base>0 else None,
                  sched=c in SCHED))
R=[r for r in R if r["ramp"] is not None]
print("  %d cases with >=4 printing sessions and a usable own-baseline" % len(R))
print("  of those, drawn from the EARNINGS CALENDAR (not off the outcome): %d"
      % sum(1 for r in R if r["sched"]))
rnd=random.Random(1618)
def auc(s,key,lab):
    a=[r[key] for r in s if lab(r)]; b=[r[key] for r in s if not lab(r)]
    if len(a)<5 or len(b)<5: return None,0,0
    n=t=0
    for x in a:
        for y in b:
            t+=1; n+= 1 if x>y else (0.5 if x==y else 0)
    v=n/t
    z=[]
    for _ in range(4000):
        A=[rnd.choice(a) for _ in a]; B=[rnd.choice(b) for _ in b]
        nn=tt=0
        for x in A:
            for y in B: tt+=1; nn+= 1 if x>y else (0.5 if x==y else 0)
        z.append(nn/tt)
    z.sort(); return v,z[int(.025*len(z))],z[int(.975*len(z))]
for nm,S in (("ALL cases",R),("EARNINGS-DRAWN only",[r for r in R if r["sched"]])):
    print()
    print("  === %s  (n=%d) ===" % (nm,len(S)))
    print("  %-34s%9s%22s" % ("question / feature","AUC","95% CI"))
    tests=[("MAGNITUDE |gap|>=10%: total premium","total",lambda r:r["absgap"]>=10),
           ("MAGNITUDE |gap|>=10%: ramp vs own base","ramp",lambda r:r["absgap"]>=10),
           ("MAGNITUDE |gap|>=10%: last session/base","last",lambda r:r["absgap"]>=10),
           ("DIRECTION gap>0 | moved>=10%: total","total",None),
           ("DIRECTION gap>0 | moved>=10%: ramp","ramp",None)]
    for lab,key,fn in tests:
        if fn is None:
            sub=[r for r in S if r["absgap"]>=10]
            v,lo,hi=auc(sub,key,lambda r:r["gap"]>0)
        else:
            v,lo,hi=auc(S,key,fn)
        if v is None: print("  %-34s%9s%22s" % (lab,"n too small","")); continue
        flag="  <- off 0.5" if (lo>0.5 or hi<0.5) else ""
        print("  %-34s%9.3f     [%.3f, %.3f]%s" % (lab,v,lo,hi,flag))
