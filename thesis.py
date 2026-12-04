"""THE THESIS, and nothing else.

  "Before an acquisition, near-money call open interest rises by a large
   multiple off a small base while the stock does nothing."

Three parts, each measured separately so each can fail on its own:

  MULTIPLE    open interest at the end of the window over open interest at the
              start, PER CONTRACT. Band totals are useless here: WEAV's band OI
              went 1,020 -> 16 -> 1,005, which is an expiry rolling off, not a
              position being opened and closed.
  SMALL BASE  the thesis says the multiple matters and the absolute size does
              not. If true the effect must be stronger where starting OI is
              small, so base OI is recorded and the test is split on it.
  STOCK FLAT  if the accumulation happens without moving the underlying, then
              restricting to names whose stock barely moved should STRENGTHEN
              the result. If it weakens it, the OI build is just following price
              and the thesis is wrong.

Contract selection: calls whose strike is 0-15% above the spot at the START of
the window, on an expiry that is still alive at the event. A contract that
expires before the announcement cannot be the vehicle.

Each name votes once, paired against its own control window.

Usage:  python3.12 study/spoor/thesis.py [panel.csv]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv
import json
import math
import pathlib
import statistics
import sys
from collections import defaultdict

H = pathlib.Path(SPOOR_HOME)
PANEL = H / (sys.argv[1] if len(sys.argv) > 1 else "panel_v2.csv")
LO, HI = 1.00, 1.15
MIN_ROWS = 2


def load():
    by = defaultdict(lambda: defaultdict(dict))   # (sym,win) -> contract -> sess -> row
    spot = defaultdict(dict)
    with PANEL.open() as f:
        for r in csv.DictReader(f):
            s = int(r["sessions_before"])
            by[(r["sym"], r["window"])][r["contract"]][s] = r
            spot[(r["sym"], r["window"])][s] = float(r["spot"])
    return by, spot


def per_window(contracts, spots):
    """Fixed contract set, summed open interest, smoothed ratio.

    Three fixes over the first version, all of which mattered:

    1. SMOOTHING. base OI of exactly 0 is common - a contract's first observed
       row often reports 0 - and oi_end / max(base,1) then just returns oi_end.
       That turned the metric into "which contract ended with the most OI" and
       produced 10,373x on a control window. (end + K) / (base + K) is defined
       everywhere and cannot be gamed by a zero.
    2. NO ARGMAX. Picking the single most extreme contract maximises noise.
       Sum the whole fixed set instead.
    3. FIXED SET. Strikes are chosen once, by the spot at the START of the
       window, and the expiry must still be alive at the event. That is what
       stops a rolling expiry from faking a build, which is what WEAV's
       1,020 -> 16 -> 1,005 actually was.
    """
    K = 10.0
    ref = spots.get(20) or spots.get(19) or spots.get(18)
    end_px = spots.get(1) or spots.get(2)
    if not ref or not end_px:
        return None
    start_sum = end_sum = 0.0
    n = 0
    for con, days in contracts.items():
        live = {s: r for s, r in days.items() if 1 <= s <= 20}
        if len(live) < MIN_ROWS:
            continue
        early, late = live[max(live)], live[min(live)]
        if not (LO <= float(early["strike"]) / ref < HI):
            continue
        if int(days[min(days)]["dte"]) <= 0:      # expired before the event
            continue
        start_sum += float(early["open_interest"] or 0)
        end_sum += float(late["open_interest"] or 0)
        n += 1
    if n == 0:
        return None
    return dict(mult=(end_sum + K) / (start_sum + K), base=start_sum,
                end=end_sum, con=f"{n} contracts",
                move=abs(end_px / ref - 1), n=n, med=0.0)


def oi_path(contracts, spots, lo=LO, hi=HI):
    """Summed open interest per session, 20 -> 0, over the fixed contract set.

    Open interest is a STOCK, not a flow. A contract reports OI only on a day it
    trades, so each contract's last known OI is CARRIED FORWARD across its quiet
    sessions before summing. Without that the path moves with which contracts
    happened to print rather than with anybody's position - the same "absence of
    a candle is not a zero" trap that has now bitten this project four times.

    Session 0 is the announcement day. It is shown because the user asked for
    20 -> 0, but it contains the news and is never part of a signal.
    """
    ref = spots.get(20) or spots.get(19) or spots.get(18)
    if not ref:
        return None
    keep = {}
    for con, days in contracts.items():
        live = {s: r for s, r in days.items() if 0 <= s <= 20}
        if len(live) < MIN_ROWS:
            continue
        early = live[max(live)]
        if not (lo <= float(early["strike"]) / ref < hi):
            continue
        if int(days[min(days)]["dte"]) <= 0:
            continue
        keep[con] = live
    if not keep:
        return None
    # DENOMINATOR FIX. The first version divided by whatever had a row at
    # session 20, so a contract that had not traded yet contributed 0 to the
    # start and its full OI later - CZR read 190x off a near-zero base, and the
    # median path was then set by whichever names had the smallest session-20
    # base rather than by anyone's accumulation.
    #
    # Open interest exists whether or not the contract trades. So each contract
    # is BACK-FILLED with its earliest observed OI for sessions before it first
    # printed, and forward-filled after. The base is then the sum of those
    # earliest values, which makes the path start at exactly 1.00 and matches
    # how `base` is measured in Parts 1 and 2.
    tot = {}
    for s in range(20, -1, -1):
        acc = 0.0
        for con, live in keep.items():
            prior = [k for k in live if k >= s]
            k = min(prior) if prior else max(live)
            acc += float(live[k]["open_interest"] or 0)
        tot[s] = acc
    return tot


def sgn(up, n):
    if not n:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, k)
                            for k in range(min(up, n - up) + 1)) / 2 ** n)


def main():
    by, spot = load()
    res = {}
    for key, cons in by.items():
        v = per_window(cons, spot[key])
        if v:
            res[key] = v
    syms = sorted({s for s, w in res if (s, "pre") in res and (s, "ctrl") in res})
    print(f"{PANEL.name}: {len({s for s,_ in res})} windows parsed, "
          f"{len(syms)} names with BOTH windows\n")

    print(f"  {'sym':<7}{'PRE mult':>10}{'base':>8}{'stock':>8}"
          f"{'CTRL mult':>11}{'base':>8}{'  contract'}")
    print("  " + "-" * 72)
    for s in sorted(syms, key=lambda x: -res[(x, "pre")]["mult"]):
        p, c = res[(s, "pre")], res[(s, "ctrl")]
        print(f"  {s:<7}{p['mult']:>9.1f}x{p['base']:>8,.0f}{p['move']:>7.0%}"
              f"{c['mult']:>10.1f}x{c['base']:>8,.0f}  {p['con']}")

    pre = [res[(s, "pre")]["mult"] for s in syms]
    ctl = [res[(s, "ctrl")]["mult"] for s in syms]
    up = sum(1 for a, b in zip(pre, ctl) if a > b)
    print(f"\n  PART 1 - MULTIPLE")
    print(f"    pre median {statistics.median(pre):.2f}x   "
          f"ctrl median {statistics.median(ctl):.2f}x")
    print(f"    pre > ctrl in {up}/{len(syms)}   p={sgn(up, len(syms)):.4f}")

    print(f"\n  PART 2 - SMALL BASE  (split on the pre window's base OI)")
    med_base = statistics.median(res[(s, "pre")]["base"] for s in syms)
    for lab, pick in (("base <= median", lambda s: res[(s, "pre")]["base"] <= med_base),
                      ("base >  median", lambda s: res[(s, "pre")]["base"] > med_base)):
        g = [s for s in syms if pick(s)]
        if len(g) < 4:
            continue
        a = [res[(s, "pre")]["mult"] for s in g]
        b = [res[(s, "ctrl")]["mult"] for s in g]
        u = sum(1 for x, y in zip(a, b) if x > y)
        print(f"    {lab:<16}n={len(g):<4}pre {statistics.median(a):>6.2f}x  "
              f"ctrl {statistics.median(b):>6.2f}x  {u}/{len(g)}  "
              f"p={sgn(u, len(g)):.4f}")

    print(f"\n  PART 3 - STOCK FLAT  (split on |stock move| over the window)")
    for lab, pick in (("move <= 5%", lambda s: res[(s, "pre")]["move"] <= 0.05),
                      ("move  > 5%", lambda s: res[(s, "pre")]["move"] > 0.05)):
        g = [s for s in syms if pick(s)]
        if len(g) < 4:
            continue
        a = [res[(s, "pre")]["mult"] for s in g]
        b = [res[(s, "ctrl")]["mult"] for s in g]
        u = sum(1 for x, y in zip(a, b) if x > y)
        print(f"    {lab:<16}n={len(g):<4}pre {statistics.median(a):>6.2f}x  "
              f"ctrl {statistics.median(b):>6.2f}x  {u}/{len(g)}  "
              f"p={sgn(u, len(g)):.4f}")
    print("\n  Part 3 is the discriminating one. If the effect is BIGGER when")
    print("  the stock did nothing, the OI build is not following price.")

    print(f"\n  DYNAMICS - summed open interest by session, each name indexed to")
    print(f"  its own session-20 level. OI carried forward across quiet days.")
    paths = {}
    for key in list(by):
        t = oi_path(by[key], spot[key])
        if t and t.get(20, 0) > 0:
            paths[key] = {s: v / t[20] for s, v in t.items()}
    hdr = "".join(f"{s:>6}" for s in range(10, -1, -1))
    print(f"\n  {'sym':<7}{hdr}")
    print("  " + "-" * (7 + 11 * 6))
    shown = [s for s in syms if (s, "pre") in paths]
    for s in sorted(shown, key=lambda x: -paths[(x, "pre")].get(1, 0))[:25]:
        row = "".join(f"{paths[(s,'pre')].get(k, 0):>6.2f}" for k in range(10, -1, -1))
        print(f"  {s:<7}{row}")
    print()
    for lab, w in (("pre ", "pre"), ("ctrl", "ctrl")):
        g = [paths[(s, w)] for s in syms if (s, w) in paths]
        if not g:
            continue
        row = "".join(
            f"{statistics.median([x.get(k, 0) for x in g]):>6.2f}"
            for k in range(10, -1, -1))
        print(f"  {lab:<7}{row}   median of {len(g)} names")
    print("\n  1.00 means open interest unchanged from session 20. A rising path")
    print("  in 'pre' that is flat in 'ctrl' is the thesis; two similar paths")
    print("  are not.")


if __name__ == "__main__":
    main()
