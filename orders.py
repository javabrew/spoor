"""Reconstruct ORDERS from the FFIV tick tape. Tick-only quantities.

An ORDER  = every print of ONE contract at ONE instant (one order, fragmented
            across venues by the router).
A SWEEP   = an order whose prints hit several exchanges at once - the signature
            of a buyer taking liquidity everywhere rather than waiting.
A PACKAGE = two or more contracts at the SAME instant with matched sizes - a
            complex order (vertical, strangle, roll).

None of these three exist in a bar panel at any aggregation.
"""
import csv, statistics as st
from collections import defaultdict

rows = list(csv.DictReader(open("tape_FFIV.csv")))
for r in rows:
    r["size"] = float(r["size"]); r["prem"] = float(r["prem"])
    r["price"] = float(r["price"]); r["strike"] = float(r["strike"])
    r["spot"] = float(r["spot"]) if r["spot"] else 0.0

# ---- orders ---------------------------------------------------------------
O = defaultdict(list)
for r in rows:
    O[(r["date"], r["ts"], r["expiry"], r["strike"], r["side"])].append(r)
orders = []
for k, g in O.items():
    sz = sum(x["size"] for x in g)
    orders.append(dict(date=k[0], ts=k[1], expiry=k[2], strike=k[3], side=k[4],
        size=sz, prints=len(g), venues=len({x["exch"] for x in g}),
        prem=sum(x["prem"] for x in g),
        px=sum(x["price"]*x["size"] for x in g)/sz,
        plo=min(x["price"] for x in g), phi=max(x["price"] for x in g),
        spot=g[0]["spot"], conds="".join(sorted({x["cond"] for x in g if x["cond"]})),
        otm=(100*(1-k[3]/g[0]["spot"])*(1 if k[4]=="P" else -1)) if g[0]["spot"] else 0.0))

# ---- packages -------------------------------------------------------------
byts = defaultdict(list)
for o in orders: byts[(o["date"], o["ts"])].append(o)
pkg = {}
for k, g in byts.items():
    if len(g) < 2: continue
    sizes = [o["size"] for o in g]
    if min(sizes)/max(sizes) >= 0.9:
        for o in g: pkg[id(o)] = len(g)

print("  967 prints -> %d ORDERS   (%.1f prints per order)" % (
      len(orders), len(rows)/len(orders)))
sw = [o for o in orders if o["venues"] >= 3]
print("  orders hitting 3+ venues at once (SWEEPS): %d" % len(sw))
print("  orders inside a size-matched PACKAGE:      %d" % len(pkg))
print()
sizes = sorted(o["size"] for o in orders)
print("  ORDER size distribution: median %.0f  p75 %.0f  p90 %.0f  p99 %.0f  max %.0f" % (
      st.median(sizes), sizes[int(.75*len(sizes))], sizes[int(.90*len(sizes))],
      sizes[int(.99*len(sizes))], sizes[-1]))
print("  (print-level median was 1 contract - the order view is the real clip)")
print()
print("  THE 18 LARGEST ORDERS, in time order. spot = underlying at that instant.")
print("  %-9s%-9s%-9s%7s%4s%7s%7s%7s%7s%8s%9s%6s%5s" % (
      "date","time","expiry","strike","sd","otm%","size","prints","venues","px","prem$k","cond","pkg"))
for o in sorted(sorted(orders, key=lambda o: -o["size"])[:18], key=lambda o: (o["date"], o["ts"])):
    print("  %-9s%-9s%-9s%7.0f%4s%7.1f%7.0f%7d%7d%8.2f%9.0f%6s%5s" % (
        o["date"], o["ts"][11:19], o["expiry"], o["strike"], o["side"], o["otm"],
        o["size"], o["prints"], o["venues"], o["px"], o["prem"]/1000,
        o["conds"] or "-", ("x%d" % pkg[id(o)]) if id(o) in pkg else ""))
print()
print("  SWEEPS of 10+ contracts (multi-venue, same instant)")
print("  %-9s%-9s%-9s%7s%4s%7s%7s%7s%9s" % ("date","time","expiry","strike","sd","otm%","size","venues","prem$k"))
for o in sorted([x for x in sw if x["size"] >= 10], key=lambda o: (o["date"], o["ts"])):
    print("  %-9s%-9s%-9s%7.0f%4s%7.1f%7.0f%7d%9.0f" % (
        o["date"], o["ts"][11:19], o["expiry"], o["strike"], o["side"], o["otm"],
        o["size"], o["venues"], o["prem"]/1000))
print()
print("  ORDERS PER SESSION, and the largest put / largest call order each day")
print("  %-10s%8s%9s%26s%26s" % ("date","orders","sweeps","largest PUT order","largest CALL order"))
for d in sorted({o["date"] for o in orders}):
    g = [o for o in orders if o["date"] == d]
    def big(sd):
        c = [o for o in g if o["side"] == sd]
        if not c: return "-"
        b = max(c, key=lambda o: o["size"])
        return "%.0f lots K%.0f %+.1f%% $%.0fk" % (b["size"], b["strike"], b["otm"], b["prem"]/1000)
    print("  %-10s%8d%9d%26s%26s" % (d, len(g), sum(1 for o in g if o["venues"] >= 3),
          big("P"), big("C")))
