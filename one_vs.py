"""ONE VERTICAL, WORKED THROUGH. Can we derive the side from what we hold?

The user, 2026-11-10: "Look for a single VS that we suspect and try to derive
direction".

The route that has not been tried: compare each leg's print price to the OTHER
prints in that same contract on that same day. A complex order's legs are
priced as allocations, but the allocation still has to be somewhere inside the
day's traded range. If the LOWER leg printed at the top of its own day's range
and the UPPER leg at the bottom of its own, that is consistent with buying the
lower and selling the upper - a bull spread. If reversed, a bear spread.
"""
import csv, statistics as st
from collections import defaultdict
C={(r["sym"],r["anchor"]):r for r in csv.DictReader(open("MIXED_tick_pre4_allbands.csv"))}
R=[r for r in csv.DictReader(open("playground_orders.csv")) if r["is_anchor"]=="0"]
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
MULTI=set("fgijohp")
def show(sym,anch):
    v=[r for r in R if r["sym"]==sym and r["anchor"]==anch]
    cl=[r for r in v if r["side"]=="C"]
    G=sorted({f(r["strike"]) for r in cl})
    I=defaultdict(list)
    for r in cl: I[(r["ts"],r["expiry"])].append(r)
    cands=[]
    for (ts,exp),g in I.items():
        bys={f(r["strike"]):r for r in g}
        for s,r in bys.items():
            i=G.index(s)
            for step in (1,2):
                if i+step>=len(G): break
                r2=bys.get(G[i+step])
                if r2 is None or f(r["lots"],0)!=f(r2["lots"],0): continue
                if f(r["lots"],0)<20: continue
                o=min(f(r["otm_at_trade"],-99) or -99,f(r2["otm_at_trade"],-99) or -99)
                if o<5: continue
                cands.append((r,r2))
    print("="*104)
    print("%s %s   gap %+.1f%%   %d candidate far-OTM call verticals >=20 lots"
          % (sym,anch,f(C[(sym,anch)]["gap"]),len(cands)))
    for lo,hi in cands:
        if f(lo["strike"])>f(hi["strike"]): lo,hi=hi,lo
        print()
        print("  THE SPREAD:  %s  %s/%s C  exp %s   %.0f lots each   spot %.2f"
              % (lo["date"],lo["strike"].rstrip("0").rstrip("."),hi["strike"].rstrip("0").rstrip("."),
                 lo["expiry"],f(lo["lots"],0),f(lo["spot_at_trade"],0)))
        print("    time %s   cond %s / %s   net debit if bull: %.2f"
              % (lo["ts"][11:19],(lo["cond"] or "blank"),(hi["cond"] or "blank"),
                 f(lo["price"],0)-f(hi["price"],0)))
        for leg,lab in ((lo,"LOWER"),(hi,"UPPER")):
            # every other print in this contract on this day
            same=[x for x in v if x["side"]=="C" and x["strike"]==leg["strike"]
                  and x["expiry"]==leg["expiry"] and x["date"]==leg["date"]]
            px=[f(x["price"],0) for x in same if f(x["price"],0)>0]
            pos=None
            if len(px)>2:
                lo_,hi_=min(px),max(px)
                if hi_>lo_: pos=100*(f(leg["price"],0)-lo_)/(hi_-lo_)
            print("    %-6s %6sC  price %6.2f   OTM %5.1f%%  dOI %+6s  prints that day %3d  day range %s  -> leg at %s of range"
                  % (lab,leg["strike"].rstrip("0").rstrip("."),f(leg["price"],0),
                     f(leg["otm_at_trade"],0),(leg["doi"] or "-"),len(same),
                     ("%.2f-%.2f"%(min(px),max(px))) if px else "-",
                     ("%3.0f%%"%pos) if pos is not None else "n/a"))
            mu=f(leg["multiple"])
            print("           exit %s  -> %s" % ((leg["anchor_close"] or "-"),("%.2fx"%mu) if mu is not None else "-"))
for s,a in (("PNR","2026-10-27"),("BLDR","2026-10-29"),("HAS","2026-10-20")):
    show(s,a)
