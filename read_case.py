"""Read ONE case from ticks_set.csv at ORDER level. No coarse pass, no
aggregates: reconstruct orders, rank within the case, read the top ones.

ORDER   = all prints sharing (date, timestamp, expiry, strike, side)
SWEEP   = one order whose prints hit >=3 venues at that instant
PACKAGE = >=2 orders at the SAME instant with sizes matched within 10%
BLOCK   = 1 print, 1 venue
"""
import csv, statistics as st, sys
from collections import defaultdict

SYM = sys.argv[1]
TOP = int(sys.argv[2]) if len(sys.argv) > 2 else 16
rows = [r for r in csv.DictReader(open("ticks_blind.csv")) if r["sym"] == SYM]
if not rows: print("no rows for", SYM); sys.exit()
for r in rows:
    r["size"] = float(r["size"]); r["prem"] = float(r["prem"]); r["price"] = float(r["price"])
    r["strike"] = float(r["strike"])
    r["S"] = float(r["spot_at_trade"]) if r["spot_at_trade"] else 0.0
    r["otm"] = float(r["otm_at_trade"]) if r["otm_at_trade"] else 0.0

O = defaultdict(list)
for r in rows: O[(r["date"], r["ts"], r["expiry"], r["strike"], r["side"])].append(r)
orders = []
for k, g in O.items():
    sz = sum(x["size"] for x in g)
    orders.append(dict(date=k[0], ts=k[1], expiry=k[2], strike=k[3], side=k[4], size=sz,
        prints=len(g), venues=len({x["exch"] for x in g}), prem=sum(x["prem"] for x in g),
        px=sum(x["price"]*x["size"] for x in g)/sz, S=g[0]["S"], otm=g[0]["otm"],
        conds="".join(sorted({x["cond"] for x in g if x["cond"]}))))
byts = defaultdict(list)
for o in orders: byts[(o["date"], o["ts"])].append(o)
# PAIRWISE package detection. Requiring every order in the instant to match
# meant one unrelated small order broke detection of a genuine spread - the
# 748x748 HAS put spread was mislabelled a block by exactly that bug.
pk = {}
for k, g in byts.items():
    if len(g) < 2: continue
    for i in range(len(g)):
        for j in range(i+1, len(g)):
            a, b = g[i], g[j]
            if (a["expiry"], a["strike"], a["side"]) == (b["expiry"], b["strike"], b["side"]):
                continue
            if min(a["size"], b["size"])/max(a["size"], b["size"]) >= 0.9:
                pk[id(a)] = pk[id(b)] = 2

sizes = sorted(o["size"] for o in orders)
med = st.median(sizes)
days = sorted({o["date"] for o in orders})
print("  CASE %s   %d prints -> %d ORDERS over %d sessions   $%s premium" % (
      SYM, len(rows), len(orders), len(days), format(int(sum(o['prem'] for o in orders)), ",")))
print("  order size: median %.0f  p75 %.0f  p90 %.0f  p99 %.0f  max %.0f" % (
      med, sizes[int(.75*len(sizes))], sizes[int(.90*len(sizes))],
      sizes[int(.99*len(sizes))], sizes[-1]))
print("  sweeps (3+ venues): %d    package legs: %d    blocks (1 print 1 venue): %d" % (
      sum(1 for o in orders if o["venues"] >= 3), len(pk),
      sum(1 for o in orders if o["prints"] == 1 and o["venues"] == 1)))
print()
print("  TOP %d ORDERS BY SIZE, within this case. xmed = multiple of this case's median." % TOP)
print("  span = sessions before the anchor. spot is AT THAT INSTANT.")
print("  %-9s%-9s%-9s%7s%4s%7s%7s%6s%7s%7s%8s%9s%6s%6s" % (
      "date","time","expiry","strike","sd","otm%","size","xmed","prints","venues","spot","prem$k","cond","type"))
for o in sorted(sorted(orders, key=lambda o: -o["size"])[:TOP], key=lambda o: (o["date"], o["ts"])):
    typ = "pkg" if id(o) in pk else ("sweep" if o["venues"] >= 3 else
          ("BLOCK" if o["prints"] == 1 and o["venues"] == 1 else ""))
    print("  %-9s%-9s%-9s%7.0f%4s%7.1f%7.0f%6.0f%7d%7d%8.2f%9.0f%6s%6s" % (
        o["date"], o["ts"][11:19], o["expiry"], o["strike"], o["side"], o["otm"],
        o["size"], o["size"]/med, o["prints"], o["venues"], o["S"], o["prem"]/1000,
        o["conds"] or "-", typ))
print()
print("  PER SESSION: orders, premium by wing, and the largest order each side")
print("  %-10s%8s%11s%11s%22s%22s" % ("date","orders","put $k","call $k","largest PUT","largest CALL"))
for d in days:
    g = [o for o in orders if o["date"] == d]
    def b(sd):
        c = [o for o in g if o["side"] == sd]
        if not c: return "-"
        x = max(c, key=lambda o: o["size"])
        return "%.0f lots K%.0f %+.1f%%" % (x["size"], x["strike"], x["otm"])
    print("  %-10s%8d%11.0f%11.0f%22s%22s" % (d, len(g),
          sum(o["prem"] for o in g if o["side"]=="P")/1000,
          sum(o["prem"] for o in g if o["side"]=="C")/1000, b("P"), b("C")))
