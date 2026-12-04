"""Read the FFIV pre-gap tape. Classify every print against the ACTUAL quote,
not the mid: AT ASK / AT BID / INSIDE / OUTSIDE the NBBO.

"Bought or written" is not observable. Which side of the quote the print
landed on is. OUTSIDE is kept separate because a print away from the quote is
what a crossed block or a complex-order leg looks like.
"""
import csv, sys
from collections import defaultdict

F = sys.argv[1] if len(sys.argv) > 1 else "tape_FFIV.csv"
EPS = 0.005

def side_of_quote(px, bid, ask):
    if bid == "" or ask == "" or ask <= bid: return "noquote"
    px, bid, ask = float(px), float(bid), float(ask)
    if px > ask + EPS or px < bid - EPS: return "OUTSIDE"
    if px >= ask - EPS: return "ASK"
    if px <= bid + EPS: return "BID"
    return "INSIDE"

rows = []
for r in csv.DictReader(open(F)):
    r["q"] = side_of_quote(r["price"], r["bid"], r["ask"])
    r["size"] = float(r["size"]); r["prem"] = float(r["prem"])
    r["strike"] = float(r["strike"])
    r["spot"] = float(r["spot"]) if r["spot"] else 0.0
    r["otm"] = (100 * (1 - r["strike"] / r["spot"])) if r["spot"] else 0.0
    rows.append(r)

print("  %s: %d option prints, %d sessions\n" % (F, len(rows), len({r['date'] for r in rows})))

print("  WHERE PRINTS LAND, by side of the chain")
print("  %-6s%9s%11s%11s%11s%11s%11s" % ("", "prints", "AT ASK", "AT BID", "INSIDE", "OUTSIDE", "no quote"))
for sd in ("C", "P"):
    s = [r for r in rows if r["side"] == sd]
    if not s: continue
    n = len(s)
    print("  %-6s%9d" % ({"C": "calls", "P": "puts"}[sd], n) + "".join(
        "%10.1f%%" % (100 * sum(1 for r in s if r["q"] == q) / n)
        for q in ("ASK", "BID", "INSIDE", "OUTSIDE", "noquote")))

print("\n  SAME, WEIGHTED BY PREMIUM (where the money went)")
print("  %-6s%13s%11s%11s%11s%11s%11s" % ("", "premium$", "AT ASK", "AT BID", "INSIDE", "OUTSIDE", "no quote"))
for sd in ("C", "P"):
    s = [r for r in rows if r["side"] == sd]
    if not s: continue
    t = sum(r["prem"] for r in s) or 1
    print("  %-6s%13s" % ({"C": "calls", "P": "puts"}[sd], format(int(t), ",")) + "".join(
        "%10.1f%%" % (100 * sum(r["prem"] for r in s if r["q"] == q) / t)
        for q in ("ASK", "BID", "INSIDE", "OUTSIDE", "noquote")))

print("\n  THE BIG PRINTS: every trade of 25 lots or more, in time order")
print("  %-10s%-9s%-10s%8s%6s%7s%8s%8s%8s%9s%11s%-7s" % (
    "date", "time", "expiry", "strike", "side", "%OTM", "price", "bid", "ask", "size", "premium$", "where"))
big = sorted([r for r in rows if r["size"] >= 25], key=lambda r: (r["date"], r["ts"]))
for r in big:
    print("  %-10s%-9s%-10s%8.0f%6s%7.1f%8.2f%8s%8s%9.0f%11s%-7s" % (
        r["date"], r["ts"][11:19], r["expiry"], r["strike"], r["side"], r["otm"],
        float(r["price"]), r["bid"] or "-", r["ask"] or "-", r["size"],
        format(int(r["prem"]), ","), r["q"]))
print("  %d prints of 25+ lots out of %d (%.1f%%), %s of $%s premium (%.1f%%)" % (
    len(big), len(rows), 100 * len(big) / max(len(rows), 1),
    format(int(sum(r["prem"] for r in big)), ","),
    format(int(sum(r["prem"] for r in rows)), ","),
    100 * sum(r["prem"] for r in big) / max(sum(r["prem"] for r in rows), 1)))

print("\n  BY SESSION: put premium, call premium, and the put ask-minus-bid share")
print("  %-10s%12s%12s%14s%14s%9s" % ("date", "put prem$", "call prem$", "put ASK-BID", "call ASK-BID", "spot"))
for d in sorted({r["date"] for r in rows}):
    s = [r for r in rows if r["date"] == d]
    out = "  %-10s" % d
    for sd in ("P", "C"):
        out += "%12s" % format(int(sum(r["prem"] for r in s if r["side"] == sd)), ",")
    for sd in ("P", "C"):
        w = [r for r in s if r["side"] == sd and r["q"] in ("ASK", "BID")]
        tp = sum(r["prem"] for r in w) or 1
        a = sum(r["prem"] for r in w if r["q"] == "ASK")
        b = sum(r["prem"] for r in w if r["q"] == "BID")
        out += "%13.0f%%" % (100 * (a - b) / tp)
    sp = [r["spot"] for r in s if r["spot"]]
    out += "%9.1f" % (sum(sp) / len(sp) if sp else 0)
    print(out)
