"""A per-case DIRECTIONAL PATTERN, not a group average.

The user: "remember we are looking for a directional hint that should be more
pronounced in the last week. Not averages, just some pattern" - and earlier,
"We don't need only averages. We need a trace, or a spoor!"

Every test so far compared medians or AUCs across groups. That cannot find a
detector which is SILENT on most cases and RIGHT on a few: the silent majority
drags the average to zero. So this asks a different question - in each case
separately, is there a footprint, and if there is, which way does it point?

THE PATTERN, per case, over OTM legs where open interest ROSE (opened):
    net$(wing)  = ask dollars - bid dollars   i.e. net BOUGHT
    w1          = the final 5 pre-release sessions
    base        = sessions -11 .. -15, the quiet reference
  FIRE when the stronger wing in w1 satisfies all three:
    SIZE        net$ >= MINABS                      not noise
    DOMINANCE   net$ >= R x the other wing's net$   one-sided, not two-way
    ESCALATION  net$ >= G x its own base net$       NEW, not habitual
  CALL          put-dominant -> DOWN, call-dominant -> UP

The null is 50%: the sample is 25 down and 25 up by construction.

THE SURFACE IS SWEPT AND PRINTED WHOLE. With 50 cases and three knobs a good
cell can always be found, so no cell here is a result. A cell is a HYPOTHESIS to
be checked on the 17 unused movers plus November's reports.

Usage:  python3.12 study/spoor/spoor_pattern.py [panel.csv]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, math, pathlib, sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(SPOOR_HOME)
ET = timezone(timedelta(hours=-4))
SRC = H / (sys.argv[1] if len(sys.argv) > 1 else "panel_earn5.csv")

ev = defaultdict(lambda: {"b": [], "oi": defaultdict(dict),
                          "eq": ([], []), "pre": "", "gap": 0.0})
for r in csv.DictReader(open(SRC)):
    e = ev[(r["sym"], r["anchor"])]
    e["pre"] = r["pre_end"]; e["gap"] = float(r["gap"])
    try:
        ts = datetime.fromisoformat(r["ts"]).astimezone(ET)
        c = float(r["close"] or 0)
    except (TypeError, ValueError):
        continue
    if r["side"] == "EQ":
        if c > 0:
            e["eq"][0].append(ts); e["eq"][1].append(c)
        continue
    if r["side"] not in ("P", "C"):
        continue
    try:
        d = date.fromisoformat(r["date"]); k = float(r["strike"])
        bv = float(r["bid_volume"] or 0); av = float(r["ask_volume"] or 0)
        o = float(r["open_interest"] or 0)
    except (TypeError, ValueError):
        continue
    if o > 0:
        e["oi"][(r["side"], r["expiry"], k)][d] = o
    if c > 0 and (av + bv) > 0:
        e["b"].append((ts, d, r["expiry"], r["side"], k, av, bv, c))
for e in ev.values():
    z = sorted(zip(*e["eq"])) if e["eq"][0] else []
    e["eq"] = ([a for a, _ in z], [b for _, b in z])


def spot_at(e, ts):
    t, c = e["eq"]
    if not t:
        return None
    i = bisect.bisect_right(t, ts) - 1
    if i < 0 or (ts - t[i]).total_seconds() > 3 * 3600:
        return None
    return c[i]


def oi_rose(e, side, exp, k, d):
    s2 = e["oi"].get((side, exp, k), {})
    ds = sorted(s2)
    nx = [x for x in ds if x > d]; pv = [x for x in ds if x <= d]
    return bool(nx and pv) and s2[nx[0]] - s2[pv[-1]] > 0


def legs(e):
    """per-session net BOUGHT dollars per wing, OTM, opened, pre-release"""
    net = {"P": defaultdict(float), "C": defaultdict(float)}
    any_ = defaultdict(float)
    pre = date.fromisoformat(e["pre"])
    for ts, d, exp, side, k, av, bv, c in e["b"]:
        if d > pre:
            continue
        sp = spot_at(e, ts)
        if sp is None:
            continue
        if not ((k < sp) if side == "P" else (k > sp)):
            continue
        any_[d] += (av + bv) * c * 100
        if not oi_rose(e, side, exp, k, d):
            continue
        net[side][d] += (av - bv) * c * 100
    days = [d for d in sorted(any_) if any_[d] > 0 and d <= pre]
    if len(days) < 15:
        return None
    w1, base = days[-5:], days[-15:-10]
    return {s: (sum(net[s][d] for d in w1), sum(net[s][d] for d in base))
            for s in "PC"}


CASES = {}
for key, e in ev.items():
    q = legs(e)
    if q:
        CASES[key] = (q, e["gap"])
print(f"  source {SRC.name}   {len(ev)} cases, {len(CASES)} with 15+ sessions")
dnn = sum(1 for _, (q, g) in CASES.items() if g < 0)
print(f"  {dnn} down, {len(CASES)-dnn} up   -> null hit rate "
      f"{100*max(dnn, len(CASES)-dnn)/len(CASES):.0f}% by always guessing the "
      f"bigger class\n")


def fire(q, minabs, R, G):
    out = []
    for s, other in (("P", "C"), ("C", "P")):
        n1, nb = q[s]
        o1, _ = q[other]
        if n1 < minabs:
            continue
        if n1 < R * max(o1, 1.0):
            continue
        if n1 < G * max(nb, 1.0):
            continue
        out.append(s)
    return out[0] if len(out) == 1 else None


print(f"  {'MINABS':>9}{'R':>5}{'G':>5}{'fires':>7}{'correct':>9}{'hit':>7}"
      f"{'binom p':>9}   fired on")
best = []
for minabs in (100000, 250000, 500000, 1000000):
    for R in (2, 3, 5):
        for G in (2, 3, 5):
            f = c = 0; who = []
            for key, (q, g) in CASES.items():
                s = fire(q, minabs, R, G)
                if s is None:
                    continue
                f += 1
                ok = (s == "P" and g < 0) or (s == "C" and g > 0)
                c += ok
                who.append(f"{key[0]}{'+' if ok else '-'}")
            if f < 4:
                continue
            p = sum(math.comb(f, i) for i in range(c, f + 1)) / 2 ** f
            best.append((p, f, c, minabs, R, G))
            print(f"  {minabs:>9,}{R:>5}{G:>5}{f:>7}{c:>9}{100*c/f:>6.0f}%"
                  f"{p:>9.3f}   {' '.join(who[:9])}")
if best:
    best.sort()
    p, f, c, m, R, G = best[0]
    print(f"\n  best cell: MINABS ${m:,} R {R} G {G} -> {c}/{f} = "
          f"{100*c/f:.0f}%, binom p {p:.3f}")
    print(f"  {len(best)} cells printed. A best-of-{len(best)} p-value of "
          f"{p:.3f} is worth about {min(1.0, p*len(best)):.2f} once the search "
          f"is paid for.")
