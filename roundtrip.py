"""Find the blatant prints by looking BACK after the event, and confirm them by
the post-announcement liquidation.

The user's design, and it is better methodology than anything tried today:

  1 after the event we KNOW which contracts paid, so look back at who bought
    them. That identifies candidate informed prints.
  2 CONFIRM by the exit. Someone who bought on information CLOSES to realise
    the gain. A hedger, a dealer or a long-term holder does not. So the
    signature is a ROUND TRIP - open interest rising into the announcement and
    collapsing within days after it.

Why this matters. Every test today used a PER-EVENT label: this window either
precedes a deal or it does not. That is why the mixture problem bit so hard -
if only a fraction of deals contain informed flow, a per-event label averages
it away. A round trip is a PER-CONTRACT label, so the unit of analysis becomes
the individual position rather than the name-window.

This script is NOT a detector and cannot be one - it uses post-event
information by construction. It is a LABELLING tool. The point is to identify
what informed prints looked like AT THE TIME, so a detector can be built from
their pre-event characteristics instead of from guesses.

  OI_base    max open interest in sessions 11-20   (before the build)
  OI_peak    max open interest in sessions 1-3     (at the announcement)
  OI_post    min open interest in sessions -1..-6  (after it)
  opened     OI_peak - OI_base    the position built before the event
  closed     OI_peak - OI_post    the position unwound after it
  unwind     closed / opened      1.0 = fully liquidated

OPEN INTEREST IS REPORTED A DAY LATE, so a liquidation on the announcement day
appears in session -1's print. The post window starts at -1 for that reason.

Usage:  python3.12 study/spoor/roundtrip.py
"""
import re
import csv
import math
import pathlib
import statistics as st
from collections import defaultdict

H = pathlib.Path(__file__).parent
MIN_OPENED = 100          # contracts of genuine position build
MIN_PAYOFF = 2.0          # the contract has to have actually paid


def main():
    rows = defaultdict(lambda: defaultdict(dict))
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
            rows[(r["sym"], r["anchor"])][r["contract"]][s] = (o, v, px, m, d, sp)

    found = []
    for (sym, anchor), cons in rows.items():
        for con, ser in cons.items():
            base = max([ser[s][0] for s in ser if 11 <= s <= 20] or [0])
            peak = max([ser[s][0] for s in ser if 1 <= s <= 3] or [0])
            post = [ser[s][0] for s in ser if -6 <= s <= -1 and ser[s][0] >= 0]
            if not post or peak <= 0:
                continue
            opened = peak - base
            if opened < MIN_OPENED:
                continue
            closed = peak - min(post)
            unwind = closed / opened if opened > 0 else 0.0
            # entry: the last pre-event print, and what it cost
            entry = None
            for s in (1, 2, 3, 4, 5, 6):
                if s in ser and ser[s][1] > 0 and ser[s][2] > 0:
                    entry = (s,) + ser[s]
                    break
            if entry is None:
                continue
            exits = [ser[s][2] for s in (0, -1, -2, -3) if s in ser and ser[s][2] > 0]
            if not exits:
                continue
            pay = max(exits) / entry[3]
            # volume that arrived during the build
            bv = sum(ser[s][1] for s in ser if 1 <= s <= 6)
            found.append(dict(sym=sym, anchor=anchor, con=con,
                              base=base, peak=peak, opened=opened,
                              unwind=unwind, payoff=pay,
                              entry_sess=entry[0], price=entry[3],
                              mny=entry[4], dte=entry[5], spot=entry[6],
                              build_vol=bv,
                              dollars=entry[3] * 100 * opened))
    print(f"  {len(found)} contracts with a position build of >= {MIN_OPENED} "
          f"contracts, across {len({(f['sym'],f['anchor']) for f in found})} events\n")
    blatant = [f for f in found
               if f["unwind"] >= 0.5 and f["payoff"] >= MIN_PAYOFF]
    print(f"  BLATANT = built >= {MIN_OPENED}, paid >= {MIN_PAYOFF:.0f}x, "
          f"and >= 50% liquidated after")
    print(f"  {len(blatant)} contracts in {len({(f['sym'],f['anchor']) for f in blatant})} events\n")
    if not blatant:
        return
    print(f"  {'sym':<6}{'anchor':<12}{'strike/exp':<20}{'built':>7}{'unwind':>8}"
          f"{'payoff':>8}{'entry $':>9}{'mny':>6}{'dte':>5}{'$ built':>11}")
    print("  " + "-" * 96)
    for f in sorted(blatant, key=lambda x: -x["dollars"])[:18]:
        _m = re.search(r"\d{6}[CP]([\d.]+)$", f["con"])   # C or P; 2026-10-27
        tag = _m.group(1) if _m else ""
        print(f"  {f['sym']:<6}{f['anchor']:<12}{f['con'][-16:]:<20}"
              f"{f['opened']:>7.0f}{f['unwind']:>8.0%}{f['payoff']:>7.1f}x"
              f"{f['price']:>9.2f}{f['mny']:>6.2f}{f['dte']:>5}"
              f"{f['dollars']:>11,.0f}")
    print(f"\n  CHARACTERISTICS: blatant round-trips vs everything else")
    other = [f for f in found if f not in blatant]
    print(f"  {'':<18}{'BLATANT':>12}{'other builds':>14}")
    print("  " + "-" * 46)
    for key, lab, fmt in (("price", "entry price", "{:>11.2f}"),
                          ("mny", "moneyness", "{:>11.2f}"),
                          ("dte", "days to expiry", "{:>11.0f}"),
                          ("opened", "contracts built", "{:>11,.0f}"),
                          ("dollars", "$ built", "{:>11,.0f}"),
                          ("entry_sess", "entry session", "{:>11.0f}"),
                          ("unwind", "unwind share", "{:>11.0%}"),
                          ("payoff", "payoff", "{:>11.1f}")):
        a = [f[key] for f in blatant]
        b = [f[key] for f in other]
        if not b:
            continue
        print(f"  {lab:<18}" + fmt.format(st.median(a))
              + fmt.format(st.median(b)))
    print(f"\n  unwind distribution among ALL builds (is liquidation common?)")
    u = sorted(f["unwind"] for f in found)
    for q in (10, 25, 50, 75, 90):
        print(f"    p{q:<3} {u[int(q/100*len(u))]:.0%}")
    print(f"\n  of builds that PAID >= 2x, what share liquidated >= 50%?")
    paid = [f for f in found if f["payoff"] >= 2.0]
    unpaid = [f for f in found if f["payoff"] < 1.0]
    for lab, g in (("paid >= 2x", paid), ("paid < 1x", unpaid)):
        if g:
            print(f"    {lab:<12}{sum(1 for f in g if f['unwind']>=0.5)}/{len(g)}"
                  f" = {sum(1 for f in g if f['unwind']>=0.5)/len(g):.0%}")


if __name__ == "__main__":
    main()
