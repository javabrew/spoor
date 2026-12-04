"""How long should the hold be? The cost of time against the chances it buys.

A deal, if it comes, lands on some unknown session in the window.  Holding N
sessions buys N chances and costs N sessions of theta.  Theta is superlinear in
N - decay accelerates as expiry approaches - so cost and chances do not scale
together, and there is a best N.

For each hold length:
  LOSS       measured unconditional mean return, no-deal names (live_panel)
  BREAKEVEN  loss / (payoff - (1 - loss))
  HAVE       N sessions x the 1-in-6,250 per-session base rate
  LR NEEDED  breakeven / have   <- the signal strength the structure demands

The weekend rental is shown alongside, counted as 1.74 sessions of hazard for
one session of calendar exposure.

Usage:  python3.12 study/spoor/hold_curve.py
"""
import csv
import pathlib
import statistics as st
from collections import defaultdict
from datetime import date

H = pathlib.Path(__file__).parent
MNY_LO, MNY_HI, PX_MAX, PX_MIN = 1.00, 1.30, 2.00, 0.10
DTE_MIN, PAYOFF, PER = 21, 12.0, 1 / 6250.0
iso = lambda s: date(*map(int, s.split("-")))


def load():
    out = defaultdict(dict)
    with (H / "live_panel.csv").open() as f:
        for r in csv.DictReader(f):
            try:
                m = float(r["moneyness"]); d = int(r["dte"])
                px = float(r["close"] or 0); v = float(r["volume"] or 0)
            except (TypeError, ValueError):
                continue
            if not (MNY_LO <= m < MNY_HI) or d < DTE_MIN:
                continue
            if not (PX_MIN <= px <= PX_MAX):
                continue
            out[(r["sym"], r["contract"])][r["date"]] = (px, v)
    return out


def fwd(src, n, vol_min=10):
    rets = []
    for ser in src.values():
        ds = sorted(ser)
        for i, a in enumerate(ds):
            if i + n >= len(ds):
                continue
            b = ds[i + n]
            if (iso(b) - iso(a)).days > n + 6:
                continue
            pa, va = ser[a]; pb, vb = ser[b]
            if va < vol_min or vb < vol_min:
                continue
            rets.append(pb / pa - 1)
    return rets


def weekend(src, vol_min=10):
    rets = []
    for ser in src.values():
        ds = sorted(ser)
        for a, b in zip(ds, ds[1:]):
            if iso(a).weekday() != 4 or (iso(b) - iso(a)).days != 3:
                continue
            pa, va = ser[a]; pb, vb = ser[b]
            if va < vol_min or vb < vol_min:
                continue
            rets.append(pb / pa - 1)
    return rets


def main():
    src = load()
    print(f"live_panel.csv  {len(src):,} contract paths, no deals in any of them")
    print(f"moneyness {MNY_LO}-{MNY_HI}, <= ${PX_MAX}, DTE >= {DTE_MIN}\n")
    print(f"  {'hold':<18}{'n':>7}{'mean ret':>11}{'breakeven':>12}"
          f"{'have':>13}{'LR needed':>12}{'cost/chance':>13}")
    print("  " + "-" * 86)
    rows = []
    for n in (1, 2, 3, 4, 5, 7, 10, 13):
        r = fwd(src, n)
        if len(r) < 50:
            continue
        m = st.mean(r); loss = -m
        if loss <= 0:
            print(f"  {str(n)+'-session':<18}{len(r):>7}{m:>10.2%}"
                  f"   positive mean - no breakeven")
            continue
        be = loss / (PAYOFF - (1 - loss))
        have = PER * n
        rows.append((f"{n}-session", n, len(r), m, be, have, be / have, loss / n))
    wk = weekend(src)
    if len(wk) >= 50:
        m = st.mean(wk); loss = -m
        be = loss / (PAYOFF - (1 - loss))
        have = PER * 1.74
        rows.append(("weekend rental", 1.74, len(wk), m, be, have, be / have,
                     loss / 1.74))
    rows.sort(key=lambda r: r[6])
    for lab, n, cnt, m, be, have, need, cpc in rows:
        print(f"  {lab:<18}{cnt:>7}{m:>10.2%}{'1 in '+format(1/be,'.0f'):>12}"
              f"{'1 in '+format(1/have,',.0f'):>13}{need:>11.1f}x{cpc:>12.2%}")
    print("\n  LR needed = how strong the signal must be for that hold to break even.")
    print("  cost/chance = theta paid per session of announcement hazard bought.")
    best = min(rows, key=lambda r: r[6])
    print(f"\n  cheapest structure: {best[0]} - needs LR {best[6]:.1f}")
    print(f"  best LR measured anywhere in this project: 2.4 (best of 11 cells)")
    print(f"  measured all-day LR: 1.0")


if __name__ == "__main__":
    main()
