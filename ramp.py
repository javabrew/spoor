"""Do thin names BUILD as the event approaches, or stay thin?

Asked 2026-10-28: *"do these with $4,498 of tradeable volume Increase volume as
EVENT approaches. See, informed group would be much more interested in 50K->
200K than just 5K investment."*

The previous test (thin_test.py) asked whether thinness predicts an event and
found a strong null. This asks something different: a $5,000 footprint cannot
be an informed position regardless of what follows. If a name is $5K at ten
sessions out and $200K at two, somebody built. If it is $5K the whole way, there
was never a position and an event that follows is coincidence.

tradeable_usd is measured at four leads on the SAME windows - the 3-session
signal bracket at 10, 5, 2 and 1 sessions out - so the trajectory is comparable.
Windows are split into thin/liquid by their LEAD 10 value, i.e. by what we would
have seen at the time we had to decide.

What matters is NOT that POS ramps - both groups ramp as expiry and attention
approach. It is whether POS ramps MORE than its matched FAKE control.

Usage:  python3.12 study/spoor/ramp.py
"""
import csv
import json
import pathlib
from collections import defaultdict

import numpy as np

H = pathlib.Path(__file__).parent
D = H / "data"
SIG_MNY, SIG_N, MIN_GAP = 1.12, 3, 0.10
ACC_MIN, BLATANT_MIN, RESCUE_OTM, RESCUE_VOL, OTM_FLOOR = 498, 10_000, 0.50, 200, 0.40
LEADS = [10, 5, 2, 1]


def main():
    gap = {}
    for r in json.loads((D / "events_any.json").read_text()):
        if r.get("gap"):
            gap[(r["sym"], r["date"])] = float(r["gap"])

    win = defaultdict(lambda: defaultdict(dict))
    cells = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))   # w -> (s,k) -> [vol, px]
    spot = defaultdict(dict)
    for r in csv.DictReader((H / "panel_mine.csv").open()):
        try:
            v = float(r["volume"] or 0); o = float(r["open_interest"] or 0)
            c = float(r["close"]); m = float(r["moneyness"]); sp = float(r["spot"])
            s = int(r["sessions_before"]); dte = float(r["dte"]); k = float(r["strike"])
        except (TypeError, ValueError):
            continue
        if dte < 7 or not (0 <= s <= 20):
            continue
        w = (r["group"], r["sym"], r["anchor"])
        win[w][r["contract"]][s] = (v, o, c, m)
        if sp > 0:
            spot[w][s] = sp
        if c > 0 and k > 0 and v > 0:
            cell = cells[w][(s, k)]
            cell[0] += v
            cell[1] = max(cell[1], c)

    def tradeable(w, lead):
        sp = spot[w].get(lead) or (max(spot[w].values()) if spot[w] else 0)
        agg = defaultdict(lambda: [0.0, 0.0])
        for (s, k), (v, px) in cells[w].items():
            if lead <= s < lead + SIG_N:
                agg[k][0] += v
                agg[k][1] = max(agg[k][1], px)
        if not sp or not agg:
            return 0.0
        below = sorted(k for k in agg if k < sp)
        above = sorted(k for k in agg if k >= sp)
        pick = ([below[-1]] if below else []) + (above[:2] if above else [])
        return sum(0.25 * agg[k][0] * agg[k][1] * 100 for k in pick)

    def fires(cons, lead):
        bv = defaultdict(float); maxoi = 0.0; bl = acc = tot = otm = 0.0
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
        if not fires(win[w], 10):
            continue
        tr = {L: tradeable(w, L) for L in LEADS}
        if tr[10] <= 0:
            continue
        rows.append((w, 1 if w[0] == "POS" else 0, tr))

    both = ({r[0][1] for r in rows if r[1] == 1}
            & {r[0][1] for r in rows if r[1] == 0})
    rows = [r for r in rows if r[0][1] in both]
    t10 = np.array([r[2][10] for r in rows])
    med = np.median(t10)
    print(f"\n  {len(rows)} windows firing at lead 10, liquidity-controlled, "
          f"{len({r[0][1] for r in rows})} names")
    print(f"  thin/liquid split at the LEAD 10 median, ${med:,.0f}\n")
    print(f"  {'group':<22}{'n':>5}" + "".join(f"{'L'+str(L):>13}" for L in LEADS)
          + f"{'L1/L10':>9}")
    print("  " + "-" * 92)
    out = {}
    for tag, sel in (("THIN  (<= median)", t10 <= med), ("LIQUID(>  median)", t10 > med)):
        for yv, yl in ((1, "event"), (0, "control")):
            idx = [i for i, r in enumerate(rows) if sel[i] and r[1] == yv]
            if not idx:
                continue
            meds = [np.median([rows[i][2][L] for i in idx]) for L in LEADS]
            rat = np.median([rows[i][2][1] / max(rows[i][2][10], 1.0) for i in idx])
            out[(tag, yl)] = (idx, rat)
            print(f"  {tag+' '+yl:<22}{len(idx):>5}"
                  + "".join(f"{m:>13,.0f}" for m in meds) + f"{rat:>9.2f}x")
    rng = np.random.default_rng(55)
    print("\n  does the EVENT group ramp MORE than its control?  "
          "(median L1/L10 ratio)")
    for tag in ("THIN  (<= median)", "LIQUID(>  median)"):
        if (tag, "event") not in out or (tag, "control") not in out:
            continue
        ie, ic = out[(tag, "event")][0], out[(tag, "control")][0]
        re_ = np.array([rows[i][2][1] / max(rows[i][2][10], 1.0) for i in ie])
        rc = np.array([rows[i][2][1] / max(rows[i][2][10], 1.0) for i in ic])
        byn = defaultdict(lambda: ([], []))
        for i in ie:
            byn[rows[i][0][1]][0].append(re_[list(ie).index(i)])
        for i in ic:
            byn[rows[i][0][1]][1].append(rc[list(ic).index(i)])
        names = sorted(byn)
        bs = []
        for _ in range(3000):
            pick = rng.choice(names, len(names), replace=True)
            a = [x for s in pick for x in byn[s][0]]
            b = [x for s in pick for x in byn[s][1]]
            if len(a) < 5 or len(b) < 5:
                continue
            bs.append(np.median(a) - np.median(b))
        lo, hi = np.percentile(bs, [2.5, 97.5]) if bs else (np.nan, np.nan)
        d = np.median(re_) - np.median(rc)
        print(f"    {tag:<20} event {np.median(re_):.2f}x  vs control "
              f"{np.median(rc):.2f}x   diff {d:+.2f}x  "
              f"95% CI [{lo:+.2f}, {hi:+.2f}]"
              f"{'  CLEARS 0' if (lo > 0 or hi < 0) else '  includes 0'}")
    print()


if __name__ == "__main__":
    main()
