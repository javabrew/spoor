"""Is 2-5% OTM a PLATEAU or a knife edge? Sweep the band boundaries.

The user: "well 5-15 may be also."

2-5% OTM over the T-2 15:00 -> T-1 10:00 window gave 74-77% directional hit on
38 cases while 0-2% gave 48% and 5-10% gave 45%. That sharp localisation is
either the signal genuinely living in one band, or a lucky cut.

The test is simple: a real effect is a PLATEAU. Boundaries near the winning one
should also work, degrading smoothly as the band drifts off the signal. A knife
edge - one cell alive with every neighbour dead - is how a lucky cut looks.

So this sweeps arbitrary (lo, hi) moneyness ranges, including the user's 5-15%,
and prints the hit rate for movers and for the control placebo side by side.

Usage:  python3.12 study/spoor/band_sweep.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, math, pathlib, statistics as st
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(SPOOR_HOME)
ET = timezone(timedelta(hours=-4))


def build(src):
    ev = defaultdict(lambda: {"b": [], "eq": ([], []), "pre": "", "gap": 0.0})
    for r in csv.DictReader(open(src)):
        e = ev[(r["sym"], r["anchor"])]
        e["pre"] = r["pre_end"]; e["gap"] = float(r["gap"])
        try:
            ts = datetime.fromisoformat(r["ts"]).astimezone(ET)
            c = float(r["close"] or 0)
        except (TypeError, ValueError):
            continue
        if c <= 0:
            continue
        if r["side"] == "EQ":
            e["eq"][0].append(ts); e["eq"][1].append(c); continue
        if r["side"] not in ("P", "C"):
            continue
        try:
            d = date.fromisoformat(r["date"]); k = float(r["strike"])
            bv = float(r["bid_volume"] or 0); av = float(r["ask_volume"] or 0)
        except (TypeError, ValueError):
            continue
        if av + bv > 0:
            e["b"].append((ts, d, r["side"], k, av, bv, c))
    out = {}
    for key, e in ev.items():
        z = sorted(zip(*e["eq"])) if e["eq"][0] else []
        t, cl = [a for a, _ in z], [b for _, b in z]
        if not t:
            continue
        pre = date.fromisoformat(e["pre"])
        days = sorted({d for _, d, _, _, _, _, _ in e["b"] if d <= pre})
        if len(days) < 2:
            continue
        t1, t2 = days[-1], days[-2]
        legs = []
        for ts, d, side, k, av, bv, c in e["b"]:
            if not ((d == t2 and ts.hour >= 15) or (d == t1 and ts.hour < 10)):
                continue
            i = bisect.bisect_right(t, ts) - 1
            if i < 0 or (ts - t[i]).total_seconds() > 3 * 3600:
                continue
            sp = cl[i]
            m = (sp - k) / sp if side == "P" else (k - sp) / sp
            if m <= 0:
                continue
            aq, bq = av * c * 100, bv * c * 100
            legs.append((m, (aq - bq) * (1 if side == "P" else -1), aq + bq))
        if legs:
            out[key] = (legs, e["gap"])
    return out


def hit(C, lo, hi):
    n = c = 0
    for key, (legs, gp) in C.items():
        net = sum(x[1] for x in legs if lo <= x[0] < hi)
        tot = sum(x[2] for x in legs if lo <= x[0] < hi)
        if tot <= 0:
            continue
        tl = net / tot
        if tl == 0:
            continue
        n += 1
        c += (tl > 0 and gp < 0) or (tl < 0 and gp > 0)
    return n, c


M = build(H / "panel_earn5.csv")
K = build(H / "panel_ctrl5.csv")
print(f"  movers {len(M)}  controls {len(K)}   WINDOW = T-2 15:00 -> T-1 10:00")
print(f"  sign rule: net puts bought > 0 -> predict DOWN\n")
print(f"  {'band':<14}{'n':>5}{'hit':>7}{'binom p':>9}   {'ctrl n':>7}"
      f"{'ctrl hit':>10}")
GRID = [(0, .02), (0, .03), (0, .05), (.01, .04), (.015, .045), (.02, .05),
        (.02, .06), (.02, .07), (.025, .055), (.03, .06), (.03, .08),
        (.02, .10), (.05, .10), (.05, .15), (.07, .15), (.10, 9.0),
        (.02, 9.0), (0, 9.0)]
for lo, hi in GRID:
    n, c = hit(M, lo, hi)
    if n < 10:
        continue
    p = sum(math.comb(n, i) for i in range(c, n + 1)) / 2 ** n
    nk, ck = hit(K, lo, hi)
    lbl = f"{100*lo:.1f}-{'inf' if hi > 1 else f'{100*hi:.1f}'}%"
    star = "  <<<" if c / n >= 0.65 and p < 0.05 else ""
    print(f"  {lbl:<14}{n:>5}{100*c/n:>6.0f}%{p:>9.3f}   {nk:>7}"
          f"{(f'{100*ck/nk:.0f}%' if nk else '-'):>10}{star}")
