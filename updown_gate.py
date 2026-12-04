"""THE USER'S DESIGN: gate on high IV, then compare UP10 vs DOWN10.

The user, 2026-11-08: "In this case we need to select high IV and compare UP10
and DOWN10 groups. They shoid be undistinquishable at the time of selection"

This fixes what broke every comparison today. UP10-vs-FLAT compared a high-vol
population drawn from gap lists against a low-vol population drawn from control
screens (iv-gap-is-static: 1.8x the implied move on DAY ONE, ratio into the
anchor identical). UP10-vs-DOWN10 behind a common IV gate has:
  - the same segment (both EARNINGS, R18)
  - the same selection mechanism (both from the same panel draw)
  - the same gate, applied on PRE-anchor data only
so the arms differ ONLY in the direction of the outcome, which is the premise.

NO OPRA CODES WITHOUT TICKS. The user: "Without ticks you don't have the OPRA
labels, but try." So spread legs CANNOT be excluded here - clause a, the only
filter that has never failed, is unavailable. bid_volume/ask_volume and count
(clip size) are the partial substitutes. This is recorded as a known weakness,
not worked around.

STAGE 1 ONLY in this script: is the gate actually balancing the arms? Measured
on PRE rows, anchor and post dropped (feedback-drop-anchor-day-rows).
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
SP=pathlib.Path(SPOOR_SCRATCH)
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
C=defaultdict(lambda: {"grp":None,"gap":None,"atm":{},"prem":0.0,"vol":0.0,
                       "rows":0,"spot":[],"ask":0.0,"bid":0.0,"cnt":[]})
rd=csv.DictReader(open(H/"panel_sched.csv"))
n=0
for r in rd:
    n+=1
    if r.get("half")!="PRE": continue              # PRE only: no anchor, no post
    k=(r["sym"],r["anchor"]); c=C[k]
    c["grp"]=r["grp"]; c["gap"]=f(r["gap"]); c["rows"]+=1
    v=f(r.get("volume"),0.0) or 0.0; cl=f(r.get("close"),0.0) or 0.0
    c["prem"]+=v*cl*100.0; c["vol"]+=v
    sp=f(r.get("spot"))
    if sp: c["spot"].append(sp)
    av=f(r.get("ask_volume"),0.0) or 0.0; bv=f(r.get("bid_volume"),0.0) or 0.0
    c["ask"]+=av; c["bid"]+=bv
    ct=f(r.get("count"),0.0) or 0.0
    if ct>0: c["cnt"].append(ct)
    iv=f(r.get("imp_volatility")); m=f(r.get("moneyness")); s=r.get("sessions_before")
    if iv and iv>0 and m is not None and s not in (None,""):
        am=abs(m-1.0); cur=c["atm"].get(s)
        if cur is None or am<cur[0]: c["atm"][s]=(am,iv)
print("  %d panel rows read; %d cases with PRE rows" % (n,len(C)), flush=True)
R=[]
for k,c in C.items():
    if c["grp"] not in ("EARN_GAP_UP","EARN_GAP_DOWN") or not c["atm"]: continue
    ivs=[v[1] for v in c["atm"].values()]
    R.append(dict(case=k,grp=c["grp"],gap=c["gap"],
                  iv=st.median(ivs), iv_first=c["atm"][max(c["atm"],key=lambda s:float(s))][1],
                  prem=c["prem"], vol=c["vol"], rows=c["rows"],
                  spot=st.median(c["spot"]) if c["spot"] else None,
                  askshare=c["ask"]/(c["ask"]+c["bid"]) if (c["ask"]+c["bid"])>0 else None,
                  clip=st.median(c["cnt"]) if c["cnt"] else None))
up=[r for r in R if r["grp"]=="EARN_GAP_UP"]; dn=[r for r in R if r["grp"]=="EARN_GAP_DOWN"]
print("  UP %d cases   DOWN %d cases" % (len(up),len(dn)))
rnd=random.Random(314)
def ci(a,b,key):
    A=[r[key] for r in a if r[key] is not None]; B=[r[key] for r in b if r[key] is not None]
    if len(A)<10 or len(B)<10: return None
    d=st.median(A)-st.median(B); z=[]
    for _ in range(4000):
        x=[rnd.choice(A) for _ in A]; y=[rnd.choice(B) for _ in B]
        z.append(st.median(x)-st.median(y))
    z.sort(); return d,z[int(.025*len(z))],z[int(.975*len(z))],st.median(A),st.median(B)
def report(lab,a,b):
    print("\n  === %s ===   UP %d  DOWN %d" % (lab,len(a),len(b)))
    print("  %-22s%12s%12s%12s%22s" % ("property","UP med","DOWN med","diff","95% CI"))
    for key in ("iv","iv_first","prem","vol","rows","spot","askshare","clip"):
        out=ci(a,b,key)
        if out is None: continue
        d,lo,hi,ma,mb=out
        flag="  <- DIFFERENT" if (lo>0 or hi<0) else ""
        print("  %-22s%12.4g%12.4g%12.4g   [%8.4g,%8.4g]%s" % (key,ma,mb,d,lo,hi,flag))
report("UNGATED - all earnings gap cases",up,dn)
allc=up+dn
for q,lab in ((0.5,"top HALF by ATM IV"),(0.25,"top QUARTER by ATM IV")):
    thr=sorted(r["iv"] for r in allc)[int((1-q)*len(allc))]
    a=[r for r in up if r["iv"]>=thr]; b=[r for r in dn if r["iv"]>=thr]
    report("%s (IV >= %.3f)" % (lab,thr),a,b)
json.dump([{"sym":r["case"][0],"anchor":r["case"][1],"grp":r["grp"],"gap":r["gap"],
            "iv":r["iv"]} for r in R], open(SP/"updown_cases.json","w"))
print("\n  wrote updown_cases.json (%d cases)" % len(R))
