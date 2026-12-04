"""If the signal sits near the money, can a near-the-money call still pay 5x?

Claude wrote "the effect sits near the money, NOT in the 5x tickets" and that
conflated two separate questions:

  1. WHERE IS THE FLOW MEASURABLE - the detector. That is near the money.
  2. WHAT DO YOU BUY once a window is flagged - entirely your choice. The
     signal flags a NAME-WINDOW, not a contract. Nothing forces you to buy the
     strike the informed flow bought.

Question 2 is what this file answers: for every contract in the panel, grouped
by how far out of the money and how short-dated it was, what multiple did it
pay on the announcement, and how often did it reach 5x or 10x.

Entry  = close on session 1, the last session before the news
Exit   = best close in the five sessions after - you sell into the gap, not at
         expiry, which is how the trade would actually be managed

Usage:  python3.12 study/spoor/payoff_by_band.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv
import pathlib
import statistics
from collections import defaultdict

PANEL = pathlib.Path(_os.path.join(SPOOR_HOME, "panel.csv"))
MNY = ((1.00, 1.05, "ATM 1.00-1.05"), (1.05, 1.15, "1.05-1.15"),
       (1.15, 1.25, "1.15-1.25"), (1.25, 1.40, "1.25-1.40"),
       (1.40, 9.0, "1.40+"))
DTE = ((1, 30, "<=30d"), (31, 60, "31-60d"), (61, 10 ** 9, "61d+"))


def main():
    by = defaultdict(dict)
    with PANEL.open() as f:
        for r in csv.DictReader(f):
            if r["window"] != "pre":
                continue
            by[(r["sym"], r["contract"])][int(r["sessions_before"])] = r

    trades = []
    for (sym, con), d in by.items():
        e = d.get(1) or d.get(2)
        if not e:
            continue
        ep = float(e["close"] or 0)
        post = [float(d[k]["close"] or 0) for k in d if k < 0]
        if ep <= 0 or not post:
            continue
        trades.append(dict(sym=sym, mult=max(post) / ep, entry=ep,
                           mny=float(e["moneyness"]), dte=int(e["dte"])))

    print(f"{len(trades):,} contracts priced the session before the news and "
          f"again after, across {len({t['sym'] for t in trades})} takeovers\n")
    print(f"  {'moneyness':<16}{'tenor':<9}{'n':>6}{'med entry':>11}"
          f"{'med mult':>10}{'>=3x':>7}{'>=5x':>7}{'>=10x':>7}{'lost':>7}")
    print("  " + "-" * 80)
    for lo, hi, mlab in MNY:
        for dlo, dhi, dlab in DTE:
            g = [t for t in trades if lo <= t["mny"] < hi and dlo <= t["dte"] <= dhi]
            if len(g) < 10:
                continue
            m = [t["mult"] for t in g]
            n = len(g)
            print(f"  {mlab:<16}{dlab:<9}{n:>6}"
                  f"{statistics.median([t['entry'] for t in g]):>11.2f}"
                  f"{statistics.median(m):>9.1f}x"
                  f"{sum(x >= 3 for x in m)/n:>7.0%}"
                  f"{sum(x >= 5 for x in m)/n:>7.0%}"
                  f"{sum(x >= 10 for x in m)/n:>7.0%}"
                  f"{sum(x < 1 for x in m)/n:>7.0%}")
        print()
    print("  'lost' = the contract was worth LESS after the announcement than")
    print("  the session before it. On a takeover that happens when the bid is")
    print("  below the strike, or near it, and the premium bleeds out.")


if __name__ == "__main__":
    main()
