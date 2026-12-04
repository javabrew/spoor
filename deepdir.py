"""Deep-OTM OUTRIGHT put buying as a DIRECTIONAL signal, high-IV universe.

The sign is determined, not inferred: nobody sells a 20% OTM put for pennies,
so volume there is customer buying. The one exception is the spread short leg -
buy the 10% put, sell the 20% to cheapen - and that is screenable, because a
spread leaves comparable volume at two strikes in the same session and expiry.

Run here on the HIGH-IV panel because that is the only place deep OTM actually
trades. In low-IV mid-caps 95% of put premium sits within 10% of spot and
beyond 15% there is nothing to read; in the high-IV panel 18% of put premium is
beyond 15% OTM.

    DEEP      strike <= (1 - pct) x spot AT THE TIME of the bar
    OUTRIGHT  no nearer-strike put, same session and expiry, with volume
              within SPREADTOL of it
    SIGNAL    deep outright put premium, scaled by the case's own total OTM
              premium so a big name does not outscore a small one
    CALL      high signal -> predict DOWN

Scored against the majority-class baseline, in sample and out of sample.

Usage:  python3.12 study/spoor/deepdir.py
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


def load(path):
    ev = defaultdict(lambda: {"legs": defaultdict(list), "eq": ([], []),
                              "pre": "", "gap": 0.0})
    for r in csv.DictReader(open(path)):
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
            v = float(r["volume"] or 0); k = float(r["strike"])
        except (TypeError, ValueError):
            continue
        if v <= 0 or r["date"] > e["pre"]:
            continue
        e["legs"][(r["date"], r["expiry"])].append((ts, r["side"], k, v, c))
    for e in ev.values():
        z = sorted(zip(*e["eq"])) if e["eq"][0] else []
        e["eq"] = ([a for a, _ in z], [b for _, b in z])
    return ev


def spot_at(e, ts):
    t, c = e["eq"]
    if not t:
        return None
    i = bisect.bisect_right(t, ts) - 1
    if i < 0 or (ts - t[i]).total_seconds() > 3 * 3600:
        return None
    return c[i]


def signal(e, pct, tol):
    deep = tot = 0.0
    for (d, exp), legs in e["legs"].items():
        # collapse to strike level for this session+expiry
        byk = defaultdict(float); px = {}
        for ts, sd, k, v, c in legs:
            sp = spot_at(e, ts)
            if sp is None:
                continue
            m = (sp - k) / sp if sd == "P" else (k - sp) / sp
            if m <= 0:
                continue
            tot += v * c * 100
            if sd != "P":
                continue
            byk[(k, m)] += v
            px[(k, m)] = c
        ds = [(k, m, v) for (k, m), v in byk.items() if m >= pct]
        nr = [(k, m, v) for (k, m), v in byk.items() if m < pct]
        for k, m, v in ds:
            if any(min(v, nv) / max(v, nv) >= tol for _, _, nv in nr):
                continue            # spread short leg
            deep += v * px[(k, m)] * 100
    return (deep / tot) if tot > 0 else None


def score(ev, lbl, pct, tol):
    rows = []
    for key, e in ev.items():
        s = signal(e, pct, tol)
        if s is None:
            continue
        rows.append((key[0], e["gap"], s))
    if len(rows) < 10:
        return None
    rows.sort(key=lambda z: -z[2])
    n = len(rows); ndn = sum(1 for _, g, _ in rows if g < 0)
    triv = max(ndn, n - ndn)
    # the rule: top half by signal -> DOWN, bottom half -> UP
    half = n // 2
    hit = sum(1 for _, g, _ in rows[:half] if g < 0) + \
          sum(1 for _, g, _ in rows[half:] if g > 0)
    # and precision at the very top, which is the objective
    p5 = sum(1 for _, g, _ in rows[:5] if g < 0)
    p8 = sum(1 for _, g, _ in rows[:8] if g < 0)
    return dict(n=n, ndn=ndn, hit=hit, triv=triv, p5=p5, p8=p8,
                base=ndn / n)


print("  Deep OTM OUTRIGHT put premium -> predict DOWN.  High-IV universe.\n")
for src, lbl in (("panel_earn5.csv", "TRAINING 5m"),
                 ("panel_oos1h.csv", "OUT-OF-SAMPLE 1h")):
    ev = load(H / src)
    print(f"  === {lbl} ===")
    print(f"  {'deep':<7}{'tol':>5}{'n':>5}{'down':>6}{'hit':>8}{'trivial':>9}"
          f"{'edge':>7}{'top5 down':>11}{'top8 down':>11}")
    for pct in (0.10, 0.15, 0.20):
        for tol in (0.8,):
            r = score(ev, lbl, pct, tol)
            if not r:
                print(f"  {pct:<7.0%}{tol:>5.1f}   thin"); continue
            print(f"  {pct:<7.0%}{tol:>5.1f}{r['n']:>5}{r['ndn']:>6}"
                  f"{100*r['hit']/r['n']:>7.0f}%{100*r['triv']/r['n']:>8.0f}%"
                  f"{100*(r['hit']-r['triv'])/r['n']:>+6.0f}"
                  f"{r['p5']:>8}/5  {r['p8']:>8}/8")
    print()
