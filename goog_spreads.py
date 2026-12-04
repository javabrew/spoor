"""SPREADS - the blind spot. Two prints, one at the ask, one at the bid, same
minute, same expiry, matched size. Net imbalance ~ zero, so every aggregate
measure run so far is blind to them.

The user: "Someone may also sell a CALL spread, or buy a put SPREAD."

Which is what a sophisticated buyer would actually use: cheaper than outrights,
defined risk, and far less conspicuous. The footprint is specific:

    same minute + same expiry + same wing
    one strike ASK-dominant (the long leg), another BID-dominant (the short leg)
    volumes matched within tolerance

Direction follows from the geometry:
    puts,  higher strike BOUGHT + lower SOLD  -> long put spread      BEARISH
    calls, lower strike SOLD + higher BOUGHT  -> short call spread    BEARISH
    puts,  higher SOLD + lower BOUGHT         -> short put spread     bullish
    calls, lower BOUGHT + higher SOLD         -> long call spread     bullish

Payoff computed on the gap: GOOG 322.35 -> 282.17.

Usage:  python3.12 study/spoor/goog_spreads.py [min_vol] [tol]
"""
import csv, pathlib, sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(__file__).parent
MINV = float(sys.argv[1]) if len(sys.argv) > 1 else 50
TOL = float(sys.argv[2]) if len(sys.argv) > 2 else 0.40
SPOT_POST = 282.17
ET = timezone(timedelta(hours=-4))

rows = list(csv.DictReader(open(H / "goog_1m.csv")))
bars = defaultdict(list)       # (minute, expiry, side) -> [(k, vol, imb, px)]
for r in rows:
    if r["side"] not in ("P", "C"):
        continue
    try:
        d = date.fromisoformat(r["date"])
        ts = datetime.fromisoformat(r["ts"]).astimezone(ET)
        k = float(r["strike"]); v = float(r["volume"] or 0)
        bv = float(r["bid_volume"] or 0); av = float(r["ask_volume"] or 0)
        c = float(r["close"] or 0)
    except (TypeError, ValueError):
        continue
    if v < MINV or c <= 0 or d >= date(2026, 10, 29):
        continue
    tot = av + bv
    if tot <= 0:
        continue
    bars[(ts, r["expiry"], r["side"])].append((k, v, (av - bv) / tot, c))

found = []
for (ts, exp, side), legs in bars.items():
    if len(legs) < 2:
        continue
    bought = [x for x in legs if x[2] > 0.50]
    sold = [x for x in legs if x[2] < -0.50]
    for kb, vb, ib, pb in bought:
        for ksd, vs, isd, ps in sold:
            if kb == ksd:
                continue
            lo, hi = min(vb, vs), max(vb, vs)
            if lo / hi < 1 - TOL:
                continue
            if side == "P":
                bear = kb > ksd                 # long the higher put
                width = abs(kb - ksd)
                net = pb - ps
                pay = (max(0, kb - SPOT_POST) - max(0, ksd - SPOT_POST)) if bear \
                      else (max(0, ksd - SPOT_POST) - max(0, kb - SPOT_POST))
            else:
                bear = kb > ksd                 # long the higher call = short the spread
                width = abs(kb - ksd)
                net = pb - ps
                pay = (max(0, SPOT_POST - kb) - max(0, SPOT_POST - ksd)) if bear \
                      else (max(0, SPOT_POST - ksd) - max(0, SPOT_POST - kb))
            found.append(dict(ts=ts, exp=exp, side=side, kb=kb, ks=ksd,
                              vb=vb, vs=vs, net=net, width=width, bear=bear,
                              pay=pay, size=min(vb, vs)))

print(f"  GOOG: matched OPPOSITE-SIDE prints in the same minute and expiry")
print(f"  min volume per leg {MINV:.0f}, size match within {TOL:.0%}, pre-gap only\n")
print(f"  {len(found)} candidate spread prints")
bear = [x for x in found if x["bear"]]
bull = [x for x in found if not x["bear"]]
print(f"    BEARISH geometry (long put spread / short call spread): {len(bear)}")
print(f"    bullish geometry:                                       {len(bull)}")

for lbl, sel in (("BEARISH", bear), ("bullish", bull)):
    if not sel:
        continue
    sel.sort(key=lambda x: -x["size"])
    print(f"\n  {lbl} - largest 14 by matched size")
    print(f"    {'time (ET)':<16}{'sd':<3}{'expiry':<8}{'long':>7}{'short':>7}"
          f"{'vol L':>7}{'vol S':>7}{'net paid':>10}{'width':>7}"
          f"{'payoff':>8}{'x':>7}")
    print("    " + "-" * 88)
    for x in sel[:14]:
        mult = (x["pay"] / x["net"]) if x["net"] > 0 else 0
        print(f"    {x['ts'].strftime('%m-%d %H:%M'):<16}{x['side']:<3}{x['exp']:<8}"
              f"{x['kb']:>7.1f}{x['ks']:>7.1f}{x['vb']:>7,.0f}{x['vs']:>7,.0f}"
              f"{x['net']:>+10.2f}{x['width']:>7.1f}{x['pay']:>+8.2f}{mult:>7.1f}")
    tot = sum(x["size"] for x in sel)
    print(f"    total matched size {tot:,.0f} contracts")
