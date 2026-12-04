"""At and just off the money, per name. The band the user actually wants.

Two changes from per_name.py, both because the user pushed closer in:

  BAND    moneyness 0.98-1.10 - at the money to 10% out. The user's own picks:
          CZR 21-25 against a 20.79 spot, APTV 57-58 against 56.44. The earlier
          1.05-1.25 band was further out than that.

  ENTRY   the nearest available session in 1-5, not "session 1 or nothing".
          DXFeed emits no candle on a day a contract did not trade, so the old
          rule silently discarded every contract that was QUIET the day before
          the news - and quiet is normal for a near-ATM strike in a name nobody
          is excited about yet. That selection kept the already-active contracts
          and threw away the rest, which is backwards for this study. APTV's
          57.5 strike vanished exactly this way.

Exit is the best close in the five sessions after, floored at intrinsic against
the post-event spot, because a contract that stops printing after a gap is still
exercisable.

Usage:  python3.12 study/spoor/near_money.py [lo] [hi]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, statistics, sys
from collections import defaultdict

P = pathlib.Path(_os.path.join(SPOOR_HOME, "panel.csv"))
LO = float(sys.argv[1]) if len(sys.argv) > 1 else 0.98
HI = float(sys.argv[2]) if len(sys.argv) > 2 else 1.10
DTE_MAX, ENTRY_MAX = 45, 5


def collect(win):
    by, spot, ev = defaultdict(dict), defaultdict(dict), {}
    with P.open() as f:
        for r in csv.DictReader(f):
            if r["window"] != win:
                continue
            by[(r["sym"], r["contract"])][int(r["sessions_before"])] = r
            spot[r["sym"]][int(r["sessions_before"])] = float(r["spot"])
            ev[r["sym"]] = r["event_date"]
    out = defaultdict(list)
    for (sym, con), d in by.items():
        e = next((d[s] for s in range(1, ENTRY_MAX + 1) if s in d), None)
        if not e:
            continue
        ep = float(e["close"] or 0)
        k, mny = float(e["strike"]), float(e["moneyness"])
        if ep <= 0 or not (LO <= mny < HI) or int(e["dte"]) > DTE_MAX:
            continue
        post = [float(d[j]["close"] or 0) for j in d if j < 0]
        px1 = max((spot[sym][j] for j in spot[sym] if j < 0), default=0.0)
        xp = max(post) if post else max(0.0, px1 - k)
        out[sym].append(dict(entry=ep, mult=xp / ep, strike=k, mny=mny,
                             dte=int(e["dte"]), spot=float(e["spot"]),
                             sess=int(e["sessions_before"]), con=con))
    return out, ev, spot


def main():
    pre, ev, sp = collect("pre")
    ctl, _, _ = collect("ctrl")
    rows = []
    for sym, g in pre.items():
        m = [x["mult"] for x in g]
        px0 = g[0]["spot"]
        px1 = max((sp[sym][j] for j in sp[sym] if j < 0), default=0.0)
        c = [x["mult"] for x in ctl.get(sym, [])]
        rows.append(dict(sym=sym, date=ev[sym], gap=px1 / px0 - 1 if px0 else 0,
                         n=len(g), e=statistics.median([x["entry"] for x in g]),
                         med=statistics.median(m), best=max(m),
                         hit5=sum(x >= 5 for x in m) / len(m),
                         cmed=statistics.median(c) if c else None))
    rows.sort(key=lambda r: -r["med"])
    print(f"AT AND JUST OFF THE MONEY: moneyness {LO}-{HI}, DTE <= {DTE_MAX}")
    print(f"entry = nearest session in 1-{ENTRY_MAX}, exit = best of next 5 "
          f"(intrinsic floor)\n")
    print(f"  {'sym':<6}{'announced':<12}{'gap':>6}{'n':>4}{'med cost':>10}"
          f"{'med mult':>10}{'>=5x':>7}{'best':>8}{'ctrl med':>10}")
    print("  " + "-" * 73)
    for r in rows:
        cm = f"{r['cmed']:.2f}x" if r["cmed"] is not None else "-"
        print(f"  {r['sym']:<6}{r['date']:<12}{r['gap']:>5.0%}{r['n']:>4}"
              f"{r['e']:>10.2f}{r['med']:>9.1f}x{r['hit5']:>7.0%}"
              f"{r['best']:>7.0f}x{cm:>10}")
    med = [r["med"] for r in rows]
    print(f"\n  {len(rows)} names with a contract in the band")
    print(f"  median of the per-name medians   {statistics.median(med):.1f}x")
    print(f"  median contract paid 5x+         {sum(x>=5 for x in med)}/{len(med)}"
          f"  ({sum(x>=5 for x in med)/len(med):.0%})")
    print(f"  median contract paid 3x+         {sum(x>=3 for x in med)}/{len(med)}"
          f"  ({sum(x>=3 for x in med)/len(med):.0%})")
    print(f"  median contract LOST             {sum(x<1 for x in med)}/{len(med)}"
          f"  ({sum(x<1 for x in med)/len(med):.0%})")
    pr = [(r["med"], r["cmed"]) for r in rows if r["cmed"] is not None]
    if pr:
        print(f"\n  {len(pr)} names have the band in both windows; pre beat its "
              f"own control in {sum(1 for a,b in pr if a>b)}/{len(pr)}")
        print(f"    median pre {statistics.median([a for a,_ in pr]):.1f}x   "
              f"median ctrl {statistics.median([b for _,b in pr]):.2f}x")


if __name__ == "__main__":
    main()
