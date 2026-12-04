"""A footprint spread over many sessions, not a single burst.

The current screen reads a 3-session window (SIG_N=3) and a single blatant
print. Measured 2026-10-27, it discriminates at one and two days of lead and
not at all beyond three: LR 1.38 at lead 1, 1.02 at lead 10, with the interval
crossing 1.0 from lead 3 onward. That is a burst detector, and a burst is only
visible immediately before the event.

KNSA's footprint was not a burst. One contract - .KNSA261120C90 - took 1,031
contracts on 15 Oct, 928 on the 16th, then 138, 115 and 1,057 across the 22nd,
23rd and 26th. Eleven sessions of buying into a line that started with open
interest of 25. SIG_N=3 can see three of those eleven.

So this measures ACCUMULATION instead, per contract, over the whole window:

  ACC    cumulative volume in one contract / its open interest at window start.
         KNSA's C90: ~3,300 contracts into a line holding 25. "How many times
         over did one buyer take out the position that existed."
  SPAN   how many sessions that contract traded on. A burst is 1-2; a program
         is many. This is what SIG_N structurally cannot see.
  STUCK  (OI at end - OI at start) / cumulative volume. Did it stay on?
  COMBO  ACC where SPAN >= 4 - accumulation that is also sustained.

Each is scored against the controls the same way as everything else:
liquidity control, bootstrap by NAME, LR at a matched fire rate. Reported at
several leads, because the whole point is whether anything survives at the 5-10
sessions a position actually needs.

WHAT THIS CANNOT SEE: panel_mine holds 20 sessions, so at lead 10 the window is
sessions 10-20 - eleven sessions. Accumulation that begins nine days before the
event is invisible at lead 10 BY CONSTRUCTION, which is exactly KNSA's case.
A null at long leads here does not mean no accumulation happened.

Usage:  python3.12 study/spoor/accum.py
"""
import csv
import json
import pathlib
from collections import defaultdict

import numpy as np

H = pathlib.Path(__file__).parent
D = H / "data"
MIN_GAP, SIG_MNY = 0.10, 1.12


def main():
    gap = {}
    for r in json.loads((D / "events_any.json").read_text()):
        if r.get("gap"):
            gap[(r["sym"], r["date"])] = float(r["gap"])

    win = defaultdict(lambda: defaultdict(dict))
    grp = {}
    with (H / "panel_mine.csv").open() as f:
        for r in csv.DictReader(f):
            try:
                v = float(r["volume"] or 0)
                o = float(r["open_interest"] or 0)
                c = float(r["close"])
                m = float(r["moneyness"])
                s = int(r["sessions_before"])
                d = float(r["dte"])
            except (TypeError, ValueError):
                continue
            if d < 7 or not (0 <= s <= 20):
                continue
            k = (r["sym"], r["anchor"])
            grp[k] = r["group"]
            win[k][r["contract"]][s] = (v, o, c, m)

    P = [k for k in win if grp[k] == "POS" and gap.get(k, 0) >= MIN_GAP]
    F = [k for k in win if grp[k] == "FAKE"]
    both = {k[0] for k in P} & {k[0] for k in F}
    P = [k for k in P if k[0] in both]
    F = [k for k in F if k[0] in both]

    def feats(cons, lead):
        """best accumulating contract in the window starting at `lead`"""
        acc = span = stuck = combo = 0.0
        for con, by in cons.items():
            ss = sorted([s for s in by if s >= lead])
            if len(ss) < 2:
                continue
            m = by[ss[0]][3]
            if m < SIG_MNY:
                continue
            cum = sum(by[s][0] for s in ss)
            if cum <= 0:
                continue
            oi0 = by[ss[-1]][1]          # oldest session in the window
            oi1 = by[ss[0]][1]           # newest
            n = sum(1 for s in ss if by[s][0] > 0)
            a = cum / max(oi0, 1.0)
            acc = max(acc, a)
            span = max(span, n)
            stuck = max(stuck, (oi1 - oi0) / cum)
            if n >= 4:
                combo = max(combo, a)
        return dict(ACC=acc, SPAN=span, STUCK=stuck, COMBO=combo)

    names = sorted({k[0] for k in P + F})
    rng = np.random.default_rng(17)
    print(f"  {len(P)} events (10%+ gap), {len(F)} controls, "
          f"{len(names)} names, liquidity-controlled\n")
    for lead in (1, 5, 10):
        fp = [feats(win[k], lead) for k in P]
        ff = [feats(win[k], lead) for k in F]
        print(f"  LEAD {lead}")
        print(f"    {'feature':<10}{'POS med':>10}{'FAKE med':>10}"
              f"{'LR@20% fire':>13}{'95% CI by name':>20}")
        print("    " + "-" * 61)
        for key in ("ACC", "SPAN", "STUCK", "COMBO"):
            xp = np.array([d[key] for d in fp])
            xf = np.array([d[key] for d in ff])
            t = np.quantile(xf, 0.80)
            rec = (xp >= t).mean()
            fpr = (xf >= t).mean()
            lr = rec / fpr if fpr > 0 else float("nan")
            byn = defaultdict(lambda: ([], []))
            for k, d in zip(P, fp):
                byn[k[0]][0].append(d[key])
            for k, d in zip(F, ff):
                byn[k[0]][1].append(d[key])
            bs = []
            for _ in range(2000):
                pick = rng.choice(names, len(names), replace=True)
                a = [x for s in pick for x in byn[s][0]]
                b = [x for s in pick for x in byn[s][1]]
                if len(a) < 20 or len(b) < 20:
                    continue
                tt = np.quantile(b, 0.80)
                f_ = np.mean(np.array(b) >= tt)
                if f_ > 0:
                    bs.append(np.mean(np.array(a) >= tt) / f_)
            lo, hi = np.percentile(bs, [2.5, 97.5]) if bs else (0, 0)
            flag = "  <-" if lo > 1.0 else ""
            print(f"    {key:<10}{np.median(xp):>10.2f}{np.median(xf):>10.2f}"
                  f"{lr:>13.2f}{f'[{lo:.2f}, {hi:.2f}]':>20}{flag}")
        print()


if __name__ == "__main__":
    main()
