"""Is the moneyness shift real, or is it the tenor shift wearing a costume?

On short-dated OTM calls the paired test said three things moved before a
takeover:

    dte_vw            43/63 LOWER before   (volume skews to the front expiry)
    vol_total         41/63 higher, 1.57x
    share_mny_1.3+    40/63 higher, 2.79x

Those are not three findings.  A nearer expiry is mechanically cheaper, sits
further out in moneyness for the same premium, and trades more.  If flow simply
moved forward one expiry, the other two rows follow for free and mean nothing.

So compare WITHIN tenor.  For each name, inside each DTE bucket separately,
measure the pre window against its own control, then combine only buckets that
exist in both.  Composition cannot leak across a bucket boundary, so whatever
survives is a real change in WHICH STRIKES were bought at a GIVEN tenor.

The control is the same 20 sessions 120 days earlier (collect.py CTRL_LAG), so
raw volume also carries 4 months of the name's own drift and of market-wide
options growth.  Shares do not.  That is why the verdict below leans on shares.

Usage:  python3.12 study/spoor/dte_matched.py
"""
import math
import statistics
from collections import defaultdict

from mine_short import load, sign_test

BUCKETS = ((1, 14, "1-14d"), (15, 30, "15-30d"), (31, 60, "31-60d"),
           (61, 10 ** 9, "61d+"))


def main():
    rows = load()
    cell = defaultdict(list)
    for r in rows:
        for lo, hi, lab in BUCKETS:
            if lo <= r["dte"] <= hi:
                cell[(r["sym"], r["win"], lab)].append(r)
                break

    def share(rs, p):
        t = sum(x["vol"] for x in rs)
        return sum(x["vol"] for x in rs if p(x)) / t if t else None

    metrics = {
        "share_mny_1.3+": lambda rs: share(rs, lambda x: x["mny"] >= 1.30),
        "share_mny_1.2+": lambda rs: share(rs, lambda x: x["mny"] >= 1.20),
        "share_cheap_0.50": lambda rs: share(rs, lambda x: x["close"] <= 0.50),
        "mny_vw": lambda rs: (sum(x["vol"] * x["mny"] for x in rs)
                              / sum(x["vol"] for x in rs)) if rs else None,
        "vol_total": lambda rs: sum(x["vol"] for x in rs),
    }
    MIN_VOL = 25   # a cell with 3 contracts traded has no meaningful share

    print("DTE-MATCHED, paired within each name AND each tenor bucket")
    print(f"short-dated OTM calls, cells need >= {MIN_VOL} contracts in BOTH "
          f"windows\n")
    print(f"  {'metric':<18}{'bucket':<9}{'pre>ctrl':>10}{'med pre':>11}"
          f"{'med ctrl':>11}{'ratio':>8}{'p':>8}")
    print("  " + "-" * 75)
    for name, fn in metrics.items():
        # one vote per NAME: the mean of that name's within-bucket differences.
        # The earlier version sign-tested every (name, bucket) cell, which lets
        # a name with four tenor buckets vote four times - the same pooling that
        # let ROKU drive every result until it was taken out by hand.
        per_name = defaultdict(list)
        lines = []
        for lo, hi, lab in BUCKETS:
            pre, ctl, up, n = [], [], 0, 0
            for sym in sorted({k[0] for k in cell}):
                a = cell.get((sym, "pre", lab)); b = cell.get((sym, "ctrl", lab))
                if not a or not b:
                    continue
                if sum(x["vol"] for x in a) < MIN_VOL or \
                   sum(x["vol"] for x in b) < MIN_VOL:
                    continue
                va, vb = fn(a), fn(b)
                if va is None or vb is None:
                    continue
                pre.append(va); ctl.append(vb); n += 1; up += va > vb
                per_name[sym].append(va - vb)
            if n < 8:
                continue
            p = sign_test(up, n)
            lines.append((lab, up, n, statistics.median(pre),
                          statistics.median(ctl), p))
        for lab, up, n, mp, mc, p in lines:
            ratio = mp / mc if mc else float("nan")
            print(f"  {name:<18}{lab:<9}{up:>4}/{n:<5}{mp:>11.3f}{mc:>11.3f}"
                  f"{ratio:>8.2f}{p:>8.3f}{'  <--' if p < 0.05 else ''}")
        if per_name:
            d = [statistics.mean(v) for v in per_name.values()]
            up = sum(1 for x in d if x > 0)
            pp = sign_test(up, len(d))
            print(f"  {'':<18}{'1/name':<9}{up:>4}/{len(d):<5}"
                  f"{statistics.median(d):>11.3f}{'(diff)':>11}{'':>8}{pp:>8.3f}"
                  f"{'  <--' if pp < 0.05 else ''}")
        print()
    print("  Each row is a name-within-a-tenor-bucket comparison, so the pre and")
    print("  control contracts being compared have the SAME time to expiry.")
    print("  A ratio that holds up here is a strike choice, not a tenor choice.")


if __name__ == "__main__":
    main()
