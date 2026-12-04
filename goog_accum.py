"""GRADUAL accumulation and SHORT CALLS in GOOG's pre-earnings tape.

The user: "maybe I was wrong: gradual put buying into the earnings. Also look
at short calls."

Two different hypotheses from the sweep story, and open interest is the right
instrument for both. Volume without OI growth is day-trading or market making;
volume WITH OI growth is somebody building and holding a position. A bearish
builder either buys puts (put OI up, bought at the ask) or writes calls (call
OI up, sold at the bid) - or both, which is a risk reversal.

Reports per strike, 2026-10-19 -> 2026-10-28:
    OI change, net signed volume, and whether the two agree

Usage:  python3.12 study/spoor/goog_accum.py [min_oi_change]
"""
import csv, pathlib, statistics as st, sys
from collections import defaultdict
from datetime import date

H = pathlib.Path(__file__).parent
MINOI = float(sys.argv[1]) if len(sys.argv) > 1 else 300
SPOT = 322.35
A, B = date(2026, 10, 19), date(2026, 10, 28)

rows = list(csv.DictReader(open(H / "goog_1m.csv")))
oi = defaultdict(dict)        # (side,exp,strike) -> date -> oi
flow = defaultdict(lambda: [0.0, 0.0, 0.0])   # key -> [vol, bid, ask]
daily = defaultdict(lambda: [0.0, 0.0, 0.0])  # (side,date) -> [vol,bid,ask]
for r in rows:
    if r["side"] not in ("P", "C"):
        continue
    try:
        d = date.fromisoformat(r["date"]); k = float(r["strike"])
        v = float(r["volume"] or 0); bv = float(r["bid_volume"] or 0)
        av = float(r["ask_volume"] or 0)
        o = float(r["open_interest"] or 0)
    except (TypeError, ValueError):
        continue
    if d < A or d > B:
        continue
    key = (r["side"], r["expiry"], k)
    if o > 0:
        oi[key][d] = o
    if v > 0:
        f = flow[key]
        f[0] += v; f[1] += bv; f[2] += av
        g = daily[(r["side"], d)]
        g[0] += v; g[1] += bv; g[2] += av

print(f"  GOOG 2026-10-19 .. 2026-10-28 (pre-earnings), spot {SPOT}")
print(f"\n  BOTH WINGS, SIGNED FLOW BY SESSION")
print(f"    {'date':<12}{'PUT vol':>9}{'put net':>9}{'put imb':>9}"
      f"{'CALL vol':>10}{'call net':>10}{'call imb':>10}")
print("    " + "-" * 70)
for d in sorted({k[1] for k in daily}):
    p = daily.get(("P", d), [0, 0, 0]); c = daily.get(("C", d), [0, 0, 0])
    pn, cn = p[2] - p[1], c[2] - c[1]
    pi = pn / (p[2] + p[1]) if p[2] + p[1] else 0
    ci = cn / (c[2] + c[1]) if c[2] + c[1] else 0
    print(f"    {str(d):<12}{p[0]:>9,.0f}{pn:>+9,.0f}{pi:>+8.0%}"
          f"{c[0]:>10,.0f}{cn:>+10,.0f}{ci:>+9.0%}")
for side, lbl in (("P", "PUTS"), ("C", "CALLS")):
    t = [daily[k] for k in daily if k[0] == side]
    V = sum(x[0] for x in t); Bd = sum(x[1] for x in t); Ak = sum(x[2] for x in t)
    print(f"    {lbl+' TOTAL':<12}{V:>9,.0f}{Ak-Bd:>+9,.0f}"
          f"{((Ak-Bd)/(Ak+Bd) if Ak+Bd else 0):>+8.0%}")

print(f"\n  ACCUMULATION: strikes whose OPEN INTEREST grew by >= {MINOI:.0f}")
print(f"    {'side':<5}{'expiry':<8}{'strike':>8}{'OI start':>10}{'OI end':>9}"
      f"{'OI chg':>9}{'volume':>9}{'net':>9}{'imb':>7}{'reading':>22}")
print("    " + "-" * 96)
out = []
for key, series in oi.items():
    ds = sorted(series)
    if len(ds) < 2:
        continue
    chg = series[ds[-1]] - series[ds[0]]
    if chg < MINOI:
        continue
    f = flow.get(key, [0, 0, 0])
    net = f[2] - f[1]
    imb = net / (f[2] + f[1]) if f[2] + f[1] else 0
    out.append((chg, key, series[ds[0]], series[ds[-1]], f[0], net, imb))
out.sort(reverse=True)
for chg, key, o0, o1, v, net, imb in out[:28]:
    side, exp, k = key
    otm = (k < SPOT) if side == "P" else (k > SPOT)
    if not otm:
        read = "ITM - skip"
    elif imb > 0.15:
        read = "BOUGHT - long build"
    elif imb < -0.15:
        read = "SOLD - short build"
    else:
        read = "two-sided"
    print(f"    {side:<5}{exp:<8}{k:>8.1f}{o0:>10,.0f}{o1:>9,.0f}{chg:>+9,.0f}"
          f"{v:>9,.0f}{net:>+9,.0f}{imb:>+6.0%}{read:>22}")

print(f"\n  SUMMARY of OI builds (OTM only, >= {MINOI:.0f} contracts)")
for side, lbl in (("P", "puts"), ("C", "calls")):
    sel = [x for x in out if x[1][0] == side
           and ((x[1][2] < SPOT) if side == "P" else (x[1][2] > SPOT))]
    if not sel:
        continue
    bought = [x for x in sel if x[6] > 0.15]
    sold = [x for x in sel if x[6] < -0.15]
    print(f"    {lbl:<6} {len(sel):>2} strikes built   "
          f"{len(bought):>2} net BOUGHT ({sum(x[0] for x in bought):+,.0f} OI)   "
          f"{len(sold):>2} net SOLD ({sum(x[0] for x in sold):+,.0f} OI)   "
          f"{len(sel)-len(bought)-len(sold):>2} two-sided")
