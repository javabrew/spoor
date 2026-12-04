"""Is the volume CALIBRATED to the move that follows?

The user's point: an insider should not buy the far OTM tail, because strikes
beyond the deal premium pay nothing - they would overshoot. So the signature is
not "further out" but "out, and placed inside the move that is coming".
Consistent with the data: positives shift out of ITM but do NOT sit further out
than fakes within the OTM region (1.128 vs 1.122).

That predicts something sharper and falsifiable. Someone who knows the gap
places strikes that the gap COVERS. Someone guessing scatters relative to
whatever happens next.

  covered     share of sessions 1-3 volume at strikes the realized move reached
  overshoot   share at strikes beyond it - bought and expired worthless
  calib       covered / (covered + overshoot), i.e. of the volume placed
              away from the money, how much was placed well

The realized move comes from the panel's own spot series: the highest spot in
sessions -1 to -5 (after the anchor) over the spot at session 1 (before it).
Both windows carry those sessions, so fakes get the identical treatment against
whatever their own next week happened to do.

EARNINGS kept as the control, and it matters here: a CFO who knows the number
is as able to calibrate as an insider on a takeover, so if calibration is real
EARNINGS should show it too - and splitting them by surprise size says whether
it tracks the information or just the arithmetic of a bigger move.

Usage:  python3.12 study/spoor/calibration.py
"""
import csv
import math
import pathlib
import statistics as st
from collections import defaultdict

H = pathlib.Path(__file__).parent
SRC = [("panel_full.csv", "pre", "POSITIVE"),
       ("panel_nonma.csv", "pre", "POSITIVE"),
       ("panel_full.csv", "ctrl", "FAKE"),
       ("panel_nonma.csv", "ctrl", "FAKE"),
       ("panel_earn.csv", "pre", "EARNINGS")]


def mwu(a, b):
    n1, n2 = len(a), len(b)
    if n1 < 5 or n2 < 5:
        return float("nan")
    av = sorted(a + b)
    rk = {}
    i = 0
    while i < len(av):
        j = i
        while j + 1 < len(av) and av[j + 1] == av[i]:
            j += 1
        rk[av[i]] = (i + j) / 2 + 1
        i = j + 1
    u = sum(rk[x] for x in a) - n1 * (n1 + 1) / 2
    sd = math.sqrt(n1 * n2 * (n1 + n2 + 1) / 12)
    if sd == 0:
        return float("nan")
    z = (u - n1 * n2 / 2) / sd
    return 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))


def main():
    # (group,sym) -> rows and the spot path
    rows = defaultdict(list)
    spot = defaultdict(dict)
    for panel, w, lab in SRC:
        p = H / panel
        if not p.exists():
            continue
        with p.open() as f:
            for r in csv.DictReader(f):
                if r.get("window") != w:
                    continue
                try:
                    s = int(r["sessions_before"]); d = int(r["dte"])
                    v = float(r["volume"] or 0); k = float(r["strike"])
                    sp = float(r["spot"])
                except (TypeError, ValueError):
                    continue
                key = (lab, r["sym"])
                if sp > 0:
                    spot[key][s] = sp
                if 1 <= s <= 3 and d > 0 and v > 0:
                    rows[key].append((k, v))

    res = defaultdict(lambda: defaultdict(list))
    moves = defaultdict(list)
    for key, rr in rows.items():
        sp = spot[key]
        if 1 not in sp:
            continue
        s0 = sp[1]
        post = [sp[s] for s in (-1, -2, -3, -4, -5) if s in sp]
        if not post or s0 <= 0:
            continue
        peak = max(post)
        move = peak / s0 - 1
        tv = sum(v for _, v in rr)
        if tv < 20:
            continue
        cov = sum(v for k, v in rr if s0 < k <= peak)
        ovr = sum(v for k, v in rr if k > peak)
        away = cov + ovr
        if away < 10:
            continue
        lab = key[0]
        res[lab]["covered"].append(cov / tv)
        res[lab]["overshoot"].append(ovr / tv)
        res[lab]["calib"].append(cov / away)
        moves[lab].append(move)

    labs = ["POSITIVE", "FAKE", "EARNINGS"]
    print("CALIBRATION of sessions 1-3 volume to the move that followed")
    print(f"  n: " + "  ".join(f"{l} {len(res[l]['calib'])}" for l in labs) + "\n")
    print(f"  {'':<22}" + "".join(f"{l:>12}" for l in labs) + f"{'P vs F':>9}")
    print("  " + "-" * 64)
    print(f"  {'realized move':<22}"
          + "".join(f"{st.median(moves[l]):>11.1%} " for l in labs))
    for k in ("covered", "overshoot", "calib"):
        pv, fv, ev = (res[l][k] for l in labs)
        if len(pv) < 5 or len(fv) < 5:
            continue
        print(f"  {k:<22}"
              + "".join(f"{st.median(x):>11.1%} " for x in (pv, fv, ev))
              + f"{mwu(pv,fv):>8.3f}")
    print("\n  calib = of the volume placed above spot, the share the move reached.")
    print("  higher = strikes better matched to what actually happened.")
    # does calibration just follow the size of the move?
    print(f"\n  is calib merely a function of move size? correlation within group:")
    for l in labs:
        a, b = res[l]["calib"], moves[l]
        if len(a) < 8:
            continue
        ma, mb = st.mean(a), st.mean(b)
        num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
        den = math.sqrt(sum((x - ma) ** 2 for x in a)
                        * sum((y - mb) ** 2 for y in b))
        print(f"    {l:<10}r = {(num/den if den else float('nan')):+.2f}"
              f"   (n={len(a)})")


if __name__ == "__main__":
    main()
