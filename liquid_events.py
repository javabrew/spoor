"""Is the tradeable population LIQUID names having large events, not M&A targets?

The AMD line from the round-trip scan breaks the constraint this project has
assumed all day. A $0.93 call with 20,899 contracts of position built - $1.2M -
paying 55x. Earlier work concluded payoff and capacity were inversely coupled,
because in mid-cap M&A targets the 20-40x payoffs sat in contracts holding $15
of premium. In a megacap's chain both can be true at once: deep enough to
absorb real size, and a gap large enough to pay 10-55x on a cheap strike.

And those events are not takeovers. AMD 2025-10-06 is the OpenAI announcement,
SBUX 2024-08-13 the CEO change, CEG 2024-09-20 the Microsoft nuclear deal,
INTC 2025-09-18 the Nvidia stake. Unscheduled, material, and in names whose
options markets are the deepest there are.

This splits the non-earnings positives by OPTION LIQUIDITY - not market cap,
since what matters is whether the chain absorbs size - and reports for each
tercile:

  payoff    equal-dollar return of the cheap band at 1.5% of spot
  capacity  dollars actually built in the best-paying contract, from the
            open-interest rise, which is a real position rather than a
            10%-of-volume guess
  LR        does mb34 still separate inside that stratum

If the liquid tercile has BOTH a decent payoff and real capacity, the universe
scan2.py watches is the wrong one.

Usage:  python3.12 study/spoor/liquid_events.py
"""
import csv
import pathlib
import statistics as st
from collections import defaultdict

import numpy as np

H = pathlib.Path(__file__).parent
PX_FRAC, MNY_LO, MNY_HI, DTE_MIN = 0.015, 1.00, 1.60, 21


def main():
    ser = defaultdict(lambda: defaultdict(dict))
    items, grp = {}, {}
    for fn in ("panel_mine_post.csv",):
        with (H / fn).open() as f:
            for r in csv.DictReader(f):
                try:
                    s = int(r["sessions_before"]); o = float(r["open_interest"] or 0)
                    v = float(r["volume"] or 0); px = float(r["close"] or 0)
                    m = float(r["moneyness"]); d = int(r["dte"])
                    sp = float(r["spot"])
                except (TypeError, ValueError):
                    continue
                k = (r["group"], r["sym"], r["anchor"])
                items[k] = r.get("items", "")
                grp[k] = r["group"]
                ser[k][r["contract"]][s] = (o, v, px, m, d, sp)
    rows = []
    for k, cons in ser.items():
        if k[0] != "POS" or "2.02" in str(items.get(k, "")):
            continue
        optvol = sum(t[1] for c in cons.values() for s, t in c.items()
                     if 1 <= s <= 20)
        if optvol <= 0:
            continue
        gap = None
        s1 = [t[5] for c in cons.values() for s, t in c.items() if s == 1]
        s0 = [t[5] for c in cons.values() for s, t in c.items() if s == 0]
        if s1 and s0 and s1[0] > 0:
            gap = s0[0] / s1[0] - 1
        pays, cap, best = [], 0.0, None
        for c, d_ in cons.items():
            if 1 not in d_:
                continue
            o1, v1, px1, m1, dte1, sp1 = d_[1]
            if v1 <= 0 or px1 <= 0 or sp1 <= 0:
                continue
            if not (MNY_LO <= m1 < MNY_HI) or dte1 < DTE_MIN:
                continue
            if px1 > PX_FRAC * sp1:
                continue
            ex = [d_[s][2] for s in (0, -1, -2, -3) if s in d_ and d_[s][2] > 0]
            if not ex:
                continue
            p = max(ex) / px1
            pays.append(p)
            base = max([d_[s][0] for s in d_ if 11 <= s <= 20] or [0])
            peak = max([d_[s][0] for s in d_ if 1 <= s <= 3] or [0])
            built = max(peak - base, 0) * px1 * 100
            if built > cap:
                cap = built
                best = (c, p, px1, m1, peak - base)
        if not pays:
            continue
        rows.append(dict(sym=k[1], anchor=k[2], optvol=optvol, gap=gap,
                         payoff=st.mean(pays), bestpay=max(pays),
                         cap=cap, best=best))
    print(f"  {len(rows)} non-earnings events with a measurable cheap-band payoff\n")
    rows.sort(key=lambda r: r["optvol"])
    n = len(rows) // 3
    tiers = (("LOW option volume", rows[:n]),
             ("MID", rows[n:2 * n]),
             ("HIGH option volume", rows[2 * n:]))
    print(f"  {'tercile':<20}{'n':>4}{'opt vol':>10}{'gap':>7}"
          f"{'payoff':>9}{'best':>8}{'capacity $':>13}{'p75 cap':>12}")
    print("  " + "-" * 84)
    for lab, g in tiers:
        if len(g) < 5:
            continue
        caps = sorted(x["cap"] for x in g)
        gaps = [x["gap"] for x in g if x["gap"] is not None]
        print(f"  {lab:<20}{len(g):>4}{st.median(x['optvol'] for x in g):>10,.0f}"
              f"{(st.median(gaps) if gaps else 0):>6.0%}"
              f"{st.mean(x['payoff'] for x in g):>8.2f}x"
              f"{st.mean(x['bestpay'] for x in g):>7.1f}x"
              f"{st.median(caps):>13,.0f}{caps[int(0.75*len(caps))]:>12,.0f}")
    print(f"\n  ECONOMICS per tercile, at the measured loss leg of -11.9%")
    print(f"  {'tercile':<20}{'payoff':>9}{'breakeven':>12}"
          f"{'capacity':>12}{'$/yr at 139 trades':>20}")
    print("  " + "-" * 76)
    for lab, g in tiers:
        if len(g) < 5:
            continue
        pay = st.mean(x["payoff"] for x in g)
        be = 0.119 / (pay - 0.881) if pay > 0.9 else float("nan")
        capm = st.median(x["cap"] for x in g)
        h = (1 / 337.0) * 1.5 * 6.72
        e = h * pay + (1 - h) * (1 - 0.119) - 1
        print(f"  {lab:<20}{pay:>8.2f}x{('1 in '+format(1/be,'.0f')) if be==be else '-':>12}"
              f"{capm:>12,.0f}{capm*139*e:>20,.0f}")
    print(f"\n  BIGGEST CAPACITY EVENTS (the AMD-type cases)")
    print(f"  {'sym':<7}{'anchor':<12}{'gap':>7}{'best contract':<20}"
          f"{'entry$':>8}{'payoff':>8}{'built':>9}{'$ built':>12}")
    print("  " + "-" * 86)
    for r in sorted(rows, key=lambda x: -x["cap"])[:14]:
        c, p, px1, m1, nb = r["best"]
        print(f"  {r['sym']:<7}{r['anchor']:<12}"
              f"{(r['gap'] if r['gap'] is not None else 0):>6.0%}"
              f"{c[-18:]:<20}{px1:>8.2f}{p:>7.1f}x{nb:>9,.0f}{r['cap']:>12,.0f}")


if __name__ == "__main__":
    main()
