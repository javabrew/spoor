"""Characterise the payoff by STRIKE POSITION, not by a moneyness window.

The user's objection, and it is correct: the bands in the previous sweep had
different widths. 0-3% out is 3 points wide, 6-15% is 9, 20-35% is 15, 35-70%
is 35. A wider band collects more contracts per name, so the per-name medians
were not comparable and the "best band" was partly a width artifact.

Strike RANK fixes it. For each name, order the listed strikes around the spot
and label them: 1st strike above spot, 2nd above, and so on. Every rank is then
exactly one strike wide for every name, whatever that name's strike spacing
happens to be. It is also the only unit that exists on a real chain - you pick
a strike, not a percentage.

This is characterisation of the sample, not a trade recommendation. The project
is at the pattern-finding stage.

Usage:  python3.12 study/spoor/by_strike_rank.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, statistics
from collections import defaultdict

P = pathlib.Path(_os.path.join(SPOOR_HOME, "panel.csv"))
DTE_MAX, ENTRY_MAX = 45, 5


def collect(win):
    by, spot = defaultdict(dict), defaultdict(dict)
    with P.open() as f:
        for r in csv.DictReader(f):
            if r["window"] != win:
                continue
            by[(r["sym"], r["contract"])][int(r["sessions_before"])] = r
            spot[r["sym"]][int(r["sessions_before"])] = float(r["spot"])

    # entry rows per name, then rank the strikes that exist around the spot
    cand = defaultdict(list)
    for (sym, con), d in by.items():
        e = next((d[s] for s in range(1, ENTRY_MAX + 1) if s in d), None)
        if not e or float(e["close"] or 0) <= 0 or int(e["dte"]) > DTE_MAX:
            continue
        post = [float(d[j]["close"] or 0) for j in d if j < 0]
        px1 = max((spot[sym][j] for j in spot[sym] if j < 0), default=0.0)
        k = float(e["strike"])
        xp = max(post) if post else max(0.0, px1 - k)
        cand[sym].append(dict(k=k, entry=float(e["close"]), mult=xp / float(e["close"]),
                              spot=float(e["spot"]), mny=float(e["moneyness"]),
                              dte=int(e["dte"]), con=con))
    out = defaultdict(list)
    for sym, g in cand.items():
        # one entry per strike: if several expiries, keep the shortest-dated
        best = {}
        for x in g:
            if x["k"] not in best or x["dte"] < best[x["k"]]["dte"]:
                best[x["k"]] = x
        g = sorted(best.values(), key=lambda x: x["k"])
        px = g[0]["spot"]
        above = [x for x in g if x["k"] > px]
        below = [x for x in g if x["k"] <= px]
        for i, x in enumerate(above, start=1):
            out[("OTM", min(i, 6))].append((sym, x))
        for i, x in enumerate(reversed(below), start=1):
            out[("ITM", min(i, 3))].append((sym, x))
    return out


def main():
    pre, ctl = collect("pre"), collect("ctrl")
    print("PAYOFF BY STRIKE POSITION - every rank is one strike wide for every")
    print("name. Entry = nearest session in 1-5; exit = best of next 5, floored")
    print("at intrinsic. Characterisation only, no trade implied.\n")
    print(f"  {'strike':<22}{'names':>6}{'med % out':>11}{'med cost':>10}"
          f"{'med mult':>10}{'>=5x':>7}{'>=3x':>7}{'lost':>7}{'ctrl':>8}")
    print("  " + "-" * 88)
    order = [("ITM", 3), ("ITM", 2), ("ITM", 1),
             ("OTM", 1), ("OTM", 2), ("OTM", 3), ("OTM", 4), ("OTM", 5), ("OTM", 6)]
    lab = {("ITM",1): "1st strike IN", ("ITM",2): "2nd strike IN",
           ("ITM",3): "3rd+ strike IN",
           ("OTM",1): "1st strike OUT", ("OTM",2): "2nd strike OUT",
           ("OTM",3): "3rd strike OUT", ("OTM",4): "4th strike OUT",
           ("OTM",5): "5th strike OUT", ("OTM",6): "6th+ strike OUT"}
    for key in order:
        g = pre.get(key, [])
        if len(g) < 8:
            continue
        m = [x["mult"] for _, x in g]
        cg = ctl.get(key, [])
        cm = statistics.median([x["mult"] for _, x in cg]) if len(cg) >= 5 else None
        n = len(g)
        print(f"  {lab[key]:<22}{n:>6}"
              f"{statistics.median([x['mny']-1 for _,x in g]):>10.0%}"
              f"{statistics.median([x['entry'] for _,x in g]):>10.2f}"
              f"{statistics.median(m):>9.1f}x"
              f"{sum(x>=5 for x in m)/n:>7.0%}{sum(x>=3 for x in m)/n:>7.0%}"
              f"{sum(x<1 for x in m)/n:>7.0%}"
              + (f"{cm:>7.2f}x" if cm is not None else f"{'-':>8}"))
    print("\n  'lost' = the deal landed and the contract still finished below")
    print("  what you paid. 'ctrl' = same strike rank, same names, 120 days")
    print("  earlier, when nothing happened.")


if __name__ == "__main__":
    main()
