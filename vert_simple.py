"""THE SIMPLE VERSION. Lower strike with volume at time T; next or second-next
strike up, same volume, same time. That is a vertical.

The user, 2026-11-10: "Check the lower strike with volume and time, then check
the next or second next up same volume same time, what's so hard?"

Nothing. My earlier search imposed >=20 lots a leg, >=5% OTM on both, and the
exchange's complex flag, which cut it to 22 pairs. This imposes none of that.
"""
import csv
from collections import defaultdict, Counter
C={(r["sym"],r["anchor"]):r for r in csv.DictReader(open("MIXED_tick_pre4_allbands.csv"))}
EARN={(r["sym"],r["anchor"]) for r in csv.DictReader(open("EARN_tick_pre4_allbands.csv"))}
R=[r for r in csv.DictReader(open("playground_orders.csv"))
   if r["is_anchor"]=="0" and (r["sym"],r["anchor"]) in C and r["side"]=="C"]
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
# the strike grid actually traded, per name and expiry
GRID=defaultdict(set)
for r in R: GRID[(r["sym"],r["expiry"])].add(f(r["strike"]))
G={k:sorted(v) for k,v in GRID.items()}
# orders keyed by instant
I=defaultdict(list)
for r in R: I[(r["sym"],r["anchor"],r["ts"],r["expiry"])].append(r)
pairs=[]
for (sym,anch,ts,exp),v in I.items():
    if len(v)<2: continue
    g=G[(sym,exp)]
    idx={s:i for i,s in enumerate(g)}
    bys={f(r["strike"]):r for r in v}
    for s,r in bys.items():
        i=idx.get(s)
        if i is None: continue
        for step in (1,2):
            if i+step>=len(g): break
            s2=g[i+step]
            r2=bys.get(s2)
            if r2 is None: continue
            if f(r["lots"],0)!=f(r2["lots"],0): continue     # SAME volume, exactly
            pairs.append((sym,anch,exp,s,s2,step,f(r["lots"],0),r,r2))
print("  SAME INSTANT, SAME SIZE EXACTLY, 1 OR 2 STRIKES APART, CALLS")
print("    %d pairs over %d cases" % (len(pairs),len({(p[0],p[1]) for p in pairs})))
print()
print("  by strike step:        %s" % dict(Counter(p[5] for p in pairs)))
print("  by size:               %s" % dict(sorted(Counter(min(int(p[6]),50) for p in pairs).items())[:8]))
cd=Counter()
for p in pairs:
    s=({c for c in p[7]["cond"].split(",") if c}|{c for c in p[8]["cond"].split(",") if c})
    cd["+".join(sorted(s)) or "blank"]+=1
print("  by condition code:     %s" % dict(cd.most_common(6)))
print()
# how many are exchange-flagged complex, and how many would my old filter have kept
MULTI=set("fgijohp")
flag=[p for p in pairs if ({c for c in p[7]["cond"].split(",") if c}|{c for c in p[8]["cond"].split(",") if c}) & MULTI]
big=[p for p in flag if p[6]>=20]
otm=[p for p in big if min(f(p[7]["otm_at_trade"],-99) or -99, f(p[8]["otm_at_trade"],-99) or -99)>=5]
print("  exchange-flagged complex        : %5d pairs  %3d cases" % (len(flag),len({(p[0],p[1]) for p in flag})))
print("  ...and >=20 lots                : %5d pairs  %3d cases" % (len(big),len({(p[0],p[1]) for p in big})))
print("  ...and both legs >=5%% OTM       : %5d pairs  %3d cases   <- what I searched before" % (len(otm),len({(p[0],p[1]) for p in otm})))
print()
base=sum(1 for r in C.values() if r["segment"] in ("UP10","UP_SOME"))/len(C)
print("  UP>=+3%% rate, all %d cases of tape: %.0f%%" % (len(C),100*base))
for lab,sel in (("any such pair",pairs),("exchange-flagged",flag),(">=20 lots",big),
                ("both legs OTM>=5%",otm)):
    cs={(p[0],p[1]) for p in sel}
    if not cs: continue
    u=sum(1 for k in cs if C[k]["segment"] in ("UP10","UP_SOME"))
    e={k for k in cs if k in EARN}
    eu=sum(1 for k in e if C[k]["segment"] in ("UP10","UP_SOME"))
    print("    %-22s %3d cases  %2d UP (%3.0f%%)   earnings cell: %2d cases %2d UP" % (
      lab,len(cs),u,100*u/len(cs),len(e),eu))
