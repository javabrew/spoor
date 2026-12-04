"""RATIO CALL SPREADS — excluded all evening by requiring an exact size match.

The user, 2026-11-10: "Is ratio call spread a thing here?"

Every vertical search tonight demanded lots(lower) == lots(upper). A ratio
spread does not match: buy 10 of the 35, sell 20 of the 40. For someone who
knows the move lands below the upper strike it is the cheapest structure of
all - often a credit - at the price of unlimited risk above, which is risk they
believe does not exist.

Same instant, same expiry, calls, 1-3 strikes apart, size ratio near a clean
integer other than 1:1. Descriptive only.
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
G=defaultdict(set)
for r in R: G[(r["sym"],r["expiry"])].add(f(r["strike"]))
G={k:sorted(v) for k,v in G.items()}
I=defaultdict(list)
for r in R: I[(r["sym"],r["anchor"],r["ts"],r["expiry"])].append(r)
MULTI=set("fgijohp")
found=[]
for (sym,anch,ts,exp),v in I.items():
    if len(v)<2: continue
    g=G[(sym,exp)]; idx={s:i for i,s in enumerate(g)}
    bys={f(r["strike"]):r for r in v}
    for s,r in bys.items():
        i=idx.get(s)
        if i is None: continue
        for step in (1,2,3):
            if i+step>=len(g): break
            r2=bys.get(g[i+step])
            if r2 is None: continue
            n1,n2=f(r["lots"],0),f(r2["lots"],0)
            if n1<=0 or n2<=0 or n1==n2: continue          # 1:1 handled already
            hi_,lo_=max(n1,n2),min(n1,n2)
            rat=hi_/lo_
            near=min((abs(rat-k),k) for k in (2,3,4))
            if near[0]>0.08*near[1]: continue              # near a clean integer
            cd={c for c in r["cond"].split(",") if c}|{c for c in r2["cond"].split(",") if c}
            found.append(dict(sym=sym,anch=anch,lo=r,hi=r2,n1=n1,n2=n2,ratio=near[1],
                              step=step,flag=bool(cd&MULTI),cond=cd,
                              otm=min(f(r["otm_at_trade"],-99) or -99,f(r2["otm_at_trade"],-99) or -99),
                              more_upper = (n2>n1)))
print("  RATIO CALL SPREADS: %d pairs over %d cases" % (len(found),len({(x['sym'],x['anch']) for x in found})))
print()
print("  by ratio:            %s" % dict(Counter(int(x["ratio"]) for x in found)))
print("  exchange-flagged:    %d of %d (%.0f%%)" % (sum(1 for x in found if x["flag"]),len(found),
      100*sum(1 for x in found if x['flag'])/len(found) if found else 0))
print("  MORE on the UPPER strike (the financing direction): %d of %d (%.0f%%)"
      % (sum(1 for x in found if x["more_upper"]),len(found),
         100*sum(1 for x in found if x['more_upper'])/len(found) if found else 0))
print("  condition codes:     %s" % dict(Counter("+".join(sorted(x["cond"])) or "blank" for x in found).most_common(6)))
print()
big=[x for x in found if min(x["n1"],x["n2"])>=10 and x["otm"]>=0 and x["flag"]]
print("  THE SIZEABLE OTM ONES (>=10 lots on the small leg, exchange-flagged): %d" % len(big))
if big:
    print("  %-6s %-11s %-8s %7s %-14s %12s %6s %6s %-6s" % (
      "sym","anchor","band","gap","strikes","lots","ratio","OTM%","cond"))
    for x in sorted(big,key=lambda y:-min(y["n1"],y["n2"]))[:14]:
        k=(x["sym"],x["anch"])
        print("  %-6s %-11s %-8s %7s %-14s %12s %5.0f:1 %6.1f %-6s" % (
          x["sym"],x["anch"],C[k]["segment"],C[k]["gap"],
          "%s/%s"%(x["lo"]["strike"].rstrip("0").rstrip("."),x["hi"]["strike"].rstrip("0").rstrip(".")),
          "%.0f/%.0f"%(x["n1"],x["n2"]),x["ratio"],x["otm"],
          ",".join(sorted(x["cond"]))))
    cs={(x["sym"],x["anch"]) for x in big}
    u=sum(1 for k in cs if C[k]["segment"] in ("UP10","UP_SOME"))
    base=sum(1 for r in C.values() if r["segment"] in ("UP10","UP_SOME"))/len(C)
    print()
    print("  %d cases, %d UP>=+3%% (%.0f%%) against a %.0f%% base" % (len(cs),u,100*u/len(cs),100*base))
