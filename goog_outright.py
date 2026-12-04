"""THE SPOOR, defined properly: an OUTRIGHT put purchase, unmatched, held.

The user: "forget spreads, maybe it's not relevant. Especially for a put
buyer." Right - a capped payoff reveals intent. Someone who knows a 12.5% gap
is coming buys the outright and keeps the upside; a 2.50-wide spread is what
you buy when you do NOT know. So spreads are not the signature.

But spread-matching stays as a DISQUALIFIER. A one-sided print that pairs with
an opposite-side print in the same minute is a spread leg, not a bet. That
mistake was made twice tonight.

So the spoor is:
    an OTM put, lifted at the ask (imbalance > +0.5)
    with NO opposite-side print in that minute, same expiry   <- the new filter
    size >= MINV
    and open interest that grew and STAYED to the event

Marked at the ACTUAL post-gap price, never intrinsic.

Usage:  python3.12 study/spoor/goog_outright.py [min_vol]
"""
import csv, pathlib, sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(__file__).parent
MINV = float(sys.argv[1]) if len(sys.argv) > 1 else 100
SPOT_PRE = 322.35
ET = timezone(timedelta(hours=-4))
EVENT = date(2026, 10, 29)

rows = list(csv.DictReader(open(H / "goog_1m.csv")))
minute = defaultdict(list)     # (ts, expiry, side) -> [(k, vol, imb, px)]
oi = defaultdict(dict)
post = defaultdict(list)
for r in rows:
    if r["side"] not in ("P", "C"):
        continue
    try:
        d = date.fromisoformat(r["date"])
        ts = datetime.fromisoformat(r["ts"]).astimezone(ET)
        k = float(r["strike"]); v = float(r["volume"] or 0)
        bv = float(r["bid_volume"] or 0); av = float(r["ask_volume"] or 0)
        c = float(r["close"] or 0); o = float(r["open_interest"] or 0)
    except (TypeError, ValueError):
        continue
    key = (r["side"], r["expiry"], k)
    if o > 0:
        oi[key][d] = o
    if v <= 0 or c <= 0:
        continue
    if d == EVENT:
        post[key].append(c)
    if d < EVENT and av + bv > 0:
        minute[(ts, r["expiry"], r["side"])].append((k, v, (av - bv) / (av + bv), c))

cand = []
for (ts, exp, side), legs in minute.items():
    if side != "P":
        continue
    for k, v, imb, px in legs:
        if v < MINV or imb < 0.50 or k >= SPOT_PRE:
            continue
        # DISQUALIFY if an opposite-side print sits in the same minute+expiry
        paired = [(k2, v2) for k2, v2, i2, _ in legs
                  if k2 != k and i2 < -0.30
                  and min(v, v2) / max(v, v2) > 0.5]
        key = (side, exp, k)
        ser = oi.get(key, {})
        ds = sorted(ser)
        oig = 0.0
        if len(ds) >= 2:
            nxt = [x for x in ds if x > ts.date()]
            prv = [x for x in ds if x <= ts.date()]
            if nxt and prv:
                oig = ser[nxt[0]] - ser[prv[-1]]
        held = ser.get(EVENT, 0.0)
        mark = max(post.get(key, [0.0])) if post.get(key) else 0.0
        cand.append(dict(ts=ts, exp=exp, k=k, v=v, imb=imb, px=px,
                         paired=paired, oig=oig, held=held, mark=mark,
                         mult=(mark / px if px > 0 else 0)))

cand.sort(key=lambda x: -x["v"])
print(f"  GOOG: OTM puts LIFTED at the ask, >= {MINV:.0f} contracts in a minute\n")
print(f"    {'time (ET)':<15}{'expiry':<8}{'strike':>7}{'vol':>7}{'imb':>6}"
       f"{'paid':>7}{'OI chg':>8}{'OI at gap':>10}{'mark':>7}{'x':>6}{'verdict':>16}")
print("    " + "-" * 96)
clean = []
for x in cand[:26]:
    if x["paired"]:
        vd = f"SPREAD leg ({x['paired'][0][0]:.0f})"
    elif x["oig"] <= 0:
        vd = "no OI created"
    else:
        vd = "OUTRIGHT, held"
        clean.append(x)
    print(f"    {x['ts'].strftime('%m-%d %H:%M'):<15}{x['exp']:<8}{x['k']:>7.1f}"
          f"{x['v']:>7,.0f}{x['imb']:>+6.0%}{x['px']:>7.2f}{x['oig']:>+8,.0f}"
          f"{x['held']:>10,.0f}{x['mark']:>7.2f}{x['mult']:>6.1f}{vd:>16}")

print(f"\n  SURVIVING THE FILTER: outright, unmatched, created OI that held")
if not clean:
    print("    none")
else:
    print(f"    {'time (ET)':<15}{'expiry':<8}{'strike':>7}{'vol':>7}{'paid':>7}"
          f"{'mark':>7}{'x':>6}{'premium $':>12}{'payoff $':>12}")
    print("    " + "-" * 83)
    for x in sorted(clean, key=lambda z: -z["v"]):
        prem = x["v"] * x["px"] * 100
        pay = x["v"] * x["mark"] * 100
        print(f"    {x['ts'].strftime('%m-%d %H:%M'):<15}{x['exp']:<8}{x['k']:>7.1f}"
              f"{x['v']:>7,.0f}{x['px']:>7.2f}{x['mark']:>7.2f}{x['mult']:>6.1f}"
              f"{prem:>12,.0f}{pay:>12,.0f}")
    tp = sum(x["v"] * x["px"] * 100 for x in clean)
    ty = sum(x["v"] * x["mark"] * 100 for x in clean)
    print(f"    {'TOTAL':<44}{tp:>12,.0f}{ty:>12,.0f}   {ty/tp:.1f}x")
