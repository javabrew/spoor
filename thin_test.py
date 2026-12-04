"""Among the names that FIRE, do the thin ones resolve into events less often?

Asked 2026-10-28. Phase 1 has no liquidity floor: the gate stopped applying when
SURGE was retired, and 54% of the 220 live fires carry under $25,000 of volume
across the three strikes around the spot. If thin names resolve at a LOWER rate
than liquid ones, that is a free phase-2 cut. If they resolve the same, thinness
is only a size limit and you trade them smaller.

tradeable_usd is replicated exactly as scan2 computes it: take the three strikes
bracketing spot (one below, one at/above, one above that), and for each take 25%
of its signal-session volume at its price. A quarter of a thin option's daily
volume is a footprint, not a fill.

THE CONFOUND, and it is severe here. The FAKE pool is drawn from names with
deeper history and is systematically MORE liquid than the event names. So a raw
comparison will show "liquid = more likely to be FAKE" for reasons that have
nothing to do with resolution. Both views are reported:
  CONTROLLED   restricted to names appearing in BOTH groups, which removes the
               gross pool difference and leaves within-name variation. This is
               the one to read.
  RAW          every window. Shown only so the size of the confound is visible.

Usage:  python3.12 study/spoor/thin_test.py [lead]
"""
import csv
import json
import pathlib
import sys
from collections import defaultdict

import numpy as np

H = pathlib.Path(__file__).parent
D = H / "data"
SIG_MNY, SIG_N, MIN_GAP = 1.12, 3, 0.10
ACC_MIN, BLATANT_MIN, RESCUE_OTM, RESCUE_VOL, OTM_FLOOR = 498, 10_000, 0.50, 200, 0.40


def main():
    lead = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    gap = {}
    for r in json.loads((D / "events_any.json").read_text()):
        if r.get("gap"):
            gap[(r["sym"], r["date"])] = float(r["gap"])

    win = defaultdict(lambda: defaultdict(dict))
    strike = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    spot = defaultdict(dict)
    for r in csv.DictReader((H / "panel_mine.csv").open()):
        try:
            v = float(r["volume"] or 0); o = float(r["open_interest"] or 0)
            c = float(r["close"]); m = float(r["moneyness"]); sp = float(r["spot"])
            s = int(r["sessions_before"]); dte = float(r["dte"])
            k = float(r["strike"])
        except (TypeError, ValueError):
            continue
        if dte < 7 or not (0 <= s <= 20):
            continue
        w = (r["group"], r["sym"], r["anchor"])
        win[w][r["contract"]][s] = (v, o, c, m)
        if sp > 0:
            spot[w][s] = sp
        if lead <= s < lead + SIG_N and c > 0 and k > 0:
            cell = strike[w][s][k]
            strike[w]["agg"][k] = [0.0, 0.0]        # placeholder, filled below
            cell.append((v, c))

    def tradeable(w):
        """scan2's bracket: 1 below spot, 1 at/above, 1 above that"""
        sp = spot[w].get(lead) or (max(spot[w].values()) if spot[w] else 0)
        agg = defaultdict(lambda: [0.0, 0.0])
        for s, byk in strike[w].items():
            if s == "agg":
                continue
            for k, lst in byk.items():
                for v, c in lst:
                    agg[k][0] += v
                    agg[k][1] = max(agg[k][1], c)
        if not sp or not agg:
            return 0.0, 0
        below = sorted(k for k in agg if k < sp)
        above = sorted(k for k in agg if k >= sp)
        pick = ([below[-1]] if below else []) + (above[:2] if above else [])
        return sum(0.25 * agg[k][0] * agg[k][1] * 100 for k in pick), len(pick)

    def fires(cons):
        bv = defaultdict(float); maxoi = 0.0
        bl = acc = tot = otm = 0.0
        for con, by in cons.items():
            ss = sorted([s for s in by if s >= lead])
            if not ss:
                continue
            for s in ss:
                v, o, c, m = by[s]
                if v <= 0:
                    continue
                tot += v
                if m >= SIG_MNY:
                    otm += v
                if 1.00 <= m < 1.30:
                    bv[s] += v; maxoi = max(maxoi, o)
                if lead <= s < lead + SIG_N and m >= SIG_MNY and c > 0:
                    older = [x for x in ss if x > s]
                    poi = by[older[0]][1] if older else 0.0
                    if poi >= 1 and v / poi < 2:
                        continue
                    bl = max(bl, v * c * 100)
            if len(ss) >= 2 and by[ss[0]][3] >= SIG_MNY:
                cum = sum(by[s][0] for s in ss)
                if cum > 0:
                    acc = max(acc, cum / max(by[ss[-1]][1], 1.0))
        sh = otm / max(tot, 1.0)
        return ((bl >= BLATANT_MIN or acc >= ACC_MIN
                 or (sh >= RESCUE_OTM and tot >= RESCUE_VOL)) and sh >= OTM_FLOOR)

    rows = []
    for w in win:
        if w[0] == "POS" and gap.get((w[1], w[2]), 0) < MIN_GAP:
            continue
        if not fires(win[w]):
            continue
        t, n = tradeable(w)
        rows.append((w, 1 if w[0] == "POS" else 0, t, n))
    print(f"\n  LEAD {lead}   {len(rows)} windows FIRE under the 220-rule "
          f"({sum(r[1] for r in rows)} events, {sum(1-r[1] for r in rows)} controls)")

    def report(rs, label):
        if len({r[0][1] for r in rs}) < 8:
            print(f"\n  {label}: too few names"); return
        y = np.array([r[1] for r in rs])
        t = np.array([r[2] for r in rs])
        print(f"\n  {label}   {len(rs)} windows, {y.sum()} events, "
              f"{len({r[0][1] for r in rs})} names")
        qs = np.quantile(t, [0.25, 0.50, 0.75])
        lab = ["Q1 thinnest", "Q2", "Q3", "Q4 most liquid"]
        bins = np.digitize(t, qs)
        print(f"    {'bucket':<16}{'n':>6}{'events':>8}{'event share':>13}"
              f"{'median $':>12}")
        print("    " + "-" * 55)
        for i, nm in enumerate(lab):
            m = bins == i
            if m.sum() == 0:
                continue
            print(f"    {nm:<16}{m.sum():>6}{y[m].sum():>8}"
                  f"{y[m].mean():>13.0%}{np.median(t[m]):>12,.0f}")
        # thin half vs liquid half, bootstrapped by NAME
        med = np.median(t)
        thin, liq = t <= med, t > med
        d = y[thin].mean() - y[liq].mean()
        byn = defaultdict(list)
        for r in rs:
            byn[r[0][1]].append(r)
        names = sorted(byn)
        rng = np.random.default_rng(1028)
        bs = []
        for _ in range(3000):
            pick = rng.choice(names, len(names), replace=True)
            sub = [x for s in pick for x in byn[s]]
            yy = np.array([x[1] for x in sub]); tt = np.array([x[2] for x in sub])
            mm = np.median(tt)
            a, b = tt <= mm, tt > mm
            if a.sum() < 5 or b.sum() < 5:
                continue
            bs.append(yy[a].mean() - yy[b].mean())
        lo, hi = np.percentile(bs, [2.5, 97.5]) if bs else (np.nan, np.nan)
        print(f"\n    thin half {y[thin].mean():.0%} events vs "
              f"liquid half {y[liq].mean():.0%}")
        print(f"    difference {d:+.1%}   95% CI by name [{lo:+.1%}, {hi:+.1%}]"
              f"{'   CLEARS 0' if (lo > 0 or hi < 0) else '   includes 0'}")

    report(rows, "RAW (confounded - the control pool is more liquid)")
    both = ({r[0][1] for r in rows if r[1] == 1}
            & {r[0][1] for r in rows if r[1] == 0})
    report([r for r in rows if r[0][1] in both], "CONTROLLED (read this one)")
    print()


if __name__ == "__main__":
    main()
