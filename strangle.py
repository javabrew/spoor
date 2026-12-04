"""Would a STRANGLE have paid on the cases the detector fires on?

The user, 2026-11-10: "In SOME cases showing both UP and DOWN fires we could
indeed trade STRANGLES". Right in principle - the detector reads magnitude, not
direction (fires 19% on UP, 17% on DOWN). A strangle monetises magnitude.

The test that decides it: does the realised move EXCEED the move the market
had already priced? A long strangle on an earnings event pays only if it does.
Implied move is taken from the near-the-money straddle at the FIRE date, from
the same option closes used everywhere else - no model.
"""
import csv, statistics as st
from collections import defaultdict
CL=defaultdict(dict)        # (sym,expiry,strike,side) -> date -> close
for g in ("oi_exact.csv","oi15.csv"):
    try: rows=csv.DictReader(open(g))
    except FileNotFoundError: continue
    for r in rows:
        def iso(e): return "%s-%s-%s"%(e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
        try: c=float(r["close"])
        except (TypeError,ValueError): continue
        if c>0: CL[(r["sym"],iso(r["expiry"]),float(r["strike"]),r["side"])][iso(r["date"])]=c
FIRES=[("ENPH","2026-10-28","2026-10-22"),("FFIV","2026-10-28","2026-10-23"),
       ("ASST","2026-10-21","2026-10-19"),("GPN","2026-10-30","2026-10-29"),
       ("HAS","2026-10-20","2026-10-15"),("Z","2026-10-15","2026-10-07"),
       ("CRDO","2026-10-27","2026-10-22"),("LH","2026-10-28","2026-10-26"),
       ("NKE","2026-10-15","2026-10-13"),("CBRE","2026-10-15","2026-10-13"),
       ("RSG","2026-10-22","2026-10-19"),("HAL","2026-10-20","2026-10-19"),
       ("FDX","2026-10-29","2026-10-27"),("COHU","2026-10-29","2026-10-27"),
       ("RMBS","2026-10-27","2026-10-19"),("DHR","2026-10-22","2026-10-20"),
       ("NXT","2026-10-29","2026-10-27")]
O=[r for r in csv.DictReader(open("playground_orders.csv"))]
BY=defaultdict(list)
for r in O: BY[(r["sym"],r["anchor"])].append(r)
SEG={(r["sym"],r["anchor"]):(r["segment"],float(r["gap"])) for r in csv.DictReader(open("MIXED_tick_pre4_allbands.csv"))}
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
print("  %-6s %-11s %7s %8s %9s %10s %9s" % ("sym","fire date","gap%","implied%","realised%","exceeded?","strangle"))
ex=0; tot=0; mults=[]
for sym,anch,fd in FIRES:
    rows=[r for r in BY[(sym,anch)] if r["date"]==fd]
    if not rows: continue
    spot=max((f(r["spot_at_trade"]) or 0) for r in rows)
    if not spot: continue
    exp=max(set(r["expiry"] for r in rows), key=lambda e: sum(1 for r in rows if r["expiry"]==e))
    ks=sorted({f(r["strike"]) for r in rows if r["expiry"]==exp})
    if not ks: continue
    atm=min(ks,key=lambda k:abs(k-spot))
    c=CL.get((sym,exp,atm,"C"),{}).get(fd); p=CL.get((sym,exp,atm,"P"),{}).get(fd)
    if not (c and p): continue
    impl=100*(c+p)/spot
    seg,gap=SEG[(sym,anch)]
    real=abs(gap)
    # the strangle actually held: same ATM strike both sides, entry at the fire
    # date close, exit at the anchor close
    ca=CL.get((sym,exp,atm,"C"),{}); pa=CL.get((sym,exp,atm,"P"),{})
    on=[d for d in ca if d>=anch]; on2=[d for d in pa if d>=anch]
    mult=None
    if on and on2:
        d0=min(on); d1=min(on2)
        if d0==d1: mult=(ca[d0]+pa[d1])/(c+p)
    tot+=1; good=real>impl; ex+=1 if good else 0
    if mult is not None: mults.append(mult)
    print("  %-6s %-11s %7.1f %8.1f %9.1f %10s %9s"
          % (sym,fd,gap,impl,real,"YES" if good else "no",
             ("%.2fx"%mult) if mult is not None else "-"))
print()
print("  realised move beat the priced move in %d of %d fires (%.0f%%)" % (ex,tot,100*ex/tot if tot else 0))
if mults:
    print("  ATM straddle held through the event: mean %.2fx  median %.2fx  (n=%d)"
          % (st.mean(mults),st.median(mults),len(mults)))
    print("  profitable in %d of %d" % (sum(1 for m in mults if m>1),len(mults)))
