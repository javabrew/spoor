"""The two DOWN10 fires, trade by trade. ENPH 2026-10-28 and FFIV 2026-10-28.

Both fired on BOUGHT calls (clause i gate) and then the stock fell 16% and 21%.
Nothing is averaged. Every qualifying order is printed with the full record the
playground now carries, plus what the position was actually worth at the anchor.
"""
import csv
from collections import defaultdict
CASES={("ENPH","2026-10-28"),("FFIV","2026-10-28")}
R=[r for r in csv.DictReader(open("playground_orders.csv")) if (r["sym"],r["anchor"]) in CASES]
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
def g(r,k):
    v=r.get(k)
    return "" if v in (None,"","None") else v

# the orders the detector named
TARGET={("ENPH","2026-10-22","32.5","C"),
        ("FFIV","2026-10-23","450","C")}
for case in sorted(CASES):
    rows=[r for r in R if (r["sym"],r["anchor"])==case]
    pre=[r for r in rows if r["is_anchor"]=="0"]
    print("="*104)
    print("%s  anchor %s   gap %s%%   %d pre-anchor orders over %d sessions"
          % (case[0],case[1],rows[0]["gap"],len(pre),len({r["date"] for r in pre})))
    spot=[f(r["spot_at_trade"]) for r in pre if f(r["spot_at_trade"])]
    print("   spot first seen %.2f -> last pre-anchor %.2f" % (spot[0],spot[-1]))
    cp=sum(f(r["premium"],0) for r in pre if r["side"]=="C")
    pp=sum(f(r["premium"],0) for r in pre if r["side"]=="P")
    print("   pre-anchor premium  calls $%.2fM   puts $%.2fM   call share %.0f%%"
          % (cp/1e6,pp/1e6,100*cp/(cp+pp)))
    # the big orders, biggest first - the detector only names one
    big=sorted(pre,key=lambda r:-f(r["lots"],0))[:8]
    print()
    print("   LARGEST PRE-ANCHOR ORDERS (the detector names only the one that passes ALL clauses)")
    hdr=("date","expiry","K","sd","lots","$prem","px","bid","ask","lean","aggr","cond","leg","OTM%","dOI","cday","%day","mult")
    print("   "+"%-11s %-10s %7s %2s %6s %9s %7s %6s %6s %7s %-6s %-5s %-8s %6s %7s %6s %5s %6s" % hdr)
    for r in big:
        print("   "+"%-11s %-10s %7s %2s %6s %9s %7s %6s %6s %7s %-6s %-5s %-8s %6s %7s %6s %5s %6s" % (
            r["date"],r["expiry"],r["strike"],r["side"],
            "%.0f"%f(r["lots"],0),"%.0f"%f(r["premium"],0),g(r,"price"),
            g(r,"bid") or "-",g(r,"ask") or "-",g(r,"lean") or "-",g(r,"aggr") or "-",
            (g(r,"cond") or "blank"),r["leg_class"],
            ("%.1f"%f(r["otm_at_trade"]) if f(r["otm_at_trade"]) is not None else "-"),
            g(r,"doi") or "-",g(r,"contract_day_vol") or "-",
            ("%.0f%%"%(100*f(r["order_share_of_cday"])) if f(r["order_share_of_cday"]) is not None else "-"),
            ("%.2fx"%f(r["multiple"]) if f(r["multiple"]) is not None else "-")))
    # was there a bigger OPPOSING order at the same instant? (package the code
    # could not see, because a blank condition code means UNKNOWN leg type)
    print()
    print("   SAME-INSTANT COMPANIONS of the largest orders (a package clause a cannot see)")
    byts=defaultdict(list)
    for r in pre: byts[r["ts"]].append(r)
    shown=0
    for r in big[:4]:
        comp=[x for x in byts[r["ts"]] if x is not r]
        if not comp: continue
        shown+=1
        print("     %s  %s%s %s lots  <-- with:" % (r["date"],r["strike"],r["side"],"%.0f"%f(r["lots"],0)))
        for x in sorted(comp,key=lambda y:-f(y["lots"],0))[:4]:
            print("        %s%s %s lots  $%s  cond %s  %s" % (
                x["strike"],x["side"],"%.0f"%f(x["lots"],0),"%.0f"%f(x["premium"],0),
                g(x,"cond") or "blank",x["leg_class"]))
    if not shown: print("     none - every large order stood alone at its instant")
    print()
