"""Does EARNINGS PROXIMITY supply the ~7x narrowing the ladder needs?

The ladder fires in the 7-to-1 sessions before a crash, so the trade is: scan
on day d, buy puts, need a crash within the holding period. The question is
therefore conditional on the SCAN DAY, not on the crash day:

    EVENT      a gap <= GAP% lands in (d, d+HOLD]
    CONDITION  an 8-K item 2.02 lands in (d, d+AHEAD]
    lift       P(EVENT | CONDITION) / P(EVENT)

Earnings sit ~63 sessions apart, so a 10-day pre-earnings window covers about
16% of all sessions. If crashes concentrated entirely there the lift would cap
near 6x - the right order of magnitude for what the ladder needs, which is why
this is worth measuring rather than assuming.

COVERAGE matters as much as lift: a filter that triples the base rate but holds
a tenth of the crashes supplies few trades.

SPLIT GUARD reused - equity_daily.json carries raw split jumps for some names
(KLAC -89.4% from $2,410 is a 10:1), so gaps sitting on a standard ratio 1/n
are rejected and the scan is bounded at -60%.

CAVEAT: filings.json caps at ~1,000 filings per name, so for heavy filers some
2.02 dates are missing and those sessions are miscounted as "no earnings
coming" - which biases the lift DOWNWARD, making this a conservative estimate.

Usage:  python3.12 study/spoor/earn_proximity.py
"""
import json, pathlib, statistics as st
from collections import defaultdict
from datetime import date, timedelta

H = pathlib.Path(__file__).parent
D = H / "data"
SPLIT_N = (2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40)
GAP_FLOOR = -60.0
PX_MIN = 5.0
LR_LADDER = 3.40            # cumulative ladder, threshold 2
BREAKEVEN = 0.0423          # new-strikes-only, 5% execution cost


def is_split(ratio):
    return any(abs(ratio - 1.0 / n) <= 0.02 * (1.0 / n) for n in SPLIT_N)


eq = json.loads((D / "equity_daily.json").read_text())
fil = json.loads((D / "filings.json").read_text())
conv = json.loads((D / "strike_conv.json").read_text())


def has_grid(s):
    c = conv.get(s)
    if c is None:
        return False
    v = c.get("step") if isinstance(c, dict) else c
    try:
        return float(v) > 0
    except (TypeError, ValueError):
        return False


earn = defaultdict(set)
for s, rr in fil.items():
    if not isinstance(rr, list):
        continue
    for row in rr:
        if (len(row) >= 3 and row[2] and str(row[0]).startswith("8-K")
                and "2.02" in str(row[1] or "")):
            try:
                earn[s].add(date.fromisoformat(row[2]))
            except Exception:
                pass

ser = {}
for s, v in eq.items():
    if not has_grid(s):
        continue
    d = {}
    for k, x in v.items():
        if len(k) != 10:
            continue
        c = x[0] if isinstance(x, list) else x
        if c:
            d[date.fromisoformat(k)] = float(c)
    if len(d) > 100:
        ser[s] = d

nE = sum(1 for s in ser if earn.get(s))
print(f"  universe: {len(ser)} optionable names with price history, "
      f"{nE} with 2.02 dates")
print(f"  ladder LR+ {LR_LADDER:.2f}   breakeven precision "
      f"{BREAKEVEN*100:.2f}%\n")

print(f"  {'gap':>6}{'hold':>6}{'ahead':>7}{'sessions':>10}{'crashes':>9}"
      f"{'base':>8}{'P|earn':>8}{'lift':>7}{'cover':>7}{'precision':>11}{'':>7}")
print("  " + "-" * 92)
for GAP in (-15.0, -20.0):
    for HOLD, AHEAD in ((7, 10), (10, 14), (5, 7)):
        n_sess = n_ev = 0
        n_cond = n_ev_cond = 0
        for s, px in ser.items():
            days = sorted(px)
            ed = earn.get(s) or set()
            # crash days for this name
            crash = set()
            for a, b in zip(days, days[1:]):
                if px[a] <= 0 or px[a] < PX_MIN:
                    continue
                g = (px[b] / px[a] - 1) * 100
                if GAP_FLOOR <= g <= GAP and not is_split(px[b] / px[a]):
                    crash.add(b)
            if not crash and not ed:
                # still counts toward sessions
                pass
            for i, d in enumerate(days):
                # need a full holding window ahead
                if i + HOLD >= len(days):
                    break
                n_sess += 1
                ahead = days[i + 1:i + 1 + HOLD]
                ev = any(x in crash for x in ahead)
                cond = any(d < e <= d + timedelta(days=AHEAD) for e in ed)
                if ev:
                    n_ev += 1
                if cond:
                    n_cond += 1
                    if ev:
                        n_ev_cond += 1
        base = n_ev / n_sess if n_sess else 0
        pe = n_ev_cond / n_cond if n_cond else 0
        lift = pe / base if base else 0
        cover = n_ev_cond / n_ev if n_ev else 0
        odds = pe / (1 - pe) * LR_LADDER if pe < 1 else float("inf")
        prec = odds / (1 + odds)
        verdict = "PAYS" if prec > BREAKEVEN else f"{BREAKEVEN/prec:.1f}x short"
        print(f"  {GAP:>6.0f}{HOLD:>6}{AHEAD:>7}{n_sess:>10,}{n_ev:>9,}"
              f"{base*100:>7.2f}%{pe*100:>7.2f}%{lift:>7.2f}{cover*100:>6.0f}%"
              f"{prec*100:>10.2f}%{verdict:>12}")
print(f"\n  cond. share of sessions (pre-earnings window as a fraction of all): "
      f"{n_cond/n_sess*100:.0f}%")
