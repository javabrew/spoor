"""SAME TIMESTAMP + SAME SIZE = A SPREAD. Then test who could have sold it.

The user, 2026-11-10: "If when is the same its a spread we analyze".

So no condition-code filter - the timestamp and the matched size define it.
(89% carry the exchange's complex flag anyway, which is the validation.)

Two volume-free per-trade tests, from the leg prices alone:

    SELL-SIDE REWARD:RISK   (width - debit) / debit. Above ~5:1 against, no
                            speculator takes the sell side for that credit.
    CAP COST SHARE          upper price / lower price. Above ~25%, the covered-
                            overwrite story fails: an income writer does not
                            spend that share of the credit insuring a move
                            that far out of the money.

Both must hold for the buyer to be the customer by necessity.
"""
import csv
from collections import defaultdict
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
pairs=[]
for (sym,anch,ts,exp),v in I.items():
    if len(v)<2: continue
    g=G[(sym,exp)]; idx={s:i for i,s in enumerate(g)}
    bys={f(r["strike"]):r for r in v}
    for s,r in bys.items():
        i=idx.get(s)
        if i is None: continue
        for step in (1,2):
            if i+step>=len(g): break
            r2=bys.get(g[i+step])
            if r2 is None or f(r["lots"],0)!=f(r2["lots"],0): continue
            lo,hi=(r,r2)
            p1,p2=f(lo["price"],0),f(hi["price"],0)
            if p1<=0 or p2<=0 or p1<=p2: continue       # need a real debit
            width=f(hi["strike"],0)-f(lo["strike"],0)
            deb=p1-p2
            if deb<=0 or width<=deb: continue
            pairs.append(dict(sym=sym,anch=anch,lo=lo,hi=hi,
                              rr=(width-deb)/deb, cap=p2/p1, deb=deb, width=width,
                              lots=f(lo["lots"],0), otm=f(lo["otm_at_trade"],0),
                              outlay=deb*100*f(lo["lots"],0)))
print("  %d spreads with a computable debit, over %d cases" % (len(pairs),len({(p['sym'],p['anch']) for p in pairs})))
print()
import statistics as st
print("  %-34s %7s %7s %10s" % ("filter","spreads","cases","UP>=+3%"))
print("  "+"-"*62)
base=sum(1 for r in C.values() if r["segment"] in ("UP10","UP_SOME"))/len(C)
def rep(sel,lab):
    cs={(p["sym"],p["anch"]) for p in sel}
    if not cs: print("  %-34s %7d %7d %10s"%(lab,len(sel),0,"-")); return
    u=sum(1 for k in cs if C[k]["segment"] in ("UP10","UP_SOME"))
    print("  %-34s %7d %7d %9.0f%%" % (lab,len(sel),len(cs),100*u/len(cs)))
rep(pairs,"all spreads (same ts, same size)")
rep([p for p in pairs if p["rr"]>=5],"sell side >=5:1 against")
rep([p for p in pairs if p["cap"]>=0.25],"cap costs >=25% of the credit")
surv=[p for p in pairs if p["rr"]>=5 and p["cap"]>=0.25]
rep(surv,"BOTH -> buyer must be the customer")
rep([p for p in surv if p["lots"]>=20],"...and >=20 lots")
print("  (base rate across the 128 cases: %.0f%%)" % (100*base))
print()
print("  THE SURVIVORS, largest outlay first")
print("  %-6s %-11s %-8s %7s %-12s %6s %7s %9s %6s %6s %7s" % (
  "sym","anchor","band","gap","strikes","lots","debit","outlay","r:r","cap","payoff"))
seen=0
for p in sorted(surv,key=lambda x:-x["outlay"]):
    if seen>=14: break
    k=(p["sym"],p["anch"]); seg=C[k]["segment"]
    mu_l=f(p["lo"]["multiple"]); mu_h=f(p["hi"]["multiple"])
    val=None
    if mu_l is not None and mu_h is not None:
        exit_=f(p["lo"]["anchor_close"],0)-f(p["hi"]["anchor_close"],0)
        val=exit_/p["deb"] if p["deb"]>0 else None
    print("  %-6s %-11s %-8s %7s %-12s %6.0f %7.2f %9.0f %6.1f %6.0f%% %7s" % (
      p["sym"],p["anch"],seg,C[k]["gap"],
      "%s/%s"%(p["lo"]["strike"].rstrip("0").rstrip("."),p["hi"]["strike"].rstrip("0").rstrip(".")),
      p["lots"],p["deb"],p["outlay"],p["rr"],100*p["cap"],
      ("%.1fx"%val) if val is not None else "-"))
    seen+=1
