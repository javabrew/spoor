"""INDIVIDUAL TRACES, not averages. Volume that became OI and STAYED.

The user: "You are looking at volume again. We don't need only averages. We
need a trace, or a spoor!"

Right. An imbalance is a statistic; a spoor is a footprint you can name. The
discriminator I had not used is HOLDING. Market makers flatten by the close.
Day traders flatten. Someone who knows the outcome holds the position into the
event. So the trace is:

    a strike that was DORMANT (little or no open interest)
    -> a day of BUYER-INITIATED volume (lifted at the ask)
    -> open interest APPEARS in that amount
    -> and it is STILL THERE at the event

OI is published after settlement, so a volume spike on day D shows up as OI on
day D+1. Aligned accordingly below.

Each row is one footprint: when, which strike, how much, at what price, how
much of it stuck, and what it was worth after the gap (GOOG 322.35 -> 282.17).

Usage:  python3.12 study/spoor/goog_trace.py [min_new_oi]
"""
import csv, pathlib, sys
from collections import defaultdict
from datetime import date

H = pathlib.Path(__file__).parent
MIN_NEW = float(sys.argv[1]) if len(sys.argv) > 1 else 200
SPOT_PRE, SPOT_POST = 322.35, 282.17
EVENT = date(2026, 10, 29)

rows = list(csv.DictReader(open(H / "goog_1m.csv")))
oi = defaultdict(dict)
day = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0.0])  # vol,bid,ask,notional,last
for r in rows:
    if r["side"] not in ("P", "C"):
        continue
    try:
        d = date.fromisoformat(r["date"]); k = float(r["strike"])
        v = float(r["volume"] or 0); bv = float(r["bid_volume"] or 0)
        av = float(r["ask_volume"] or 0); o = float(r["open_interest"] or 0)
        c = float(r["close"] or 0)
    except (TypeError, ValueError):
        continue
    key = (r["side"], r["expiry"], k)
    if o > 0:
        oi[key][d] = o
    if v > 0 and c > 0:
        g = day[(key, d)]
        g[0] += v; g[1] += bv; g[2] += av; g[3] += v * c; g[4] = c

traces = []
for key, series in oi.items():
    side, exp, k = key
    ds = sorted(series)
    for i in range(len(ds) - 1):
        d0, d1 = ds[i], ds[i + 1]
        if d1 > EVENT:
            continue
        new = series[d1] - series[d0]            # OI created by d0's trading
        if new < MIN_NEW:
            continue
        g = day.get((key, d0))
        if not g or g[0] <= 0:
            continue
        imb = (g[2] - g[1]) / (g[2] + g[1]) if g[2] + g[1] else 0.0
        stick = new / g[0]                        # share of volume that STUCK
        px = g[3] / g[0]                          # volume-weighted price paid
        # held to the event?
        at_event = series.get(EVENT, series[ds[-1]])
        held = at_event / series[d1] if series[d1] else 0
        if side == "P":
            worth = max(0.0, k - SPOT_POST)
        else:
            worth = max(0.0, SPOT_POST - k)
        traces.append(dict(d=d0, side=side, exp=exp, k=k, oi0=series[d0],
                           oi1=series[d1], new=new, vol=g[0], imb=imb,
                           stick=stick, px=px, held=held, worth=worth,
                           mult=(worth / px if px > 0 else 0)))

traces.sort(key=lambda x: -x["new"])
print(f"  GOOG TRACES: dormant strike -> volume -> OI appears -> held to the gap")
print(f"  OI created >= {MIN_NEW:.0f}.  gap: 322.35 -> 282.17 on 2026-10-29\n")
print(f"    {'traded':<12}{'sd':<3}{'expiry':<8}{'strike':>7}{'OI before':>10}"
      f"{'OI after':>9}{'new OI':>8}{'volume':>8}{'imb':>6}{'stuck':>7}"
      f"{'paid':>7}{'worth':>7}{'x':>7}")
print("    " + "-" * 98)
for t in traces[:30]:
    print(f"    {str(t['d']):<12}{t['side']:<3}{t['exp']:<8}{t['k']:>7.1f}"
          f"{t['oi0']:>10,.0f}{t['oi1']:>9,.0f}{t['new']:>+8,.0f}{t['vol']:>8,.0f}"
          f"{t['imb']:>+6.0%}{t['stick']:>7.0%}{t['px']:>7.2f}{t['worth']:>7.2f}"
          f"{t['mult']:>7.1f}")

print(f"\n  THE ONES THAT LOOK LIKE A BEARISH BET")
print(f"  (OTM puts BOUGHT at the ask, or OTM calls SOLD at the bid, OI stuck)")
print(f"    {'traded':<12}{'sd':<3}{'expiry':<8}{'strike':>7}{'new OI':>8}"
      f"{'imb':>7}{'stuck':>7}{'paid':>7}{'worth':>7}{'x':>7}{'reading':>14}")
print("    " + "-" * 92)
hits = []
for t in traces:
    if t["side"] == "P" and t["k"] < SPOT_PRE and t["imb"] > 0.20:
        hits.append((t, "put BOUGHT"))
    elif t["side"] == "C" and t["k"] > SPOT_PRE and t["imb"] < -0.20:
        hits.append((t, "call SOLD"))
for t, lbl in sorted(hits, key=lambda z: -z[0]["new"])[:20]:
    print(f"    {str(t['d']):<12}{t['side']:<3}{t['exp']:<8}{t['k']:>7.1f}"
          f"{t['new']:>+8,.0f}{t['imb']:>+7.0%}{t['stick']:>7.0%}{t['px']:>7.2f}"
          f"{t['worth']:>7.2f}{t['mult']:>7.1f}{lbl:>14}")
print(f"\n    {len(hits)} bearish-looking traces out of {len(traces)} total OI builds")
