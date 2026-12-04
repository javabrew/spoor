"""Blatant prints, identified in hindsight. What did they look like at the time?

The unit of analysis is the PRINT - one contract on one day - not the
name-window. Every test in this project used a per-event label, which is why
the mixture problem bit: if only some deals contain informed flow, averaging
over events hides it. A print that is obvious in hindsight is a per-print
label, and it can be characterised.

This uses post-event information BY CONSTRUCTION and is therefore not a
detector. It answers a different question: when informed buying does happen,
what does the tape look like at that moment? A detector can then be built from
those characteristics rather than from guesses.

A print is BLATANT when all four hold:

  PAID        the contract returned >= 5x from that day's close
  SIZE        >= $25,000 of premium changed hands in that one contract-day,
              so it is a position rather than a lottery ticket
  CONSPICUOUS the day's volume is >= 1x the contract's prior open interest -
              someone more than doubled the outstanding interest in one day
  EARLY       sessions 1-6, so it precedes the announcement

Non-earnings positives only. Earnings are on a public calendar and dominated
the first version of this scan - AMD, AMZN, TSLA and ORCL on their reporting
dates.

Reported: how many events contain at least one blatant print (the realistic
ceiling on any detector), and what those prints looked like - size relative to
prior interest, dollar size, moneyness, price, days to expiry, and which
session they landed on.

Usage:  python3.12 study/spoor/blatant.py
"""
import csv
import pathlib
import statistics as st
from collections import defaultdict

import numpy as np

H = pathlib.Path(__file__).parent
MIN_PAY, MIN_DOLLARS, MIN_VOI = 5.0, 25_000, 1.0


def main():
    ser = defaultdict(lambda: defaultdict(dict))
    items = {}
    with (H / "panel_mine_post.csv").open() as f:
        for r in csv.DictReader(f):
            if r["group"] != "POS":
                continue
            try:
                s = int(r["sessions_before"]); o = float(r["open_interest"] or 0)
                v = float(r["volume"] or 0); px = float(r["close"] or 0)
                m = float(r["moneyness"]); d = int(r["dte"])
                sp = float(r["spot"])
            except (TypeError, ValueError):
                continue
            k = (r["sym"], r["anchor"])
            items[k] = r.get("items", "")
            ser[k][r["contract"]][s] = (o, v, px, m, d, sp)
    events = [k for k in ser if "2.02" not in str(items.get(k, ""))]
    prints_, blat = [], []
    for k in events:
        for con, d_ in ser[k].items():
            # the contract's exit value, used only to label
            ex = [d_[s][2] for s in (0, -1, -2, -3) if s in d_ and d_[s][2] > 0]
            if not ex:
                continue
            exit_px = max(ex)
            for s in range(1, 7):
                if s not in d_:
                    continue
                o, v, px, m, dte, sp = d_[s]
                if v <= 0 or px <= 0:
                    continue
                prior = d_.get(s + 1, (0,))[0]      # OI is reported a day late
                rec = dict(sym=k[0], anchor=k[1], con=con, sess=s,
                           vol=v, px=px, mny=m, dte=dte, spot=sp,
                           prior_oi=prior,
                           voi=(v / prior if prior > 0 else float("inf")),
                           dollars=v * px * 100,
                           payoff=exit_px / px)
                prints_.append(rec)
                if (rec["payoff"] >= MIN_PAY and rec["dollars"] >= MIN_DOLLARS
                        and rec["voi"] >= MIN_VOI):
                    blat.append(rec)
    ev_any = {(b["sym"], b["anchor"]) for b in blat}
    print(f"  {len(events)} non-earnings events, {len(prints_):,} prints in sessions 1-6")
    print(f"  BLATANT: paid >= {MIN_PAY:.0f}x, >= ${MIN_DOLLARS:,} in one "
          f"contract-day, volume >= {MIN_VOI:.0f}x prior OI")
    print(f"  -> {len(blat)} prints in {len(ev_any)} events "
          f"({len(ev_any)/len(events):.0%} of events)\n")
    if not blat:
        return
    print(f"  {'sym':<7}{'anchor':<12}{'contract':<19}{'sess':>5}{'vol':>8}"
          f"{'priorOI':>9}{'v/OI':>7}{'$':>11}{'px':>7}{'mny':>6}{'dte':>5}{'pay':>7}")
    print("  " + "-" * 104)
    for b in sorted(blat, key=lambda x: -x["dollars"])[:20]:
        voi = "inf" if b["voi"] == float("inf") else f"{b['voi']:.1f}"
        print(f"  {b['sym']:<7}{b['anchor']:<12}{b['con'][-17:]:<19}{b['sess']:>5}"
              f"{b['vol']:>8,.0f}{b['prior_oi']:>9,.0f}{voi:>7}"
              f"{b['dollars']:>11,.0f}{b['px']:>7.2f}{b['mny']:>6.2f}"
              f"{b['dte']:>5}{b['payoff']:>6.0f}x")
    print(f"\n  WHAT A BLATANT PRINT LOOKS LIKE (median), vs all other prints")
    other = [p for p in prints_ if p not in blat]
    print(f"  {'':<22}{'BLATANT':>12}{'all others':>13}")
    print("  " + "-" * 48)
    for key, lab, f in (("dollars", "$ in the print", "{:>12,.0f}"),
                        ("vol", "contracts", "{:>12,.0f}"),
                        ("prior_oi", "prior open interest", "{:>12,.0f}"),
                        ("px", "contract price", "{:>12.2f}"),
                        ("mny", "moneyness", "{:>12.2f}"),
                        ("dte", "days to expiry", "{:>12.0f}"),
                        ("sess", "session before event", "{:>12.0f}"),
                        ("spot", "share price", "{:>12.2f}")):
        a = [p[key] for p in blat]
        b = [p[key] for p in other]
        print(f"  {lab:<22}" + f.format(st.median(a)) + f.format(st.median(b)))
    v = [p["voi"] for p in blat if p["voi"] != float("inf")]
    w = [p["voi"] for p in other if p["voi"] != float("inf")]
    print(f"  {'volume / prior OI':<22}{st.median(v):>12.1f}{st.median(w):>13.1f}")
    print(f"\n  WHICH SESSION do they land on?")
    for s in range(1, 7):
        n = sum(1 for b in blat if b["sess"] == s)
        n2 = sum(1 for p in other if p["sess"] == s)
        print(f"    session {s}:  blatant {n:>3} ({n/len(blat):>4.0%})"
              f"   others {n2/len(other):>5.1%}")
    print(f"\n  SENSITIVITY of the definition")
    print(f"  {'rule':<42}{'prints':>8}{'events':>8}{'% of events':>13}")
    print("  " + "-" * 72)
    for pay, dol, voi_ in ((5, 25_000, 1.0), (5, 10_000, 1.0), (3, 25_000, 1.0),
                           (5, 25_000, 0.5), (10, 50_000, 1.0), (3, 10_000, 0.5)):
        g = [p for p in prints_ if p["payoff"] >= pay
             and p["dollars"] >= dol and p["voi"] >= voi_]
        e = {(x["sym"], x["anchor"]) for x in g}
        print(f"  {f'paid>={pay}x, ${dol:,}, v/OI>={voi_}':<42}{len(g):>8}"
              f"{len(e):>8}{len(e)/len(events):>12.0%}")


if __name__ == "__main__":
    main()
