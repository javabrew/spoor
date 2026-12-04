"""SHAPE, not size. Structural footprints per case, counted - never summed.

The user: "one wing's net opening flow is still averaging or summing. We need a
PATTERN." Correct - the previous detector gated on a weekly dollar total, which
is an aggregate wearing a detector's clothes. Nothing about it could tell a
single $2m block from twenty $100k prints spread over a fortnight, and those are
completely different animals.

So these three measure the SHAPE of the flow. Each is a count of structural
events on one wing, and the direction call is whichever wing shows more:

  AWAKE   strikes that traded NOTHING across the whole baseline window and then
          traded in the final week. This is the ladder idea: a dormant strike
          coming alive. GOOG and INTC both showed it.

  RUN     the longest number of CONSECUTIVE sessions in the final week on which
          the SAME (expiry, strike) was net bought. Someone building a position
          returns to the same contract day after day; a hedger buys once. One
          big day gives RUN=1 whatever the dollars.

  CONC    how many strikes carry 80% of the final week's net buying. A position
          is 1-2 strikes. Portfolio or index hedging is smeared over many. Low
          CONC is the position-like shape.

Direction: put-side shape stronger -> DOWN, call-side stronger -> UP, a tie is
NO TRADE and is excluded from the hit rate rather than guessed.

The null is the bigger class's share, printed. Every threshold is swept and the
whole surface shown, because with 41 cases a good cell can always be found.

Usage:  python3.12 study/spoor/spoor_shape.py [panel.csv] [minv]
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
MINV = float(sys.argv[2]) if len(sys.argv) > 2 else 25000.0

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


def shapes(e, minv):
    pre = date.fromisoformat(e["pre"])
    # per (wing, expiry, strike, session): gross and net dollars
    g = defaultdict(float); n = defaultdict(float); allday = defaultdict(float)
    for ts, d, exp, side, k, av, bv, c in e["b"]:
        if d > pre:
            continue
        sp = spot_at(e, ts)
        if sp is None:
            continue
        if not ((k < sp) if side == "P" else (k > sp)):
            continue
        allday[d] += (av + bv) * c * 100
        g[(side, exp, k, d)] += (av + bv) * c * 100
        n[(side, exp, k, d)] += (av - bv) * c * 100
    days = [d for d in sorted(allday) if allday[d] > 0 and d <= pre]
    if len(days) < 15:
        return None
    w1, base = set(days[-5:]), set(days[-15:-10])
    out = {}
    for side in "PC":
        ks = {(x[1], x[2]) for x in g if x[0] == side}
        # AWAKE - silent through the whole baseline, active in the final week
        awake = 0
        for exp, k in ks:
            b = sum(g[(side, exp, k, d)] for d in base)
            w = sum(g[(side, exp, k, d)] for d in w1)
            if b == 0 and w >= minv:
                awake += 1
        # RUN - longest consecutive-session streak of net buying, same contract
        od = sorted(w1)
        run = 0
        for exp, k in ks:
            cur = 0
            for d in od:
                if n[(side, exp, k, d)] >= minv:
                    cur += 1; run = max(run, cur)
                else:
                    cur = 0
        # CONC - strikes carrying 80% of the final week's net buying
        tot = sorted((sum(max(n[(side, exp, k, d)], 0) for d in w1)
                      for exp, k in ks), reverse=True)
        tot = [x for x in tot if x > 0]
        s = sum(tot); acc = 0; conc = 0
        for x in tot:
            acc += x; conc += 1
            if s and acc >= 0.8 * s:
                break
        out[side] = dict(awake=awake, run=run, conc=conc if conc else 99,
                         net=s)
    return out


CASES = {}
for key, e in ev.items():
    q = shapes(e, MINV)
    if q:
        CASES[key] = (q, e["gap"])
dnn = sum(1 for _, (q, gp) in CASES.items() if gp < 0)
print(f"  source {SRC.name}   leg floor ${MINV:,.0f}")
print(f"  {len(ev)} cases, {len(CASES)} with 15+ sessions "
      f"({dnn} down, {len(CASES)-dnn} up)")
print(f"  null = always guess the bigger class = "
      f"{100*max(dnn,len(CASES)-dnn)/len(CASES):.0f}%\n")

print(f"  SHAPE MEDIANS by outcome  (put wing / call wing)")
print(f"    {'':<10}{'DOWN cases':>22}{'UP cases':>22}")
import statistics as st
for f in ("awake", "run", "conc"):
    dp = st.median([q["P"][f] for _, (q, gp) in CASES.items() if gp < 0])
    dc = st.median([q["C"][f] for _, (q, gp) in CASES.items() if gp < 0])
    up_ = st.median([q["P"][f] for _, (q, gp) in CASES.items() if gp > 0])
    uc = st.median([q["C"][f] for _, (q, gp) in CASES.items() if gp > 0])
    print(f"    {f:<10}{dp:>10.1f} /{dc:>9.1f}{up_:>12.1f} /{uc:>9.1f}")

print(f"\n  DIRECTION CALL - the wing with the stronger shape, by margin M")
print(f"  {'shape':<8}{'M':>4}{'calls':>7}{'correct':>9}{'hit':>7}{'binom p':>9}"
      f"{'no-trade':>10}   fired on")
res = []
for f, better in (("awake", "hi"), ("run", "hi"), ("conc", "lo")):
    for M in (1, 2, 3):
        nc = c = 0; skip = 0; who = []
        for key, (q, gp) in CASES.items():
            a, b = q["P"][f], q["C"][f]
            if better == "lo":
                a, b = -a, -b
            if a - b >= M:
                s = "P"
            elif b - a >= M:
                s = "C"
            else:
                skip += 1; continue
            nc += 1
            ok = (s == "P" and gp < 0) or (s == "C" and gp > 0)
            c += ok
            who.append(f"{key[0]}{'+' if ok else '-'}")
        if nc < 4:
            continue
        p = sum(math.comb(nc, i) for i in range(c, nc + 1)) / 2 ** nc
        res.append((p, nc, c, f, M))
        print(f"  {f:<8}{M:>4}{nc:>7}{c:>9}{100*c/nc:>6.0f}%{p:>9.3f}"
              f"{skip:>10}   {' '.join(who[:8])}")
if res:
    res.sort()
    p, nc, c, f, M = res[0]
    print(f"\n  best cell: {f} margin {M} -> {c}/{nc} = {100*c/nc:.0f}%, "
          f"binom p {p:.3f}")
    print(f"  {len(res)} cells printed; best-of-{len(res)} is worth about "
          f"{min(1.0, p*len(res)):.2f} after the search.")
