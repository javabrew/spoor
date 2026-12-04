"""Short-dated OTM calls only, read PER NAME across the 20 sessions.

Two corrections, both from the user:

  1. "short-dated OTM calls should be our focus" - which is also what
     Augustin/Brenner/Subrahmanyam found on 1,859 takeovers, and what our own
     winners looked like (median moneyness 1.24, median 30 DTE). Everything
     measured so far included ATM and ITM contracts that dilute the wing where
     the action is. Those rows exist only because the first pass missed the
     paying contracts and Claude over-corrected by widening the grid.

  2. "20-day aggregate is just one metric. I was interested to see the dynamics
     20 to 0." The time profile Claude produced was the AVERAGE of the dynamics
     across 92 names - a name peaking on day 14, another on day 6, another on
     day 3 all pool into a flat line. Flat in aggregate is consistent with every
     name being sharp. Meulbroek's unit was the individual trading DAY: one
     insider day averaged +3%, and half the entire run-up sat on those days.

So: filter to short-dated OTM, then read each name's own sequence.

  FOCUS  moneyness >= 1.05, DTE <= 60, calls
  OUTPUT per name - when its biggest day fell, how concentrated it was,
         and whether the pre window is spikier than its own control

Usage:  python3.12 study/spoor/dynamics.py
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
MNY_MIN, N_EXPIRY = 1.05, 2


def load():
    """Short-dated OTM calls only.

    "Short-dated" is NOT a fixed DTE cut.  A name whose nearest expiry is 45
    days out would vanish under dte <= 30, and a weekly name would keep six
    expiries under dte <= 60.  So it is relative: within each (name, window,
    session) keep only the N_EXPIRY nearest expiries actually listed that day.
    That is what "the front one or two expiries" means on the tape.
    """
    raw = []
    with PANEL.open() as f:
        for r in csv.DictReader(f):
            try:
                mny = float(r["moneyness"]); dte = int(r["dte"])
                vol = float(r["volume"]); s = int(r["sessions_before"])
            except (ValueError, TypeError):
                continue
            if mny >= MNY_MIN and dte > 0 and 1 <= s <= 20 and vol > 0:
                raw.append((r["sym"], r["window"], s, vol,
                            float(r["close"]), r["contract"], r["expiry"], dte))
    # nearest N_EXPIRY expiries per name/window/session
    seen = defaultdict(set)
    for sym, win, s, _, _, _, exp, dte in raw:
        seen[(sym, win, s)].add((dte, exp))
    keep = {k: {e for _, e in sorted(v)[:N_EXPIRY]} for k, v in seen.items()}
    return [(sym, win, s, vol, close, con)
            for sym, win, s, vol, close, con, exp, dte in raw
            if exp in keep[(sym, win, s)]]


def main():
    rows = load()
    daily = defaultdict(lambda: defaultdict(float))
    for sym, win, s, vol, close, con in rows:
        daily[(sym, win)][s] += vol
    syms = sorted({k[0] for k in daily})
    both = [s for s in syms if (s, "pre") in daily and (s, "ctrl") in daily]
    print(f"short-dated OTM calls only: moneyness >= {MNY_MIN}, "
          f"nearest {N_EXPIRY} expiries listed each session")
    print(f"{len(rows):,} rows, {len(both)} names with both windows\n")

    # per-name: where the biggest day falls, and how concentrated
    print(f"  {'sym':<7}{'PRE peak day':>13}{'share on it':>13}"
          f"{'CTRL peak day':>15}{'share':>8}{'spikier?':>10}")
    print("  " + "-" * 68)
    stats = []
    for s in both:
        p, c = daily[(s, "pre")], daily[(s, "ctrl")]
        tp, tc = sum(p.values()), sum(c.values())
        if tp <= 0 or tc <= 0:
            continue
        pk_p = max(p, key=p.get); pk_c = max(c, key=c.get)
        shp, shc = p[pk_p] / tp, c[pk_c] / tc
        stats.append((s, pk_p, shp, pk_c, shc))
    stats.sort(key=lambda t: -t[2])
    for s, pp, shp, pc, shc in stats[:22]:
        print(f"  {s:<7}{pp:>13}{shp:>12.0%}{pc:>15}{shc:>8.0%}"
              f"{'yes' if shp > shc else '':>10}")

    if stats:
        shp = [t[2] for t in stats]; shc = [t[4] for t in stats]
        up = sum(1 for a, b in zip(shp, shc) if a > b)
        print(f"\n  CONCENTRATION - share of the window's volume on its single biggest day")
        print(f"    pre   median {statistics.median(shp):.0%}")
        print(f"    ctrl  median {statistics.median(shc):.0%}")
        print(f"    pre spikier in {up} of {len(stats)} names "
              f"({len(stats)//2} is chance)")

        print(f"\n  WHERE the peak day falls (sessions before the announcement)")
        for lab, d in (("pre ", [t[1] for t in stats]), ("ctrl", [t[3] for t in stats])):
            buckets = {"1-5": 0, "6-10": 0, "11-15": 0, "16-20": 0}
            for x in d:
                k = "1-5" if x <= 5 else "6-10" if x <= 10 else "11-15" if x <= 15 else "16-20"
                buckets[k] += 1
            tot = len(d)
            print(f"    {lab}  " + "   ".join(
                f"{k}: {v/tot:.0%}" for k, v in buckets.items()))
        print("\n  If the pre peaks cluster near day 1-5 and controls do not,")
        print("  the action concentrates as the announcement approaches.")


if __name__ == "__main__":
    main()
