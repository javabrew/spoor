"""THE EARNINGS CALENDAR SPREAD — sell the front expiry, buy the back, same strike.

The user, 2026-11-09: "I am thinking calendar spreads when IV is high, thoughts?"

WHY IT ADDRESSES THE NAKED-STRADDLE PROBLEM: a long calendar's MAXIMUM LOSS IS
THE DEBIT PAID. The BRZE tail that needed 7 average wins to cover becomes
bounded. You are still short the move, but with a floor.

MECHANISM: before earnings the FRONT expiry carries the whole event inside a
short window, so its implied move is inflated far more than the back's - the
term structure goes into backwardation. After the event the front collapses to
almost nothing while the back keeps most of its value.

TESTED HERE: same strike, nearest the money, two expiries on the LAST
pre-anchor session. Enter at those traded prices, exit at the ANCHOR-SESSION
CLOSE of both legs.

    entry debit = back_entry - front_entry
    exit value  = back_close - front_close
    P&L         = exit value - entry debit     (per share, so x100 per spread)

Both legs priced from REAL traded prices in and REAL closes out - no model.
Same caveats as the straddle test: one 6-week window, no bid-ask, and the pool
is ENRICHED with movers (29% moved >=10% against a true ~22%), so the result is
pessimistic rather than flattered.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, math, pathlib, statistics as st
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
CLOSE=defaultdict(dict)
for g in ("oi_exact.csv","oi15.csv"):
    try: rdr=list(csv.DictReader(open(H/g)))
    except FileNotFoundError: continue
    for r in rdr:
        c=f(r.get("close"),-1)
        if c>0: CLOSE[(r["sym"],iso(r["expiry"]),f(r["strike"]),r["side"])][iso(r["date"])]=c
O=defaultdict(lambda:{"px":0.0,"otm":None}); SPOT=defaultdict(dict)
for t in ("ticks_set_clean.csv","batch1_ticks_clean.csv","p1_ticks_clean.csv",
          "p2_ticks_clean.csv","p3_ticks_clean.csv","p4_ticks_clean.csv"):
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        c=(r["sym"],r["anchor"])
        if c in HARD or c not in GAP or iso(r["date"])>=r["anchor"]: continue
        k=(c[0],c[1],iso(r["date"]),iso(r["expiry"]),f(r["strike"]),r["side"])
        d=O[k]
        if abs(f(r.get("otm_at_trade"),999))<abs(d["otm"] if d["otm"] is not None else 999):
            d["otm"]=f(r.get("otm_at_trade"))
        d["px"]=f(r["price"])
        sp=f(r.get("spot_at_trade"))
        if sp>0: SPOT[c][iso(r["date"])]=sp
# per case: the last pre-anchor session, and the strike nearest the money that
# traded in BOTH a front and a back expiry on that session
res=[]
bycase=defaultdict(list)
for k,v in O.items(): bycase[(k[0],k[1])].append((k,v))
for case,lst in bycase.items():
    anch=case[1]
    dates=sorted({k[2] for k,_ in lst})
    if not dates: continue
    last=dates[-1]
    onday=[(k,v) for k,v in lst if k[2]==last and v["px"]>0 and v["otm"] is not None]
    if not onday: continue
    byexp=defaultdict(dict)
    for k,v in onday:
        byexp[k[3]][(k[4],k[5])]=(abs(v["otm"]),v["px"])
    exps=sorted(byexp)
    if len(exps)<2: continue
    front,back=exps[0],exps[-1]
    common=set(byexp[front])&set(byexp[back])
    if not common: continue
    strike,side=min(common,key=lambda t:byexp[front][t][0])
    fe=byexp[front][(strike,side)][1]; be=byexp[back][(strike,side)][1]
    fc=CLOSE.get((case[0],front,strike,side),{})
    bc=CLOSE.get((case[0],back,strike,side),{})
    # BOTH LEGS MUST BE PRICED ON THE SAME SESSION. Taking each leg's own
    # earliest close at-or-after the anchor priced them on DIFFERENT DATES and
    # produced impossible results - negative spread values and "returns" of
    # -600%, when a long calendar's floor is -100%. Require a shared date, and
    # prefer the anchor session itself.
    shared=sorted(set(fc) & set(bc) & {x for x in fc if x>=anch})
    if not shared: continue
    xd=shared[0]
    fx=fc[xd]; bx=bc[xd]
    if bx<fx: continue          # back worth less than front at the same strike
                                # is not a priceable calendar - bad data
    sp=SPOT.get(case,{}).get(last)
    if not sp or be<=fe: continue        # a real calendar needs a net DEBIT
    debit=be-fe; exitv=bx-fx
    res.append(dict(case=case,gap=GAP[case],side=side,strike=strike,
                    front=front,back=back,fe=fe,be=be,fx=fx,bx=bx,
                    debit=debit,exitv=exitv,pnl=exitv-debit,
                    ret=(exitv-debit)/debit,spot=sp,
                    dfront=(__import__("datetime").date.fromisoformat(front)-
                            __import__("datetime").date.fromisoformat(last)).days,
                    dback=(__import__("datetime").date.fromisoformat(back)-
                           __import__("datetime").date.fromisoformat(last)).days))
print("  %d cases with a same-strike calendar priceable in and out" % len(res))
if not res: raise SystemExit("  none")
print("    median front dte %d, back dte %d" % (st.median([r["dfront"] for r in res]),
                                                st.median([r["dback"] for r in res])))
print()
def blk(lab,S):
    if len(S)<5: return
    rr=[r["ret"] for r in S]
    print("  %-26s%6d%11.0f%%%11.0f%%%9.0f%%%11.0f%%%11.0f%%"
          % (lab,len(S),100*st.mean(rr),100*st.median(rr),
             100*sum(1 for x in rr if x>0)/len(S),100*min(rr),100*max(rr)))
print("  RETURN ON THE DEBIT PAID  (long calendar: sell front, buy back)")
print("  %-26s%6s%11s%11s%9s%11s%11s"
      % ("group","cases","mean","median","win rate","worst","best"))
blk("ALL cases",res)
S=sorted(res,key=lambda r:-abs(r["gap"])); n=max(len(S)//3,1)
blk("biggest-move third",S[:n]); blk("smallest-move third",S[2*n:])
S=sorted(res,key=lambda r:-(r["be"]/r["spot"])); 
blk("highest back-leg IV third",S[:n]); blk("lowest third",S[2*n:])
print()
print("  THE SAME TAIL CASES THAT WRECKED THE NAKED STRADDLE")
for sym in ("BRZE","AXGN","FFIV","HRI","OSPN","RHI"):
    for r in res:
        if r["case"][0]==sym:
            print("    %-6s gap %+6.1f%%  %g%s  debit %.2f -> exit %.2f   return %+6.0f%%"
                  % (sym,r["gap"],r["strike"],r["side"],r["debit"],r["exitv"],100*r["ret"]))
print()
print("  WORST OUTCOMES OVERALL")
for r in sorted(res,key=lambda r:r["ret"])[:5]:
    print("    %-6s %s gap %+6.1f%%  debit %.2f -> exit %.2f  %+6.0f%%"
          % (r["case"][0],r["case"][1],r["gap"],r["debit"],r["exitv"],100*r["ret"]))
print("    (a long calendar cannot lose more than the debit, i.e. -100%)")
