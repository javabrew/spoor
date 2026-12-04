"""The paired test and the 20-to-0 dynamics, on SHORT-DATED OTM CALLS ONLY.

Why this file exists, and what it changes:

  The validated finding so far was measured on everything collected: deep ITM
  through far OTM, every listed expiry.  It said volume SHIFTS out of the money
  before a takeover while total volume stays flat - ITM share 0.17 -> 0.04,
  OTM-20 share 0.17 -> 0.35.  Half of that is the ITM leg collapsing, and the
  ITM leg is not a contract this strategy would ever buy.

  The user: "short-dated OTM calls should be our focus."  Augustin/Brenner/
  Subrahmanyam found the same on 1,859 takeovers, and our own 5x winners had
  median moneyness 1.24 and 30 DTE.

  So the question here is narrower and harder: INSIDE the short-dated OTM wing,
  with the ITM leg thrown away entirely, is there still a difference between a
  pre-announcement window and the same name's control window?  If the whole
  effect was the ITM collapse, this comes back at chance - and the signal would
  be unusable, because it lives in contracts the trade does not touch.

  Second question, the user's: "20-day aggregate is just one metric, I was
  interested in the dynamics 20 to 0."  So each name's own sequence, not the
  pooled average: does the volume-weighted moneyness WALK outward as the date
  approaches, per name, and does it do so more than in that name's control?

CLEANING carried over unchanged: both windows, >= 8 active sessions, PAIRED.
A name counts once however heavily it trades.

Usage:  python3.12 study/spoor/mine_short.py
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

PANEL = pathlib.Path(_os.path.join(SPOOR_HOME, "panel.csv"))
MNY_MIN, N_EXPIRY, MIN_SESSIONS = 1.05, 2, 8


def load():
    raw = []
    with PANEL.open() as f:
        for r in csv.DictReader(f):
            try:
                mny = float(r["moneyness"]); dte = int(r["dte"])
                vol = float(r["volume"]); s = int(r["sessions_before"])
                close = float(r["close"]); oi = float(r["open_interest"] or 0)
            except (ValueError, TypeError):
                continue
            if mny >= MNY_MIN and dte > 0 and 1 <= s <= 20 and vol > 0 and close > 0:
                raw.append(dict(sym=r["sym"], win=r["window"], s=s, vol=vol,
                                close=close, con=r["contract"], exp=r["expiry"],
                                dte=dte, mny=mny, oi=oi))
    seen = defaultdict(set)
    for r in raw:
        seen[(r["sym"], r["win"], r["s"])].add((r["dte"], r["exp"]))
    keep = {k: {e for _, e in sorted(v)[:N_EXPIRY]} for k, v in seen.items()}
    rows = [r for r in raw if r["exp"] in keep[(r["sym"], r["win"], r["s"])]]
    # both windows, enough active sessions
    sess = defaultdict(set)
    for r in rows:
        sess[(r["sym"], r["win"])].add(r["s"])
    ok = {k for k, v in sess.items() if len(v) >= MIN_SESSIONS}
    have = defaultdict(set)
    for sym, win in ok:
        have[sym].add(win)
    both = {s for s, w in have.items() if {"pre", "ctrl"} <= w}
    return [r for r in rows if r["sym"] in both and (r["sym"], r["win"]) in ok]


def feats(rs):
    tot = sum(r["vol"] for r in rs)
    vw = lambda f: sum(r["vol"] * f(r) for r in rs) / tot if tot else 0.0
    share = lambda p: sum(r["vol"] for r in rs if p(r)) / tot if tot else 0.0
    by_day = defaultdict(float)
    for r in rs:
        by_day[r["s"]] += r["vol"]
    return {
        "mny_vw": vw(lambda r: r["mny"]),
        "share_mny_1.3+": share(lambda r: r["mny"] >= 1.30),
        "share_mny_1.5+": share(lambda r: r["mny"] >= 1.50),
        "dte_vw": vw(lambda r: r["dte"]),
        "price_vw": vw(lambda r: r["close"]),
        "share_cheap_1.00": share(lambda r: r["close"] <= 1.00),
        "share_cheap_0.50": share(lambda r: r["close"] <= 0.50),
        "vol_total": tot,
        "vol_per_active_day": tot / max(len(by_day), 1),
        "n_contracts": len({r["con"] for r in rs}),
        "n_active_days": len(by_day),
        "notional_$": sum(r["vol"] * r["close"] * 100 for r in rs),
        "mny_slope_20to0": slope(rs),
        "vol_slope_20to0": vol_slope(by_day),
    }


def _ols(xs, ys):
    n = len(xs)
    if n < 4:
        return 0.0
    mx, my = sum(xs) / n, sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den if den else 0.0


def slope(rs):
    """Per-session volume-weighted moneyness, regressed on time toward the date.

    x runs 20 -> 1 as sessions_before, so a POSITIVE slope on (-sessions_before)
    means moneyness rises as the announcement approaches: the flow walks out.
    """
    day = defaultdict(lambda: [0.0, 0.0])
    for r in rs:
        d = day[r["s"]]
        d[0] += r["vol"] * r["mny"]; d[1] += r["vol"]
    pts = sorted((s, v[0] / v[1]) for s, v in day.items() if v[1] > 0)
    return _ols([-s for s, _ in pts], [m for _, m in pts])


def vol_slope(by_day):
    """Share-of-window volume per session against time. Positive = ramping in."""
    tot = sum(by_day.values())
    if not tot:
        return 0.0
    pts = sorted(by_day.items())
    return _ols([-s for s, _ in pts], [v / tot for _, v in pts])


def sign_test(up, n):
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(min(up, n - up) + 1))
    return min(1.0, 2 * tail / 2 ** n)


def main():
    rows = load()
    g = defaultdict(list)
    for r in rows:
        g[(r["sym"], r["win"])].append(r)
    F = {k: feats(v) for k, v in g.items()}
    syms = sorted({k[0] for k in F if (k[0], "pre") in F and (k[0], "ctrl") in F})
    print(f"SHORT-DATED OTM CALLS: moneyness >= {MNY_MIN}, nearest {N_EXPIRY} "
          f"expiries, >= {MIN_SESSIONS} active sessions")
    print(f"{len(rows):,} rows, {len(syms)} names paired against their own control\n")

    print(f"  {'feature':<22}{'pre>ctrl':>10}{'median pre':>13}"
          f"{'median ctrl':>13}{'ratio':>8}{'p':>9}")
    print("  " + "-" * 76)
    out = []
    for k in F[(syms[0], "pre")]:
        pre, ctl, up = [], [], 0
        for s in syms:
            a, b = F[(s, "pre")][k], F[(s, "ctrl")][k]
            pre.append(a); ctl.append(b)
            up += a > b
        mp, mc = statistics.median(pre), statistics.median(ctl)
        out.append((sign_test(up, len(pre)), k, up, len(pre), mp, mc))
    out.sort()
    for p, k, up, n, mp, mc in out:
        ratio = mp / mc if mc else float("nan")
        print(f"  {k:<22}{up:>5}/{n:<4}{mp:>13,.3f}{mc:>13,.3f}"
              f"{ratio:>8.2f}{p:>9.3f}{'  <--' if p < 0.05 else ''}")
    print(f"\n  {len(syms)//2} of {len(syms)} is chance. Two-sided sign test.")
    print("  The ITM leg is GONE from this cut - anything here lives in")
    print("  contracts the trade would actually buy.")


if __name__ == "__main__":
    main()
