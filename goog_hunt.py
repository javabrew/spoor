"""Hunt the spoor in GOOG's 1-minute tape.

The aggregate was net put SELLING. So any informed buyer is inside the other
side of those prints. At 1m a single aggressive lift is one bar; the question
is whether such bars exist, cluster, and sit against the prevailing flow.

Shows, for OTM puts before the 2026-10-29 gap:
  the daily net (the crowd), then the largest BUYER-INITIATED minutes
  (ask_volume - bid_volume), with the stock's price at that minute.

Usage:  python3.12 study/spoor/goog_hunt.py [top_n]
"""
import csv, pathlib, statistics as st, sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

H = pathlib.Path(__file__).parent
TOP = int(sys.argv[1]) if len(sys.argv) > 1 else 25
ANCHOR = "2026-10-29"
ET = timezone(timedelta(hours=-4))

rows = list(csv.DictReader(open(H / "goog_1m.csv")))
eq, opt = {}, []
for r in rows:
    try:
        ts = datetime.fromisoformat(r["ts"]).astimezone(ET)
        v = float(r["volume"] or 0)
        bv = float(r["bid_volume"] or 0); av = float(r["ask_volume"] or 0)
        c = float(r["close"] or 0)
    except (TypeError, ValueError):
        continue
    if r["side"] == "EQ":
        eq[ts] = c
        continue
    if v <= 0:
        continue
    opt.append(dict(ts=ts, side=r["side"], exp=r["expiry"],
                    k=float(r["strike"]), v=v, bv=bv, av=av, px=c,
                    iv=float(r["iv"] or 0), d=r["date"]))

print(f"  GOOG 1m tape: {len(opt):,} option bars with volume, "
      f"{len(eq):,} equity bars")
pre = [x for x in opt if x["d"] < ANCHOR]
print(f"  pre-gap (before {ANCHOR}): {len(pre):,} bars\n")

# the crowd: daily net on OTM puts
print("  OTM PUT FLOW BY SESSION (the crowd)")
print(f"    {'date':<12}{'bars':>7}{'volume':>10}{'at bid':>9}{'at ask':>9}"
      f"{'net':>9}{'imbalance':>11}")
print("    " + "-" * 68)
byd = defaultdict(lambda: [0, 0.0, 0.0, 0.0])
for x in pre:
    if x["side"] != "P" or x["k"] >= 322.35:
        continue
    r = byd[x["d"]]
    r[0] += 1; r[1] += x["v"]; r[2] += x["bv"]; r[3] += x["av"]
for d in sorted(byd):
    n, v, bv, av = byd[d]
    net = av - bv
    tot = av + bv
    print(f"    {d:<12}{n:>7}{v:>10,.0f}{bv:>9,.0f}{av:>9,.0f}{net:>+9,.0f}"
          f"{(net/tot if tot else 0):>+10.0%}")
V = sum(r[1] for r in byd.values()); B = sum(r[2] for r in byd.values())
A = sum(r[3] for r in byd.values())
print(f"    {'TOTAL':<12}{'':>7}{V:>10,.0f}{B:>9,.0f}{A:>9,.0f}{A-B:>+9,.0f}"
      f"{((A-B)/(A+B) if A+B else 0):>+10.0%}")

# the extremes: biggest buyer-initiated minutes in OTM puts
print(f"\n  LARGEST BUYER-INITIATED MINUTES, OTM puts (ask - bid)")
print(f"    {'time (ET)':<18}{'exp':<8}{'strike':>7}{'vol':>7}{'bid':>7}"
       f"{'ask':>7}{'net':>8}{'px':>7}{'IV':>6}{'GOOG':>8}")
print("    " + "-" * 80)
cand = [x for x in pre if x["side"] == "P" and x["k"] < 322.35]
cand.sort(key=lambda x: -(x["av"] - x["bv"]))
for x in cand[:TOP]:
    sp = eq.get(x["ts"])
    if sp is None:
        near = [t for t in eq if abs((t - x["ts"]).total_seconds()) <= 120]
        sp = eq[min(near, key=lambda t: abs((t - x["ts"]).total_seconds()))] if near else 0
    print(f"    {x['ts'].strftime('%m-%d %H:%M'):<18}{x['exp']:<8}{x['k']:>7.1f}"
          f"{x['v']:>7,.0f}{x['bv']:>7,.0f}{x['av']:>7,.0f}"
          f"{x['av']-x['bv']:>+8,.0f}{x['px']:>7.2f}{x['iv']:>6.2f}{sp:>8.2f}")

tb = sum(x["av"] - x["bv"] for x in cand[:TOP])
print(f"\n    those {TOP} minutes: net +{tb:,.0f} contracts bought")
print(f"    the whole pre-gap span: net {A-B:+,.0f}")
print(f"    so the top {TOP} minutes are {tb/abs(A-B) if A-B else 0:.1f}x the"
      f" ENTIRE span's net, in the opposite direction")
