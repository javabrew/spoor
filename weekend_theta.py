"""What does holding an OTM call over a weekend actually cost?

The trade on the table: buy Friday's close, exit Monday's close if no deal.
It captures the 1.74x Monday announcement hazard for one session of risk.
Whether it is worth doing depends entirely on the weekend's price:

  3 calendar days of decay  -> 1.74 hazard units for 3 days of theta = 0.58x
  1 session of decay        -> 1.74 units for 1 day of theta        = 1.74x

Market makers mark part of weekend decay into Friday's close, so the truth is
somewhere between.  This measures it.

METHOD.  Option price moves are dominated by the underlying, not by theta, so
only session pairs where the stock barely moved are used - on those, the price
change is close to pure decay.  Both sessions must have real volume, because a
DXFeed candle close is a LAST TRADE, and a stale close shows zero decay whether
or not any occurred.  That bias inflates Friday->Monday if Friday prints early
and Monday prints late, so the volume floor matters more than usual here.

Usage:  python3.12 study/spoor/weekend_theta.py
"""
import csv
import pathlib
import statistics as st
from collections import defaultdict
from datetime import date

H = pathlib.Path(__file__).parent
FLAT = 0.004          # |spot move| below this = "the stock did not move"
VOL_MIN = 10          # contracts, both sessions, so the close is a real trade
MNY_LO, MNY_HI = 0.95, 1.35
DTE_LO, DTE_HI = 20, 60
WD = ["Mon", "Tue", "Wed", "Thu", "Fri"]
iso = lambda s: date(*map(int, s.split("-")))


def paths(fn, window=None):
    """contract -> {date: (close, volume, spot, dte)}"""
    out = defaultdict(dict)
    p = H / fn
    if not p.exists():
        return out
    with p.open() as f:
        for r in csv.DictReader(f):
            if window and r.get("window") != window:
                continue
            try:
                m = float(r["moneyness"]); d = int(r["dte"])
                px = float(r["close"] or 0); v = float(r["volume"] or 0)
                sp = float(r["spot"] or 0)
            except (TypeError, ValueError):
                continue
            if not (MNY_LO <= m <= MNY_HI) or not (DTE_LO <= d <= DTE_HI):
                continue
            if px <= 0.05 or sp <= 0:
                continue
            out[(r["sym"], r["contract"])][r["date"]] = (px, v, sp, d)
    return out


def measure(src, label):
    """Median option return on flat-stock session pairs, by weekday transition."""
    by = defaultdict(list)
    for key, ser in src.items():
        ds = sorted(ser)
        for a, b in zip(ds, ds[1:]):
            pa, va, sa, da = ser[a]
            pb, vb, sb, db = ser[b]
            gap = (iso(b) - iso(a)).days
            if db >= da or gap > 4:           # must be the next session
                continue
            if va < VOL_MIN or vb < VOL_MIN:
                continue
            if sa <= 0 or abs(sb / sa - 1) > FLAT:
                continue
            wa, wb = iso(a).weekday(), iso(b).weekday()
            if wa > 4 or wb > 4:
                continue
            by[(wa, wb)].append((pb / pa - 1, gap, db))
    print(f"\n{label}")
    print(f"  stock flat within {FLAT:.1%}, volume >= {VOL_MIN} both sessions, "
          f"moneyness {MNY_LO}-{MNY_HI}, DTE {DTE_LO}-{DTE_HI}")
    print(f"  {'transition':<14}{'n':>7}{'cal days':>10}{'median ret':>13}"
          f"{'mean ret':>11}{'per cal day':>13}")
    print("  " + "-" * 68)
    rows = []
    for (wa, wb), v in sorted(by.items(), key=lambda kv: kv[0]):
        if len(v) < 20:
            continue
        rets = [x[0] for x in v]
        g = st.median([x[1] for x in v])
        med = st.median(rets)
        rows.append((f"{WD[wa]}->{WD[wb]}", len(v), g, med, st.mean(rets)))
    for lab, n, g, med, mean in rows:
        print(f"  {lab:<14}{n:>7}{g:>10.0f}{med:>12.2%}{mean:>11.2%}"
              f"{med/g:>12.2%}")
    wknd = [r for r in rows if r[0] == "Fri->Mon"]
    week = [r for r in rows if r[0] != "Fri->Mon"]
    if wknd and week:
        w = wknd[0][3]
        wk = st.median([r[3] for r in week])
        print("  " + "-" * 68)
        print(f"  weekend median decay   {w:>8.2%}   (n={wknd[0][1]})")
        print(f"  weekday median decay   {wk:>8.2%}")
        if wk < 0:
            mult = w / wk
            print(f"  weekend costs {mult:.2f} weekday sessions of theta")
            print(f"  -> hazard per unit theta: Monday 1.74 / {mult:.2f} "
                  f"= {1.74/mult:.2f}x the average session")
        return w, wk
    return None, None


def main():
    # live_panel is the cleanest source: 874 names, no event contamination
    a = paths("live_panel.csv")
    print(f"live_panel.csv  {len(a):,} contract paths in range")
    measure(a, "A. LIVE PANEL (874-name universe, 30 sessions, no events)")
    # control windows of the M&A panel as an independent check
    b = paths("panel_full.csv", window="ctrl")
    print(f"\npanel_full.csv ctrl  {len(b):,} contract paths in range")
    measure(b, "B. M&A PANEL, CONTROL WINDOWS ONLY (independent check)")


if __name__ == "__main__":
    main()
