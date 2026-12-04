"""What precision does a pre-earnings put need? Derived from the option prices.

The user: "we need best precision on earnings due to high IV (already priced
in)." Correct, and the bar is higher here than in the ambush cell: there IV
rose only 1.15x while P(big move) rose 2.6-4.8x (unpriced-magnitude-edge),
whereas before earnings the move is fully priced (IV/RV ~ 2.27x,
put-trade-economics-earnings).

So compute the bar rather than assert it. For every earnings case already in
the 5-minute panel, price the put a bearish bet would actually buy - nearest
8% OTM at span 1, expiring after the anchor - and take its realised payoff at
intrinsic on the anchor. Then the breakeven precision is

    p* such that  p* * E[mult | DOWN] = 1        (a miss loses the whole debit)

Spans per spoor-vocabulary. Intrinsic exit ignores residual time value, so
winners are UNDERSTATED and p* is conservative.
"""
import csv, json, math, pathlib, random, statistics as st
from collections import defaultdict
from datetime import date

TARGET_OTM = 0.08
cal = json.loads(pathlib.Path("data/earn_cal.json").read_text())
ed = {s: {d for d, _ in v["ev"] if d}
      for s, v in cal.items() if isinstance(v, dict) and v.get("ev")}


def is_earn(sym, anchor, pad=4):
    ds = ed.get(sym)
    if not ds:
        return None
    a = date.fromisoformat(anchor)
    for x in ds:
        try:
            if abs((date.fromisoformat(x) - a).days) <= pad:
                return True
        except ValueError:
            pass
    return False


def f(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


spot_at = defaultdict(dict); cand = defaultdict(list)
grp = {}; gap = {}; dates = defaultdict(set)
for r in csv.DictReader(open("panel_parts.csv")):
    k = (r["sym"], r["anchor"])
    if r["date"] >= r["anchor"]:
        continue
    grp[k] = r["grp"]; gap[k] = f(r["gap"], 0.0); dates[k].add(r["date"])
    if r["side"] == "EQ":
        c = f(r["close"])
        if c:
            spot_at[k][r["ts"]] = c
        continue
    if r["side"] != "P":
        continue
    v, c = f(r["volume"], 0.0) or 0.0, f(r["close"], 0.0) or 0.0
    if v <= 0 or c <= 0:
        continue
    cand[k].append(dict(ts=r["ts"], date=r["date"], K=f(r["strike"], 0.0) or 0.0,
                        px=c, exp=r["expiry"], iv=f(r["iv"], 0.0) or 0.0))

span = {}
for k, ds in dates.items():
    for i, d in enumerate(sorted(ds, reverse=True), start=1):
        span[(k, d)] = i


def exp_date(x):
    x = x.strip()
    return date.fromisoformat(x) if "-" in x else date(2000 + int(x[:2]), int(x[2:4]), int(x[4:6]))


trades = []
for k, xs in cand.items():
    if is_earn(k[0], k[1]) is not True:
        continue
    anch = date.fromisoformat(k[1])
    best = None
    for x in xs:
        if span.get((k, x["date"])) != 1:            # entry at span 1
            continue
        S = spot_at[k].get(x["ts"])
        if not S or x["K"] >= S or x["px"] <= 0:
            continue
        try:
            if exp_date(x["exp"]) <= anch:
                continue
        except Exception:
            continue
        d = abs((1 - x["K"] / S) - TARGET_OTM)
        if best is None or d < best[0]:
            best = (d, x, S)
    if not best:
        continue
    _, x, S = best
    s_end = S * (1 + gap[k] / 100.0)
    trades.append(dict(case=k, down=gap[k] < 0, gap=gap[k], entry=x["px"],
                       otm=100 * (1 - x["K"] / S), iv=x["iv"],
                       mult=max(x["K"] - s_end, 0.0) / x["px"]))

print("  %d earnings cases in the 5-minute panel with a priceable ~%.0f%% OTM put"
      % (len(trades), 100 * TARGET_OTM))
dn = [t for t in trades if t["down"]]; up = [t for t in trades if not t["down"]]
print("    %d DOWN / %d UP   median |gap| %.1f%%   median entry $%.2f\n"
      % (len(dn), len(up), st.median([abs(t["gap"]) for t in trades]),
         st.median([t["entry"] for t in trades])))
if not dn:
    raise SystemExit

print("  REALISED PAYOFF of the put, exit at intrinsic on the anchor")
print("    %-18s%7s%11s%11s%9s%9s" % ("group", "n", "median", "MEAN", ">=2x", ">=5x"))
for nm, g in (("DOWN earnings", dn), ("UP earnings", up), ("all earnings", trades)):
    m = [t["mult"] for t in g]
    print("    %-18s%7d%10.2fx%10.2fx%9d%9d"
          % (nm, len(g), st.median(m), st.mean(m),
             sum(1 for x in m if x >= 2), sum(1 for x in m if x >= 5)))

E = st.mean([t["mult"] for t in dn])
rnd = random.Random(5)
bs = sorted(st.mean([dn[rnd.randrange(len(dn))]["mult"] for _ in dn]) for _ in range(6000))
print("\n  THE BAR")
print("    E[multiple | earnings DOWN]  %.2fx   95%% CI [%.2f, %.2f]" % (E, bs[150], bs[5849]))
print("    breakeven precision p* = 1 / E  =  %.0f%%   (CI %.0f%% to %.0f%%)"
      % (100 / E if E else 0, 100 / bs[5849] if bs[5849] else 0,
         100 / bs[150] if bs[150] else 0))
base = len(dn) / len(trades)
print("    base rate of DOWN in this pool: %.0f%%" % (100 * base))
print("    so the trace must lift P(DOWN) from %.0f%% to %.0f%% - a factor of %.2fx"
      % (100 * base, 100 / E if E else 0, (1 / E) / base if E else 0))
print("\n  for comparison, the AMBUSH cell needed E = 8.23x -> p* = 12.1%,")
print("  because those options were CHEAP relative to the move.")
