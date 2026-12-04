"""The loss leg, with no survivorship. Every contract bought is accounted for.

THE BUG THIS FIXES. panel_full.csv holds only contract-days that TRADED. A cheap
call that goes quiet after entry simply has no further rows, so every previous
attempt silently dropped it from the basket instead of marking it down. That
flattered the control arm badly enough to produce positive loss legs - a basket
of OTM calls supposedly making 2-25% over an 11-session hold, which is
impossible. Three separate measurements today were wrong for this reason.

THE FIX. equity_daily.json carries the underlying's daily close for 346 names,
so a contract that stops printing can be marked against the real spot instead
of being deleted:

    exit value = last traded price if the contract printed at/after the anchor
                 intrinsic, max(0, spot - strike), if it did not

Intrinsic is the honest floor: a call that never trades again is still worth its
exercise value and no more. For a cheap out-of-the-money call that usually means
ZERO, which is exactly the outcome the old construction was hiding.

Both arms get identical treatment, same entry session, same hold, so the
comparison is clean.

  PRE windows  -> the payoff when an event follows
  CTRL windows -> the loss when nothing does

Reported for the cheap-strike bands the strategy actually targets, because
execution robustness and the 20-40x multiples only exist there.

Usage:  python3.12 study/spoor/loss_leg.py
"""
import csv
import json
import math
import pathlib
import statistics as st
from collections import defaultdict

H = pathlib.Path(__file__).parent
EQ = H / "data" / "equity_daily.json"
BANDS = (("<=$2.00  1.00-1.30", 2.00, 1.00, 1.30),
         ("<=$1.00  1.00-1.40", 1.00, 1.00, 1.40),
         ("<=$0.50  1.00-1.50", 0.50, 1.00, 1.50),
         ("<=$0.25  1.00-1.60", 0.25, 1.00, 1.60))
ENTRIES = (1, 3, 6, 11)


def load():
    eq = json.loads(EQ.read_text()) if EQ.exists() else {}
    d = defaultdict(lambda: defaultdict(dict))
    meta = {}
    with (H / "panel_full.csv").open() as f:
        for r in csv.DictReader(f):
            try:
                s = int(r["sessions_before"]); dte = int(r["dte"])
                m = float(r["moneyness"]); px = float(r["close"] or 0)
                v = float(r["volume"] or 0); K = float(r["strike"])
                sp = float(r["spot"])
            except (TypeError, ValueError):
                continue
            k = (r["window"], r["sym"])
            d[k][r["contract"]][s] = (px, v, m, dte, K)
            # the spot at and just after the anchor, for intrinsic marking
            if s <= 0:
                cur = meta.get(k, {})
                cur[s] = (sp, r["date"])
                meta[k] = cur
    return eq, d, meta


def exit_value(ser, K, spots, eq, sym):
    """Last print at/after the anchor; otherwise INTRINSIC, never dropped."""
    for s in (0, -1, -2, -3, -4, -5):
        if s in ser and ser[s][0] > 0:
            return ser[s][0], "printed"
    # no print - mark to intrinsic against the real underlying
    sp = None
    for s in (0, -1, -2, -3, -4, -5):
        if s in spots:
            sp, dt = spots[s]
            q = eq.get(sym, {}).get(dt)
            if q and q[0]:
                sp = float(q[0])
            break
    if sp is None:
        return None, "no spot"
    return max(0.0, sp - K), "intrinsic"


def basket(d, eq, meta, win, entry, pmax, lo, hi):
    per, tag = [], defaultdict(int)
    for (w, sym), cons in d.items():
        if w != win:
            continue
        rr = []
        for c, ser in cons.items():
            if entry not in ser:
                continue
            px, v, m, dte, K = ser[entry]
            if v <= 0 or not (0 < px <= pmax) or not (lo <= m < hi):
                continue
            if dte < 21 + entry:
                continue
            ex, how = exit_value(ser, K, meta.get((w, sym), {}), eq, sym)
            if ex is None:
                tag["dropped"] += 1
                continue
            tag[how] += 1
            rr.append(ex / px)
        if rr:
            per.append(st.mean(rr))
    return per, tag


def main():
    eq, d, meta = load()
    print(f"  equity_daily.json: {len(eq)} names for intrinsic marking\n")
    for entry in ENTRIES:
        print(f"  ENTRY session {entry}, exit at the anchor "
              f"({entry}-session hold, both arms)")
        print(f"  {'band':<20}{'POS':>5}{'payoff':>9}{'CTRL':>6}{'loss':>8}"
              f"{'breakeven h':>13}{'vs 1-in-449':>13}{'intrinsic-marked':>18}")
        print("  " + "-" * 94)
        for lab, pmax, lo, hi in BANDS:
            P, tp = basket(d, eq, meta, "pre", entry, pmax, lo, hi)
            C, tc = basket(d, eq, meta, "ctrl", entry, pmax, lo, hi)
            if len(P) < 6 or len(C) < 6:
                print(f"  {lab:<20}{len(P):>5}   too few")
                continue
            mp, mc = st.mean(P), st.mean(C)
            L = 1 - mc
            be = L / (mp - mc) if (mp > mc and L > 0) else float("nan")
            frac = (tc["intrinsic"] / max(sum(tc.values()), 1))
            print(f"  {lab:<20}{len(P):>5}{mp:>8.2f}x{len(C):>6}{-L:>8.0%}"
                  f"{('1 in '+format(1/be,'.0f')) if be == be else '-':>13}"
                  f"{(be*449) if be == be else float('nan'):>12.1f}x"
                  f"{frac:>17.0%}")
        print()
    print("  loss = 1 - mean control return.  'intrinsic-marked' is the share of")
    print("  control contracts that never printed again and were marked to")
    print("  max(0, spot-strike) instead of being dropped. A high share there is")
    print("  exactly what the earlier measurements were throwing away.")


if __name__ == "__main__":
    main()
