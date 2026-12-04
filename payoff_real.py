"""What does a winner actually pay? Measured, not assumed.

Every breakeven quoted in this project has used 12x, taken from ONE name
(BRZE). The user's own arithmetic uses 3x and comes out at break-even on a
1-in-20 hit rate. The difference between those two assumptions is the
difference between a business and a waste of time, so it has to be measured.

panel_full.csv carries post-announcement sessions (sessions_before 0 to -5), so
for every verified M&A positive the realised return of the contracts a scan
would have flagged is on disk.

WHAT IS BOUGHT: the tradeable band at session 1 - the last session before the
announcement. moneyness 1.00-1.30, close <= $2.00, DTE >= 21 (the floor adopted
for coherence with a 30-45 day hold), and it must have TRADED that day, because
a contract with no volume is not a fill.

WHAT IS SOLD, three exits, because the choice matters more than the entry:
  day0      the announcement day's close - what a passive holder gets
  peak      the best close in sessions 0 to -5 - an upper bound, needs luck
  next      the close one session after the announcement

Equal dollars across every flagged contract, which is what a scan-driven book
would do, rather than cherry-picking the best strike after the fact.

Usage:  python3.12 study/spoor/payoff_real.py
"""
import csv
import pathlib
import statistics as st
from collections import defaultdict

H = pathlib.Path(__file__).parent
MNY_LO, MNY_HI, PX_MAX, DTE_MIN = 1.00, 1.30, 2.00, 21


def main():
    rows = defaultdict(lambda: defaultdict(dict))
    for r in csv.DictReader((H / "panel_full.csv").open()):
        if r["window"] != "pre":
            continue
        try:
            s = int(r["sessions_before"]); d = int(r["dte"])
            m = float(r["moneyness"]); px = float(r["close"] or 0)
            v = float(r["volume"] or 0)
        except (TypeError, ValueError):
            continue
        rows[r["sym"]][r["contract"]][s] = (px, v, m, d)

    per_name, all_con = [], []
    for sym, cons in rows.items():
        rets = []
        for con, ser in cons.items():
            if 1 not in ser:
                continue
            px, v, m, d = ser[1]
            if v <= 0 or px <= 0 or px > PX_MAX:
                continue
            if not (MNY_LO <= m < MNY_HI) or d < DTE_MIN:
                continue
            post = [ser[s][0] for s in (0, -1, -2, -3, -4, -5)
                    if s in ser and ser[s][0] > 0]
            if not post:
                continue
            d0 = ser[0][0] if 0 in ser else post[0]
            rets.append((px, d0 / px, max(post) / px))
        if rets:
            per_name.append((sym, len(rets),
                             st.mean([r[1] for r in rets]),
                             st.mean([r[2] for r in rets])))
            all_con += rets

    if not all_con:
        print("no flagged contracts with post-event prices")
        return
    print(f"  {len(per_name)} events, {len(all_con)} flagged contracts")
    print(f"  band: moneyness {MNY_LO}-{MNY_HI}, <= ${PX_MAX}, DTE >= {DTE_MIN}, "
          f"traded at session 1\n")
    for lab, i in (("exit day-0 close", 1), ("exit post-event peak", 2)):
        v = [r[i] for r in all_con]
        print(f"  {lab}")
        print(f"    mean {st.mean(v):>7.2f}x   median {st.median(v):>7.2f}x"
              f"   >1x: {sum(1 for x in v if x>1)/len(v):>4.0%}"
              f"   >3x: {sum(1 for x in v if x>3)/len(v):>4.0%}"
              f"   >10x: {sum(1 for x in v if x>10)/len(v):>4.0%}")
    print(f"\n  EQUAL-DOLLAR BOOK, one event at a time (what a scan would do)")
    print(f"  {'exit':<22}{'mean event payoff':>20}{'median':>10}")
    print("  " + "-" * 54)
    for lab, i in (("day-0 close", 2), ("post-event peak", 3)):
        v = [p[i] for p in per_name]
        print(f"  {lab:<22}{st.mean(v):>19.2f}x{st.median(v):>9.2f}x")
    print(f"\n  BREAKEVEN HIT RATE at each payoff, loss -11.9%")
    print(f"  {'payoff':>8}{'breakeven':>14}{'at 1-in-20':>14}{'at 1-in-18':>14}")
    print("  " + "-" * 52)
    L = 0.119
    for P in sorted({round(st.mean([p[2] for p in per_name]), 1),
                     round(st.mean([p[3] for p in per_name]), 1), 3.0, 12.0}):
        be = L / (P - (1 - L))
        e20 = (1 / 20) * P + (1 - 1 / 20) * (1 - L) - 1
        e18 = (1 / 18) * P + (1 - 1 / 18) * (1 - L) - 1
        print(f"  {P:>7.1f}x{'1 in '+format(1/be,'.0f'):>14}"
              f"{e20:>13.1%}{e18:>14.1%}")
    print(f"\n  worst 6 and best 6 events, equal-dollar, exit at the peak")
    per_name.sort(key=lambda p: p[3])
    for s, n, a, b in per_name[:6]:
        print(f"    {s:<7}{n:>3} contracts   day0 {a:>6.2f}x   peak {b:>6.2f}x")
    print("    ...")
    for s, n, a, b in per_name[-6:]:
        print(f"    {s:<7}{n:>3} contracts   day0 {a:>6.2f}x   peak {b:>6.2f}x")


if __name__ == "__main__":
    main()
