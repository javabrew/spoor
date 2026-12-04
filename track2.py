"""Dynamics 20 -> 1 on a FROZEN set of contracts. 0-15% out.

The bug in track.py: the band was re-evaluated every session. A contract 60 days
out at session 20 does not pass "DTE <= 45", but the same contract passes at
session 1. So the set GREW through the window and the open-interest "build" was
measuring new members joining, not anyone accumulating. ACVA read 322x on an OI
that went 32 -> 10,314. Nonsense.

FIX, and it is the only honest way to measure a build:
  - pick the first expiry that falls AFTER the event date, so the contract spans
    the whole window and is still alive when the news lands
  - fix the strike set ONCE, using the spot at session 20, moneyness 1.00-1.15
  - follow exactly those contracts across all 20 sessions

Now OI at session 1 against OI at session 20 is the same contracts, and a rise
means somebody built a position.

Usage:  python3.12 study/spoor/track2.py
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
LO, HI = 1.00, 1.15
GLYPH = " .:-=+*#"


def frozen(win):
    rows = defaultdict(list)
    spot, ev = defaultdict(dict), {}
    for r in csv.DictReader(P.open()):
        if r["window"] != win:
            continue
        s = int(r["sessions_before"])
        rows[r["sym"]].append(r)
        spot[r["sym"]][s] = float(r["spot"])
        ev[r["sym"]] = r["event_date"]

    out = {}
    for sym, rs in rows.items():
        ref = spot[sym].get(20) or spot[sym].get(19) or spot[sym].get(18)
        if not ref:
            continue
        # first expiry alive at the event: smallest dte seen at session 1 that
        # is still positive, i.e. the contract had not expired before the news
        at1 = [r for r in rs if int(r["sessions_before"]) in (1, 2, 3)
               and int(r["dte"]) > 0]
        if not at1:
            continue
        exp = min(at1, key=lambda r: int(r["dte"]))["expiry"]
        keep = {r["contract"] for r in rs if r["expiry"] == exp
                and LO <= float(r["strike"]) / ref < HI}
        if not keep:
            continue
        v, o = defaultdict(float), defaultdict(float)
        for r in rs:
            if r["contract"] not in keep:
                continue
            s = int(r["sessions_before"])
            if 1 <= s <= 20:
                v[s] += float(r["volume"] or 0)
                o[s] = max(o[s], float(r["open_interest"] or 0))
        if len(v) < 4:
            continue
        out[sym] = dict(vol=v, oi=o, exp=exp, n=len(keep), ev=ev[sym], ref=ref)
    return out


def bar(v):
    act = [x for x in v.values() if x > 0]
    if not act:
        return " " * 20
    med = statistics.median(act)
    return "".join(" " if v.get(s, 0) <= 0
                   else GLYPH[min(7, max(1, int(1 + 3 * (v[s] / med))))]
                   for s in range(20, 0, -1))


def build(o):
    a = next((o[s] for s in range(20, 0, -1) if o.get(s)), 0.0)
    b = next((o[s] for s in range(1, 21) if o.get(s)), 0.0)
    return (b / a if a else None), a, b


def late(v):
    """share of the window's volume in the last 5 sessions (1-5)."""
    t = sum(v.values())
    return (sum(v[s] for s in v if s <= 5) / t) if t else None


def main():
    pre, ctl = frozen("pre"), frozen("ctrl")
    rows = []
    for sym, d in pre.items():
        r, a, b = build(d["oi"])
        rows.append((r if r is not None else 0, sym, d, a, b))
    rows.sort(reverse=True)
    print(f"FROZEN CONTRACTS, moneyness {LO}-{HI} at session 20, first expiry "
          f"alive at the event")
    print(f"sessions 20 (left) -> 1 (right); ' ' = the set did not trade\n")
    print(f"  {'sym':<6}{'announced':<12}{'20':<1}{'':<18}{'1':<1}{'  n':>4}"
          f"{'OI@20':>8}{'OI@1':>8}{'build':>8}{'late5':>7}{'  ctrl bld':>11}")
    print("  " + "-" * 90)
    for _, sym, d, a, b in rows[:45]:
        r = b / a if a else None
        c = ctl.get(sym)
        cr = build(c["oi"])[0] if c else None
        lt = late(d["vol"])
        print(f"  {sym:<6}{d['ev']:<12}{bar(d['vol'])}{d['n']:>4}"
              f"{a:>8,.0f}{b:>8,.0f}"
              f"{(f'{r:.2f}x' if r else '-'):>8}"
              f"{(f'{lt:.0%}' if lt is not None else '-'):>7}"
              f"{(f'{cr:.2f}x' if cr else '-'):>11}")

    pb = [build(d["oi"])[0] for d in pre.values() if build(d["oi"])[0]]
    cb = [build(d["oi"])[0] for d in ctl.values() if build(d["oi"])[0]]
    print(f"\n  OI BUILD, same contracts start to end of window")
    print(f"    pre   median {statistics.median(pb):.2f}x  n={len(pb)}")
    print(f"    ctrl  median {statistics.median(cb):.2f}x  n={len(cb)}")
    pr = [(build(pre[s]['oi'])[0], build(ctl[s]['oi'])[0])
          for s in pre if s in ctl
          and build(pre[s]['oi'])[0] and build(ctl[s]['oi'])[0]]
    if pr:
        up = sum(1 for x, y in pr if x > y)
        print(f"    paired: pre > ctrl in {up}/{len(pr)}  "
              f"({len(pr)//2} is chance)")
    pl = [late(d["vol"]) for d in pre.values() if late(d["vol"]) is not None]
    cl = [late(d["vol"]) for d in ctl.values() if late(d["vol"]) is not None]
    print(f"\n  SHARE OF VOLUME IN THE LAST 5 SESSIONS  (25% = flat)")
    print(f"    pre   median {statistics.median(pl):.0%}  n={len(pl)}")
    print(f"    ctrl  median {statistics.median(cl):.0%}  n={len(cl)}")
    pr2 = [(late(pre[s]['vol']), late(ctl[s]['vol'])) for s in pre if s in ctl
           and late(pre[s]['vol']) is not None and late(ctl[s]['vol']) is not None]
    if pr2:
        up = sum(1 for x, y in pr2 if x > y)
        print(f"    paired: pre > ctrl in {up}/{len(pr2)}  "
              f"({len(pr2)//2} is chance)")


if __name__ == "__main__":
    main()
