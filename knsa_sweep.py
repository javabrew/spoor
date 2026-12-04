"""The KNSA forensics, run across every event window in the panel.

KNSA on 2026-10-27 gapped +22.1% and we missed it. The tape, read by hand,
showed six markers - all present, all before the event:

    volume regime break   1-16 contracts/day baseline -> 1,076 on 15 Oct (65x)
    one contract          1,031 of those 1,076 in a single line
    same strike, repeated C90 on the 15th, 16th, 22nd, 23rd, 26th
    bought the drawdowns  -7.8% -> bought 639; -4.9% -> bought 1,424
    real premium          moneyness 1.17 at $2.18-2.80, ~3% of spot
    took out the OI       1,031 contracts into open interest of 25 - 41x

The question this answers: are those markers general, or did they only look
compelling because we already knew the answer? Each is computed for every POS
and FAKE window and scored the same way - liquidity control, bootstrap by
NAME (windows on one name share an outcome), and the difference taken on the
same resample rather than comparing two intervals.

A marker earns its place only if its interval excludes 1.0 AFTER the liquidity
control, because the fake pool is drawn from names with deeper history and is
systematically more liquid than the event names.

WHAT THIS CANNOT SEE: the panel's POS windows are gap-selected, so every
positive here is a name that DID move. It measures which markers precede a
move, not how often a marker precedes nothing - that is what the FAKE leg
stands in for, and the fake pool was built with a 40-day guard around known
events, so it is cleaner than live but not the same as live.

Usage:  python3.12 study/spoor/knsa_sweep.py
"""
import csv
import pathlib
from collections import defaultdict

import numpy as np

H = pathlib.Path(__file__).parent
SIG_MNY, SIG_N, MIN_VOL = 1.12, 3, 1000


def main():
    # contract -> date -> (vol, oi, close, moneyness, spot, sessions_before)
    con = defaultdict(lambda: defaultdict(dict))
    items, spot_by = {}, defaultdict(dict)
    with (H / "panel_mine.csv").open() as f:
        for r in csv.DictReader(f):
            try:
                v = float(r["volume"] or 0)
                o = float(r["open_interest"] or 0)
                c = float(r["close"])
                m = float(r["moneyness"])
                sp = float(r["spot"])
                s = int(r["sessions_before"])
                d = float(r["dte"])
            except (TypeError, ValueError):
                continue
            if d < 7 or not (1 <= s <= 20):
                continue
            k = (r["group"], r["sym"], r["anchor"])
            items[k] = r.get("items", "")
            spot_by[k][s] = sp
            if v > 0:
                con[k][r["contract"]][s] = (v, o, c, m, sp)

    rows = []
    for k, cons in con.items():
        tot = sum(v for by in cons.values() for v, *_ in by.values())
        if tot < MIN_VOL:
            continue
        if k[0] == "POS" and "2.02" in str(items.get(k, "")):
            continue

        sig = sum(v for by in cons.values()
                  for s, (v, *_) in by.items() if s <= SIG_N)
        base = sum(v for by in cons.values()
                   for s, (v, *_) in by.items() if s > SIG_N)
        nb = max(len({s for by in cons.values() for s in by if s > SIG_N}), 1)
        ns = max(len({s for by in cons.values() for s in by if s <= SIG_N}), 1)
        regime = (sig / ns) / max(base / nb, 0.5)          # per-session ratio

        # biggest single contract-day: dollars, and volume vs PRIOR-session OI
        max_oi_mult, max_dollar, first_sess = 0.0, 0.0, 0
        for cname, by in cons.items():
            ss = sorted(by)                                 # ascending = newer
            for i, s in enumerate(ss):
                v, o, c, m, sp = by[s]
                if m < SIG_MNY:
                    continue
                d = v * c * 100
                if d > max_dollar:
                    max_dollar = d
                nxt = [x for x in ss if x > s]              # the PRIOR session
                if nxt:
                    poi = by[nxt[0]][1]
                    if poi > 0 and v / poi > max_oi_mult:
                        max_oi_mult = v / poi
                        first_sess = s
        # concentration: largest single contract's share of the window
        per = {c_: sum(v for v, *_ in by.values()) for c_, by in cons.items()}
        conc = max(per.values()) / tot if per else 0.0
        # volume bought on sessions where the stock FELL
        sp_s = spot_by[k]
        down = set()
        for s in sorted(sp_s):
            older = [x for x in sp_s if x > s]
            if older and sp_s[s] < sp_s[min(older)]:
                down.add(s)
        dv = sum(v for by in cons.values()
                 for s, (v, *_) in by.items() if s in down)
        rows.append(dict(y=1 if k[0] == "POS" else 0, sym=k[1],
                         regime=regime, oi_mult=max_oi_mult,
                         dollar=max_dollar, conc=conc,
                         down_share=dv / tot, first=float(first_sess),
                         tot=tot))

    A = rows
    pos_s = {r["sym"] for r in A if r["y"] == 1}
    fake_s = {r["sym"] for r in A if r["y"] == 0}
    both = pos_s & fake_s
    LC = [r for r in A if r["sym"] in both]
    print(f"  {len(A)} windows ({sum(r['y'] for r in A)} POS) -> "
          f"liquidity-controlled {len(LC)} ({sum(r['y'] for r in LC)} POS, "
          f"{len(both)} names)\n")

    marks = [("oi_mult", "took out the prior OI"),
             ("dollar", "biggest contract-day $"),
             ("regime", "volume regime break"),
             ("conc", "one contract dominates"),
             ("down_share", "bought the down days"),
             ("first", "signal arrived early")]
    y = np.array([r["y"] for r in LC])
    names = sorted({r["sym"] for r in LC})
    bysym = defaultdict(list)
    for r in LC:
        bysym[r["sym"]].append(r)
    rng = np.random.default_rng(404)

    def lr(sub, key, fpr=0.05):
        yy = np.array([r["y"] for r in sub])
        xx = np.array([r[key] for r in sub], float)
        fk = xx[yy == 0]
        if yy.sum() < 5 or len(fk) < 12:
            return np.nan
        t = np.quantile(fk, 1 - fpr)
        return (xx[yy == 1] >= t).mean() / max((fk >= t).mean(), 1e-9)

    print(f"  {'marker':<26}{'POS med':>10}{'FAKE med':>10}{'LR@5%':>8}"
          f"{'95% CI (by name)':>20}")
    print("  " + "-" * 76)
    out = []
    for key, lab in marks:
        pt = lr(LC, key)
        if not np.isfinite(pt):
            continue
        bs = []
        for _ in range(3000):
            pick = rng.choice(names, len(names), replace=True)
            sub = [r for s in pick for r in bysym[s]]
            v = lr(sub, key)
            if np.isfinite(v):
                bs.append(v)
        lo, hi = np.percentile(bs, [2.5, 97.5])
        pm = np.median([r[key] for r in LC if r["y"] == 1])
        fm = np.median([r[key] for r in LC if r["y"] == 0])
        out.append((lo, pt, hi, lab, key))
        print(f"  {lab:<26}{pm:>10.2f}{fm:>10.2f}{pt:>8.2f}"
              f"{f'[{lo:.2f}, {hi:.2f}]':>20}"
              f"{'  SURVIVES' if lo > 1 else ''}")
    surv = [o for o in out if o[0] > 1]
    print(f"\n  {len(surv)} of {len(out)} markers have an interval above 1.0. "
          f"At 5%, ~{0.05*len(out):.1f} would pass by chance.")
    if surv:
        print(f"  survivors: {', '.join(o[3] for o in surv)}")


if __name__ == "__main__":
    main()
