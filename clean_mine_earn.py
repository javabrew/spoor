"""Clean the panel, then mine it PAIRED - each name is its own control.

The user's instruction after watching Claude run off into lift curves and base
rates: "once you collected the data, clean it meaningfully and run some kind of
data mining to come up with a pattern. That is the only step."

CLEANING, and why each rule exists:

  both windows only      90 of 92 names have a pre AND a control window.
                         A name with only one is not comparable to anything.
  >= 8 active sessions   26 windows have fewer than 8 of the 20 sessions with
                         any trading at all. Statistics on 3 days are noise.
  moneyness 0.5-3.0      22 rows outside that are bad strikes or bad spots.
  PAIRED, not pooled     the top 5 names are 23% of all rows and ROKU alone is
                         2,156. Pooling rows makes every statistic a popularity
                         contest, which is exactly why ROKU drove every result
                         until it was removed by hand. Each name contributes ONE
                         comparison, so a heavily traded name counts the same as
                         a quiet one.

NOTE ON ABSENT ROWS: DXFeed emits no candle on a day a contract did not trade,
so there are zero rows with volume 0. Absence means "no trade", not "zero" -
counts of active days are therefore meaningful, and any per-day average must be
taken over sessions that exist, not over 20.

MINING: for each feature, compare the name's pre window against its own control
window. Report how often pre is higher, with a sign test. No thresholds, no
model - just which features move, in which direction, and how consistently.

Usage:  python3.12 study/spoor/clean_mine.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv
import math
import pathlib
import statistics
from collections import defaultdict

PANEL = pathlib.Path(_os.path.join(SPOOR_HOME, "panel_earn.csv"))
MIN_SESSIONS = 8


def load():
    rows = []
    with PANEL.open() as f:
        for r in csv.DictReader(f):
            for k in ("close", "volume", "open_interest", "spot", "moneyness",
                      "strike", "gap"):
                r[k] = float(r[k]) if r[k] not in ("", None) else 0.0
            r["sessions_before"] = int(r["sessions_before"])
            r["dte"] = int(r["dte"])
            rows.append(r)
    return rows


def clean(rows):
    rows = [r for r in rows if 1 <= r["sessions_before"] <= 20
            and 0.5 < r["moneyness"] < 3.0 and r["close"] > 0]
    sess = defaultdict(set)
    for r in rows:
        sess[(r["sym"], r["window"])].add(r["sessions_before"])
    ok = {k for k, v in sess.items() if len(v) >= MIN_SESSIONS}
    have = defaultdict(set)
    for sym, win in ok:
        have[sym].add(win)
    both = {s for s, w in have.items() if {"pre", "ctrl"} <= w}
    return [r for r in rows if r["sym"] in both
            and (r["sym"], r["window"]) in ok], both


def features(rs):
    """One dict of features for one (name, window)."""
    tot = sum(r["volume"] for r in rs)
    by_day, by_con = defaultdict(float), defaultdict(float)
    for r in rs:
        by_day[r["sessions_before"]] += r["volume"]
        by_con[r["contract"]] += r["volume"]
    dvals = list(by_day.values())
    vw = lambda f: sum(r["volume"] * f(r) for r in rs) / tot if tot else 0.0
    share = lambda p: (sum(r["volume"] for r in rs if p(r)) / tot) if tot else 0.0
    late = sum(by_day[d] for d in by_day if d <= 5)
    early = sum(by_day[d] for d in by_day if d > 5)
    nl = len([d for d in by_day if d <= 5]) or 1
    ne = len([d for d in by_day if d > 5]) or 1
    oi = defaultdict(dict)
    for r in rs:
        oi[r["contract"]][r["sessions_before"]] = r["open_interest"]
    builds = []
    for c, d in oi.items():
        if len(d) >= 2:
            a, b = max(d), min(d)
            if d[a] > 0:
                builds.append(d[b] / d[a])
    return {
        "vol_total": tot,
        "vol_per_day": tot / max(len(by_day), 1),
        "vol_peak_day": max(dvals) if dvals else 0.0,
        "peak_over_median": (max(dvals) / statistics.median(dvals)) if dvals else 0.0,
        "accel_late_vs_early": (late / nl) / ((early / ne) or 1),
        "n_contracts": len(by_con),
        "n_active_days": len(by_day),
        "vol_per_contract": tot / max(len(by_con), 1),
        "oi_build": statistics.median(builds) if builds else 1.0,
        "mny_vw": vw(lambda r: r["moneyness"]),
        "share_itm": share(lambda r: r["moneyness"] < 1.0),
        "share_atm": share(lambda r: 1.0 <= r["moneyness"] < 1.10),
        "share_otm20": share(lambda r: r["moneyness"] >= 1.20),
        "dte_vw": vw(lambda r: r["dte"]),
        "price_vw": vw(lambda r: r["close"]),
        "share_cheap": share(lambda r: r["close"] <= 1.00),
        "notional": sum(r["volume"] * r["close"] * 100 for r in rs),
    }


def sign_test(n_up, n):
    """Two-sided p for n_up successes in n fair coin flips."""
    if n == 0:
        return 1.0
    c = lambda k: math.comb(n, k)
    tail = sum(c(k) for k in range(min(n_up, n - n_up) + 1))
    return min(1.0, 2 * tail / 2 ** n)


def main():
    rows, names = clean(load())
    groups = defaultdict(list)
    for r in rows:
        groups[(r["sym"], r["window"])].append(r)
    feats = {k: features(v) for k, v in groups.items()}
    syms = sorted({k[0] for k in feats})
    print(f"CLEANED: {len(rows):,} rows, {len(syms)} names with both windows "
          f"and >= {MIN_SESSIONS} active sessions\n")

    keys = list(next(iter(feats.values())).keys())
    print(f"  {'feature':<22}{'pre>ctrl':>10}{'median pre':>13}"
          f"{'median ctrl':>13}{'ratio':>8}{'p':>9}")
    print("  " + "-" * 76)
    out = []
    for k in keys:
        pre, ctl, up = [], [], 0
        for s in syms:
            a, b = feats.get((s, "pre")), feats.get((s, "ctrl"))
            if not a or not b:
                continue
            pre.append(a[k]); ctl.append(b[k])
            if a[k] > b[k]:
                up += 1
        n = len(pre)
        mp, mc = statistics.median(pre), statistics.median(ctl)
        p = sign_test(up, n)
        out.append((p, k, up, n, mp, mc))
    out.sort()
    for p, k, up, n, mp, mc in out:
        star = "  <-- " if p < 0.05 else ""
        ratio = mp / mc if mc else float("nan")
        print(f"  {k:<22}{up:>5}/{n:<4}{mp:>13,.2f}{mc:>13,.2f}"
              f"{ratio:>8.2f}{p:>9.3f}{star}")
    print(f"\n  'pre>ctrl' counts names where the PRE window is higher.")
    print(f"  {len(syms)//2} of {len(syms)} is chance. p is a two-sided sign test.")
    print("  Each name counts once, so no single heavily-traded name can carry a row.")


if __name__ == "__main__":
    main()
