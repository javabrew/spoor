"""IS UP10's IV HIGHER FROM THE START, OR DOES IT RISE INTO THE ANCHOR?

The user, 2026-11-08: "Basically you say that UP10 have higher IV than flats?
From the start?"

The earlier figure used the LAST pre-anchor session only, which cannot tell a
STATIC name property from a RAMP. So: the implied move per SESSION across the
span, both arms.

IMPLIED MOVE, per session, from the tape itself: the nearest-the-money call plus
put in one expiry (both legs within 4% of spot AT THAT TRADE), divided by that
session's spot. Same construction every session, so the path is comparable to
itself.

  HIGHER FROM THE START  -> the arms differ in a STATIC property. UP10 cases
                            were drawn from GAP LISTS, so this would be a
                            selection artefact, not an event signal.
  RISES INTO THE ANCHOR  -> something accumulates, which is the premise.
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
CAL=set()
for p in ("SCHED_PLAY80_sealed.json","TEST328_sealed.json","SCHED_TEST156_sealed.json"):
    try:
        for c in json.load(open(H/p)): CAL.add((c["sym"],c["anchor"]))
    except Exception: pass
SPOTD=defaultdict(dict)
for t in TAPES:
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        sp=f(r.get("spot_at_trade"))
        if sp>0: SPOTD[(r["sym"],r["anchor"])][iso(r["date"])]=sp
ATM=defaultdict(dict)
for k,v in o.items():
    sym,anch,date,ts,exp,strike,side=k
    if v["otm"] is None or v["px"]<=0: continue
    key=((sym,anch),iso(exp),iso(date)); am=abs(v["otm"]); cur=ATM[key].get(side)
    if cur is None or am<cur[0]: ATM[key][side]=(am,v["px"])
def seg(g): return "UP10" if g>=10 else "UP_SOME" if g>=3 else "FLAT" if g>-3 else "DN_SOME" if g>-10 else "DOWN10"
# implied move per (case, session)
IV=defaultdict(dict)
for key,sd in ATM.items():
    case,exp,d=key
    if "C" not in sd or "P" not in sd: continue
    amC,pxC=sd["C"]; amP,pxP=sd["P"]
    if max(amC,amP)>4.0: continue
    sp=SPOTD.get(case,{}).get(d)
    if not sp: continue
    tot=amC+amP; cur=IV[case].get(d)
    if cur is None or tot<cur[0]: IV[case][d]=(tot,(pxC+pxP)/sp*100.0)
R=[]
for case,path in IV.items():
    g=GAP.get(case)
    if g is None or len(path)<4: continue
    ds=sorted(path)
    R.append(dict(case=case,gap=g,seg=seg(g),cal=case in CAL,
                  path=[(d,path[d][1]) for d in ds]))
print("  %d cases with an implied move on >=4 sessions" % len(R))
print()
print("  IMPLIED MOVE BY SESSIONS-BEFORE-THE-ANCHOR  (T-1 = the eve)")
print("  %-24s%7s" % ("arm","cases") + "".join("%9s"%("T-%d"%t) for t in range(6,0,-1)))
def row(lab,s):
    if not s: return
    out="  %-24s%7d" % (lab,len(s))
    for t in range(6,0,-1):
        vals=[]
        for r in s:
            n=len(r["path"])
            if n>=t: vals.append(r["path"][n-t][1])
        out += ("%8.1f%%"%st.median(vals)) if len(vals)>=4 else "%9s"%"-"
    print(out)
up=[r for r in R if r["seg"]=="UP10"]; fl=[r for r in R if r["seg"]=="FLAT"]
row("UP10",up); row("FLAT",fl)
row("UP10 calendar-drawn",[r for r in up if r["cal"]])
row("FLAT calendar-drawn",[r for r in fl if r["cal"]])
print()
print("  THE ANSWER: first session vs last, and the RATIO")
rnd=random.Random(606)
def ci(a,b,fn):
    d=st.median([fn(r) for r in a])-st.median([fn(r) for r in b]); z=[]
    for _ in range(10000):
        x=[rnd.choice(a) for _ in a]; y=[rnd.choice(b) for _ in b]
        z.append(st.median([fn(r) for r in x])-st.median([fn(r) for r in y]))
    z.sort(); return d,z[int(.025*len(z))],z[int(.975*len(z))]
for lab,fn in (("FIRST session implied move",lambda r:r["path"][0][1]),
               ("LAST  session implied move",lambda r:r["path"][-1][1]),
               ("RATIO last/first",lambda r:r["path"][-1][1]/r["path"][0][1] if r["path"][0][1]>0 else 1.0)):
    d,lo,hi=ci(up,fl,fn)
    print("    %-30s UP10 %7.2f   FLAT %7.2f   diff %+7.2f  CI [%+.2f, %+.2f]%s"
          % (lab,st.median([fn(r) for r in up]),st.median([fn(r) for r in fl]),d,lo,hi,
             "  <- DIFFERENT" if (lo>0 or hi<0) else "  comparable"))
