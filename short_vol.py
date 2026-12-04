"""SELLING THE PRE-EARNINGS STRADDLE — a trade idea that fell out of the spoor work.

The user, 2026-11-09: "have you spotted another trading idea?"

What was measured incidentally: implied move 10.8% median against a realised
5.3%, only 17% of cases beating their own implied, and the BUSIEST THIRD losing
60.7% when BOUGHT. The sell side of that is a strategy.

STRUCTURE TESTED: on the last pre-anchor session, sell the near-the-money
straddle in the expiry straddling the event. Collect the premium. Buy it back at
the anchor-session close, paying the realised move.

    P&L per case, as a % of spot = implied_move - |gap|

THIS POOL IS HOSTILE TO THE TRADE, which is the point. It was drawn to CONTAIN
big movers - 20% UP10 against a true earnings rate of 11.3% - so a short-vol
result here is pessimistic, not flattered.

WHAT THIS CANNOT TELL US, stated up front:
  - ONE 6-week window (Oct 2026). A short-vol strategy's whole risk is the tail
    and 6 weeks cannot sample it (feedback-test-tails-on-tail-samples - the user
    has caught me on exactly this twice).
  - Held to the ANCHOR CLOSE, not to expiry, so this is the event move only.
  - No bid-ask, no margin, no assignment. A naked straddle is unbounded; any
    real version needs wings and that changes the economics.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, math, pathlib, random, statistics as st
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
HARD={(v["sym"],v["anchor"]) for v in json.load(open(H/"EXCLUDE.json")).values()
      if any(r["reason"] in ("TRUNCATED","NO_TICKS") for r in v["reasons"])}
def f(x,d=0.0):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
GAP={}
for p in ("broad_gaps.json","broad_gaps_10pct.json","SCHED_PLAY80_sealed.json","PLAY148_sealed.json",
          "BATCH1_sealed.json","HOLDOUT_sealed.json","BATCH2_sealed.json","ARM18_sealed.json","earn5m_draw.json"):
    try:
        d=json.load(open(H/p))
        for c in (d if isinstance(d,list) else []):
            if isinstance(c,dict) and c.get("gap") is not None: GAP[(c["sym"],c["anchor"])]=f(c["gap"])
    except Exception: pass
O=defaultdict(lambda:{"px":0.0,"otm":None,"prem":0.0}); SPOT=defaultdict(dict); CPREM=defaultdict(float)
for t in ("ticks_set_clean.csv","batch1_ticks_clean.csv","p1_ticks_clean.csv",
          "p2_ticks_clean.csv","p3_ticks_clean.csv","p4_ticks_clean.csv"):
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        c=(r["sym"],r["anchor"])
        if c in HARD or c not in GAP or iso(r["date"])>=r["anchor"]: continue
        k=(c[0],c[1],iso(r["date"]),iso(r["expiry"]),f(r["strike"]),r["side"])
        d=O[k]; d["px"]=f(r["price"]); d["prem"]+=f(r["prem"])
        o_=f(r.get("otm_at_trade"),-999)
        if o_!=-999: d["otm"]=o_
        sp=f(r.get("spot_at_trade"))
        if sp>0: SPOT[c][iso(r["date"])]=sp
        CPREM[c]+=f(r["prem"])
ATM=defaultdict(dict)
for k,v in O.items():
    if v["otm"] is None or v["px"]<=0: continue
    key=((k[0],k[1]),k[2],k[3]); am=abs(v["otm"]); cur=ATM[key].get(k[5])
    if cur is None or am<cur[0]: ATM[key][k[5]]=(am,v["px"])
best={}
for (case,date,exp),sd in ATM.items():
    if "C" not in sd or "P" not in sd: continue
    amC,pxC=sd["C"]; amP,pxP=sd["P"]
    if max(amC,amP)>4.0: continue
    sp=SPOT.get(case,{}).get(date)
    if not sp: continue
    r=dict(case=case,date=date,imp=(pxC+pxP)/sp*100.0,gap=GAP[case],prem=CPREM[case])
    if case not in best or date>best[case]["date"]: best[case]=r
R=[dict(v,pnl=v["imp"]-abs(v["gap"])) for v in best.values()]
print("  %d cases with a near-ATM straddle on the last pre-anchor session" % len(R))
print("    pool mix: UP10 %d  |gap|>=10%% %d  of %d  (true earnings rate is 11.3%% each side)"
      % (sum(1 for r in R if r["gap"]>=10),sum(1 for r in R if abs(r["gap"])>=10),len(R)))
print()
def block(lab,S):
    if len(S)<6: return
    p=[r["pnl"] for r in S]
    w=sum(1 for x in p if x>0)
    print("  %-30s%6d%10.2f%%%10.2f%%%9.0f%%%11.2f%%%11.2f%%"
          % (lab,len(S),st.mean(p),st.median(p),100*w/len(S),min(p),max(p)))
print("  SELL THE STRADDLE, P&L as %% OF SPOT  (positive = the seller kept money)")
print("  %-30s%6s%10s%10s%9s%11s%11s"
      % ("group","cases","mean","median","win rate","worst","best"))
block("ALL cases",R)
R.sort(key=lambda r:-r["imp"])
n=len(R)//3
block("highest-IV third",R[:n]); block("middle third",R[n:2*n]); block("lowest-IV third",R[2*n:])
R.sort(key=lambda r:-r["prem"])
block("busiest third by option $",R[:n]); block("quietest third",R[2*n:])
print()
print("  THE TAIL, which is the whole risk")
R.sort(key=lambda r:r["pnl"])
print("    %-6s%-12s%9s%10s%10s" % ("sym","anchor","implied","|gap|","P&L"))
for r in R[:6]:
    print("    %-6s%-12s%8.1f%%%9.1f%%%9.1f%%" % (r["case"][0],r["case"][1],r["imp"],abs(r["gap"]),r["pnl"]))
tot=sum(r["pnl"] for r in R)
print("    sum of all P&L: %+.1f%% of spot across %d cases  = %+.2f%% per case"
      % (tot,len(R),tot/len(R)))
worst=R[0]["pnl"]; mean=st.mean([r["pnl"] for r in R])
print("    the single worst case is %.1fx the mean gain - it takes %.0f average wins to cover one"
      % (abs(worst)/mean if mean>0 else float("nan"),abs(worst)/mean if mean>0 else float("nan")))
