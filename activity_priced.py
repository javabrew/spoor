"""IS THE MAGNITUDE IN ACTIVITY ALREADY IN THE PRICE?

If busy cases move more AND the option market has already charged for it, then
activity is not an edge - it is a correctly-priced warning. The test is the one
that matters economically: does the realised move beat the move the chain was
IMPLYING at the time?

IMPLIED MOVE, from the tape itself, at the trade:
    nearest-the-money call + put in the same expiry, on the LAST pre-anchor
    session, divided by spot at that trade. For a short-dated expiry straddling
    the event this is the market's own expected move.
REALISED = |gap| on the anchor session.

So: ratio = |gap| / implied. Above 1 means the chain underpriced the move.
Then split by ACTIVITY to see whether busier cases beat their own implied move
MORE - which is what would make activity an edge rather than a warning.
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
SESS=defaultdict(lambda: defaultdict(float))
ATM=defaultdict(dict)       # (case, expiry) -> {side: (absmoney, px, spot)}
for k,v in o.items():
    sym,anch,date,ts,exp,strike,side=k
    SESS[(sym,anch)][iso(date)]+=v["prem"]
    if v["otm"] is None or v["px"]<=0: continue
    key=((sym,anch),iso(exp),iso(date))
    cur=ATM[key].get(side)
    am=abs(v["otm"])
    if cur is None or am<cur[0]: ATM[key][side]=(am,v["px"],v.get("spot") or 0)
SPOT=defaultdict(dict)
for t in TAPES:
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        sp=f(r.get("spot_at_trade"))
        if sp>0: SPOT[(r["sym"],r["anchor"])][iso(r["date"])]=sp
R=[]
for c,ss in SESS.items():
    g=GAP.get(c)
    if g is None or len(ss)<3: continue
    ds=sorted(ss); last=ds[-1]
    sp=SPOT.get(c,{}).get(last)
    if not sp: continue
    best=None
    for key,sides in ATM.items():
        if key[0]!=c or key[2]!=last: continue
        if "C" not in sides or "P" not in sides: continue
        amC,pxC,_=sides["C"]; amP,pxP,_=sides["P"]
        if max(amC,amP)>4.0: continue            # both legs must be near the money
        sk=(amC+amP, (pxC+pxP)/sp*100.0)
        if best is None or sk[0]<best[0]: best=sk
    if best is None: continue
    imp=best[1]
    if imp<=0: continue
    half=len(ds)//2
    base=st.median([ss[d] for d in ds[:half]])
    R.append(dict(case=c,gap=g,absgap=abs(g),imp=imp,ratio=abs(g)/imp,
                  total=sum(ss.values()),
                  ramp=(st.median([ss[d] for d in ds[half:]])/base) if base>0 else None))
print("  %d cases with a near-the-money straddle on the last pre-anchor session" % len(R))
print("    median implied move %.1f%%   median realised |gap| %.1f%%   median ratio %.2f"
      % (st.median([r["imp"] for r in R]),st.median([r["absgap"] for r in R]),
         st.median([r["ratio"] for r in R])))
print("    cases where the move BEAT its own implied: %d of %d (%.0f%%)"
      % (sum(1 for r in R if r["ratio"]>1),len(R),100*sum(1 for r in R if r["ratio"]>1)/len(R)))
print()
print("  DOES BUSIER MEAN IT BEATS ITS OWN IMPLIED MOVE MORE OFTEN?")
rnd=random.Random(99)
for key,lab in (("total","total option premium"),("ramp","premium vs its own early-span base")):
    s=[r for r in R if r.get(key) is not None]
    if len(s)<20: continue
    s.sort(key=lambda r:r[key])
    h=len(s)//2
    lo_,hi_=s[:h],s[h:]
    a=sum(1 for r in hi_ if r["ratio"]>1)/len(hi_)
    b=sum(1 for r in lo_ if r["ratio"]>1)/len(lo_)
    z=[]
    for _ in range(10000):
        x=[rnd.choice(hi_) for _ in hi_]; y=[rnd.choice(lo_) for _ in lo_]
        z.append(sum(1 for r in x if r["ratio"]>1)/len(x)-sum(1 for r in y if r["ratio"]>1)/len(y))
    z.sort()
    print("    %-38s busy half %.0f%% vs quiet half %.0f%%  diff %+.0f pts  CI [%+.0f, %+.0f]%s"
          % (lab,100*a,100*b,100*(a-b),100*z[int(.025*len(z))],100*z[int(.975*len(z))],
             "  off zero" if z[int(.025*len(z))]>0 else "  includes zero"))
    print("      median ratio: busy %.2f  quiet %.2f"
          % (st.median([r["ratio"] for r in hi_]),st.median([r["ratio"] for r in lo_])))
print()
print("  AND THE STRAIGHT ECONOMICS: buy the straddle on every case, hold to the anchor")
print("    a straddle pays |gap| - implied, as a fraction of the premium:")
pnl=[(r["absgap"]-r["imp"])/r["imp"] for r in R]
print("      mean %+.1f%%   median %+.1f%%   win rate %.0f%%"
      % (100*st.mean(pnl),100*st.median(pnl),100*sum(1 for x in pnl if x>0)/len(pnl)))
s=sorted(R,key=lambda r:-r["total"])[:len(R)//3]
p2=[(r["absgap"]-r["imp"])/r["imp"] for r in s]
print("      busiest third only: mean %+.1f%%   median %+.1f%%   win rate %.0f%%  (n=%d)"
      % (100*st.mean(p2),100*st.median(p2),100*sum(1 for x in p2 if x>0)/len(p2),len(p2)))
