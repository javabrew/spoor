"""ONE CLEAN SET. Classified by BAND only.

Clean = the data is complete enough to measure:
  tape not TRUNCATED and not NO_TICKS
  >= 4 pre-anchor sessions of option tape
  gap computed from the daily close series, one session
  the anchor session priceable
Draws (PLAY80, TEST156, ...) are provenance and appear nowhere in this listing.
"""
import csv
from collections import defaultdict
R=list(csv.DictReader(open("playground_cases.csv")))
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
clean=[r for r in R
       if "TRUNCATED" not in r["soft_flags"] and "NO_TICKS" not in r["soft_flags"]
       and int(r["sessions"])>=4 and f(r["gap"]) is not None
       and f(r["priceable_share"],0)>=0.5]
drop=[r for r in R if r not in clean]
print("CLEAN SET: %d cases  (dropped %d of %d)" % (len(clean),len(drop),len(R)))
why=defaultdict(int)
for r in drop:
    if int(r["sessions"])<4: why["under 4 pre-anchor sessions"]+=1
    elif f(r["gap"]) is None: why["no gap in the close series"]+=1
    elif f(r["priceable_share"],0)<0.5: why["under half the orders priceable"]+=1
    else: why["tape truncated / no ticks"]+=1
for k,v in sorted(why.items(),key=lambda x:-x[1]): print("    %-34s %d" % (k,v))
print()
B=defaultdict(list)
for r in clean: B[r["segment"]].append(r)
print("BY BAND")
for k in ("UP10","UP_SOME","FLAT","DN_SOME","DOWN10"):
    print("  %-8s %3d" % (k,len(B[k])))
print()
w=csv.DictWriter(open("MIXED_tick_pre4_allbands.csv","w",newline=""),fieldnames=list(R[0].keys()))
w.writeheader(); [w.writerow(r) for r in sorted(clean,key=lambda x:-f(x["gap"]))]
for k in ("UP10","UP_SOME","FLAT","DN_SOME","DOWN10"):
    if not B[k]: continue
    print("%s  (%d)" % (k,len(B[k])))
    print("  %-6s %-11s %7s %5s %6s %7s %9s %-11s" % ("sym","anchor","gap","sess","ords","prints","opt $prem","quotes"))
    for r in sorted(B[k],key=lambda x:-f(x["gap"])):
        print("  %-6s %-11s %7.1f %5s %6s %7s %9s %-11s"
          % (r["sym"],r["anchor"],f(r["gap"]),r["sessions"],r["orders_pre"],r["prints"],
             "%.1fM"%(f(r["premium_pre"],0)/1e6),r["quote_status"]))
    print()
print("written: MIXED_tick_pre4_allbands.csv")
