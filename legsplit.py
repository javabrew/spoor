"""SPLIT THE BLANK-CODE ORDERS into single-leg and multi-leg, by structure.

The user, 2026-11-10: "the 'blank codes' should be reassessed manually. We
should be able to split them single legged / multi-legged further."

51% of prints carry no condition code, so clause a - "outright, not a leg of a
package" - is unverified on half the tape. But the code is not the only
evidence. A spread leg prints AT THE SAME INSTANT as its partner, in a MATCHED
SIZE, usually on ONE venue (it comes off a complex-order book). An outright
sweep is the opposite: one contract, many venues.

THIS IS CALIBRATED, NOT ASSUMED. The codes give ground truth:
    MULTI  = f,g,i,j,o,h,p   definitely a leg
    SINGLE = a               documented single-leg auction
Measure each structural signature on those two labelled groups first. Whatever
separates them is then applied to the blanks, with its measured error rate
attached - not as a clean label.
"""
import csv
from collections import defaultdict
R=[r for r in csv.DictReader(open("playground_orders.csv")) if r["is_anchor"]=="0"]
def f(x,d=0.0):
    try: return float(x)
    except (TypeError,ValueError): return d
MULTI=set("fgijohp"); SINGLE=set("a")
def truth(r):
    cd={c for c in r["cond"].split(",") if c}
    if cd & MULTI: return "MULTI"
    if cd and cd <= SINGLE: return "SINGLE"
    if not cd: return "BLANK"
    return "OTHER"

# same-instant structure, per (case, ts)
inst=defaultdict(list)
for r in R: inst[(r["sym"],r["anchor"],r["ts"])].append(r)

def features(r):
    sibs=[x for x in inst[(r["sym"],r["anchor"],r["ts"])]
          if (x["expiry"],x["strike"],x["side"])!=(r["expiry"],r["strike"],r["side"])]
    sz=f(r["lots"])
    matched=[x for x in sibs if sz>0 and abs(f(x["lots"])-sz)/sz<=0.05]
    return {
      "n_contracts": int(r["n_contracts_at_instant"]),
      "has_sibling": len(sibs)>0,
      "size_matched_sibling": len(matched)>0,
      "n_venues": int(r["n_venues"]),
      "solo_multivenue": len(sibs)==0 and int(r["n_venues"])>=4,
    }
G=defaultdict(list)
for r in R: G[truth(r)].append(r)
print("  orders by condition-code ground truth:")
for k in ("MULTI","SINGLE","BLANK","OTHER"): print("    %-7s %7d" % (k,len(G[k])))
print()
print("  WHICH SIGNATURE SEPARATES THE LABELLED GROUPS?")
print("  %-24s %10s %10s %12s" % ("signature","MULTI","SINGLE(a)","separation"))
keys=["has_sibling","size_matched_sibling","solo_multivenue"]
for k in keys:
    a=sum(1 for r in G["MULTI"] if features(r)[k])/max(len(G["MULTI"]),1)
    b=sum(1 for r in G["SINGLE"] if features(r)[k])/max(len(G["SINGLE"]),1)
    print("  %-24s %9.1f%% %9.1f%% %11.1f pts" % (k,100*a,100*b,100*(a-b)))
print()
# the one that separates best, applied to blanks
print("  APPLIED TO THE 'BLANK' ORDERS")
best="size_matched_sibling"
tp=sum(1 for r in G["MULTI"] if features(r)[best])/max(len(G["MULTI"]),1)
fp=sum(1 for r in G["SINGLE"] if features(r)[best])/max(len(G["SINGLE"]),1)
bl=[features(r)[best] for r in G["BLANK"]]
print("    signature: %s" % best)
print("    on labelled MULTI it fires %.0f%% (sensitivity)" % (100*tp))
print("    on labelled SINGLE it fires %.0f%% (false-positive rate)" % (100*fp))
print("    blanks flagged MULTI-LIKE : %d of %d (%.0f%%)" % (sum(bl),len(bl),100*sum(bl)/len(bl)))
print()
print("  LARGE blanks only (>=20x case median, i.e. clause-b survivors)")
med=defaultdict(list)
for r in R: med[(r["sym"],r["anchor"])].append(f(r["lots"]))
import statistics as st
MED={k:st.median(v) for k,v in med.items()}
big=[r for r in G["BLANK"] if MED[(r["sym"],r["anchor"])]>0
     and f(r["lots"])>=20*MED[(r["sym"],r["anchor"])]]
bb=[features(r)[best] for r in big]
print("    %d large blank orders, %d flagged MULTI-LIKE (%.0f%%)"
      % (len(big),sum(bb),100*sum(bb)/len(bb) if bb else 0))
