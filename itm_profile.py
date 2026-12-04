"""Where is the call volume concentrated - including BELOW the money?

The user: "Where are the calls concentrated (ITM closer to the money may be for
positives)?"

This has never been looked at. The detector band is moneyness 1.00-1.30 with a
$2.00 price cap, so everything at or below the money has been excluded by
construction, and the price cap excludes ITM calls a second time because they
cost more. The panels were collected over 0.85-1.60, so the data is on disk.

THE MECHANISM, which is why the question is a good one. Someone who KNOWS a
25-30% gap is coming wants maximum leverage subject to being certain of being
covered - which argues for at or slightly out of the money. Strikes beyond the
expected gap are worthless to them. A gambler with no information buys the
cheapest far-OTM lottery ticket. So informed flow should sit CLOSER to the money
than uninformed flow, and the detector's 1.00 floor may be cutting off the
half that matters.

panel_puts.csv is excluded here - its rows are puts and moneyness is mirrored.

Groups as in compare_groups.py: POSITIVE = unscheduled event follows,
FAKE = control window, EARNINGS = scheduled release (benign control).

Usage:  python3.12 study/spoor/itm_profile.py
"""
import csv
import math
import pathlib
import statistics as st
from collections import defaultdict

H = pathlib.Path(__file__).parent
SOURCES = [("panel_full.csv", "pre", "POSITIVE"),
           ("panel_nonma.csv", "pre", "POSITIVE"),
           ("panel_full.csv", "ctrl", "FAKE"),
           ("panel_nonma.csv", "ctrl", "FAKE"),
           ("panel_earn.csv", "pre", "EARNINGS")]
BUCKETS = [(0.00, 0.90, "<0.90 deep ITM"), (0.90, 0.95, "0.90-0.95 ITM"),
           (0.95, 1.00, "0.95-1.00 just ITM"), (1.00, 1.05, "1.00-1.05 ATM"),
           (1.05, 1.10, "1.05-1.10"), (1.10, 1.20, "1.10-1.20"),
           (1.20, 1.30, "1.20-1.30"), (1.30, 9.99, "1.30+ far OTM")]
SIG = 3


def mwu_p(a, b):
    n1, n2 = len(a), len(b)
    if n1 < 5 or n2 < 5:
        return float("nan")
    allv = sorted(a + b); rank = {}; i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1] == allv[i]:
            j += 1
        rank[allv[i]] = (i + j) / 2 + 1
        i = j + 1
    u1 = sum(rank[x] for x in a) - n1 * (n1 + 1) / 2
    sd = math.sqrt(n1 * n2 * (n1 + n2 + 1) / 12)
    if sd == 0:
        return float("nan")
    z = (u1 - n1 * n2 / 2) / sd
    return 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))


def main():
    # name -> group -> list of (session, moneyness, volume, price)
    data = defaultdict(list)
    for panel, window, lab in SOURCES:
        p = H / panel
        if not p.exists():
            continue
        with p.open() as f:
            for r in csv.DictReader(f):
                if window is not None and r.get("window") != window:
                    continue
                try:
                    s = int(r["sessions_before"]); d = int(r["dte"])
                    m = float(r["moneyness"]); px = float(r["close"] or 0)
                    v = float(r["volume"] or 0)
                except (TypeError, ValueError):
                    continue
                if not (1 <= s <= SIG) or d <= 0 or v <= 0 or m <= 0:
                    continue
                data[(lab, r["sym"])].append((m, v, px))

    # per name: share of its sessions 1-3 call volume in each moneyness bucket
    prof = defaultdict(list)
    itm = defaultdict(list)
    for (lab, sym), rows in data.items():
        tv = sum(t[1] for t in rows)
        if tv < 20:
            continue
        sh = []
        for lo, hi, _ in BUCKETS:
            sh.append(sum(t[1] for t in rows if lo <= t[0] < hi) / tv)
        prof[lab].append(sh)
        itm[lab].append(sum(t[1] for t in rows if t[0] < 1.00) / tv)

    labs = ["POSITIVE", "FAKE", "EARNINGS"]
    print("share of sessions 1-3 CALL volume by moneyness, median across names")
    print(f"  (n: " + "  ".join(f"{l} {len(prof[l])}" for l in labs) + ")\n")
    print(f"  {'bucket':<22}" + "".join(f"{l:>11}" for l in labs)
          + f"{'P vs F':>9}")
    print("  " + "-" * 66)
    for i, (lo, hi, name) in enumerate(BUCKETS):
        vals = {l: [p[i] for p in prof[l]] for l in labs}
        p = mwu_p(vals["POSITIVE"], vals["FAKE"])
        star = " <--" if not math.isnan(p) and p < 0.05 else ""
        print(f"  {name:<22}"
              + "".join(f"{st.median(vals[l]):>10.1%} " for l in labs)
              + f"{p:>8.3f}{star}")

    print(f"\n  TOTAL ITM SHARE (moneyness < 1.00) - the detector sees none of this")
    print(f"  {'group':<14}{'median':>10}{'mean':>10}{'names':>8}")
    print("  " + "-" * 44)
    for l in labs:
        if itm[l]:
            print(f"  {l:<14}{st.median(itm[l]):>9.1%}{st.mean(itm[l]):>9.1%}"
                  f"{len(itm[l]):>8}")
    p_pf = mwu_p(itm["POSITIVE"], itm["FAKE"])
    p_ef = mwu_p(itm["EARNINGS"], itm["FAKE"])
    print(f"\n  POSITIVE vs FAKE      p = {p_pf:.4f}")
    print(f"  EARNINGS vs FAKE      p = {p_ef:.4f}"
          f"   <- if this is also small and same direction, it is benign")
    mp, mf, me = (st.median(itm[l]) for l in labs)
    if not math.isnan(p_pf) and p_pf < 0.05:
        same = (not math.isnan(p_ef) and p_ef < 0.10 and (me > mf) == (mp > mf))
        print(f"\n  VERDICT: {'benign - earnings move the same way' if same else '*** SEPARATES, and earnings do NOT'}")
    else:
        print(f"\n  VERDICT: no separation on ITM share")


if __name__ == "__main__":
    main()
