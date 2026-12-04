"""The 220-rule, re-measured on SURPRISE events only.

Scope set 2026-10-28: *"So for now we only work on surprise EVENTS, no
earnings, etc"*. Everything measured before that instruction POOLED earnings
and surprises, including the LR 2.04 / 1.87 / 1.79 that justified moving
production to the 220-name operating point this morning. That number has never
been measured on surprise alone, so it is re-run here before anything is built
on top of it.

THE RULE, exactly as scan2.py now fires:
    (PRINT blatant >= $10,000 in one contract-day at moneyness >= 1.12 inside
     the signal window, volume >= 2x PRIOR-session OI or any volume if that OI
     was zero)
  OR (BUILD ACC = cumulative contract volume / window-start OI >= 498)
  OR (REACH otm_share >= 0.50 on >= 200 contracts)
  AND otm_share >= OTM_FLOOR 0.40 on every path
SURGE (voi) is retired.

CLASSIFIER: 8-K item 2.02 (earnings release) or 5.07 (shareholder vote) ->
SCHEDULED. Everything else -> SURPRISE.

The controls are the SAME pool for both classes - a control window has no event
and therefore no class - so the control rate is shared and only recall differs.
Liquidity control and the bootstrap are applied within each class separately,
because the set of names differs.

Usage:  python3.12 study/spoor/rule_by_class.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv
import json
import pathlib
from collections import defaultdict

import numpy as np

H = pathlib.Path(SPOOR_HOME)
D = H / "data"
SIG_MNY, SIG_N, MIN_GAP = 1.12, 3, 0.10
ACC_MIN, BLATANT_MIN = 498, 10_000
RESCUE_OTM, RESCUE_VOL, OTM_FLOOR = 0.50, 200, 0.40


def scheduled(v):
    return bool(set(str(v).replace("|", ",").split(",")) & {"2.02", "5.07"})


def fires(cons, lead):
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


def main():
    gap = {}
    for r in json.loads((D / "events_any.json").read_text()):
        if r.get("gap"):
            gap[(r["sym"], r["date"])] = float(r["gap"])
    win = defaultdict(lambda: defaultdict(dict))
    kind = {}
    for r in csv.DictReader((H / "panel_mine.csv").open()):
        try:
            v = float(r["volume"] or 0); o = float(r["open_interest"] or 0)
            c = float(r["close"]); m = float(r["moneyness"])
            s = int(r["sessions_before"]); dte = float(r["dte"])
        except (TypeError, ValueError):
            continue
        if dte < 7 or not (0 <= s <= 20):
            continue
        w = (r["group"], r["sym"], r["anchor"])
        kind.setdefault(w, r.get("items", ""))
        win[w][r["contract"]][s] = (v, o, c, m)

    Pall = [w for w in win if w[0] == "POS" and gap.get((w[1], w[2]), 0) >= MIN_GAP]
    Fall = [w for w in win if w[0] == "FAKE"]
    rng = np.random.default_rng(2810)
    print(f"\n  {'class':<12}{'lead':>5}{'events':>8}{'ctrls':>7}{'names':>7}"
          f"{'recall':>8}{'ctrl':>7}{'LR':>7}{'95% CI by name':>18}")
    print("  " + "-" * 86)
    for label, sel in (("POOLED", None), ("SURPRISE", False), ("SCHEDULED", True)):
        for lead in (1, 5, 10):
            P = Pall if sel is None else [w for w in Pall
                                         if scheduled(kind.get(w, "")) == sel]
            both = {w[1] for w in P} & {w[1] for w in Fall}
            P = [w for w in P if w[1] in both]
            F = [w for w in Fall if w[1] in both]
            if len(P) < 25:
                print(f"  {label:<12}{lead:>5}{len(P):>8}   too few"); continue
            rp = np.array([fires(win[w], lead) for w in P])
            rf = np.array([fires(win[w], lead) for w in F])
            names = sorted({w[1] for w in P + F})
            byn = defaultdict(lambda: ([], []))
            for w, x in zip(P, rp):
                byn[w[1]][0].append(x)
            for w, x in zip(F, rf):
                byn[w[1]][1].append(x)
            bs = []
            for _ in range(2000):
                pick = rng.choice(names, len(names), replace=True)
                a = np.array([t for s in pick for t in byn[s][0]])
                b = np.array([t for s in pick for t in byn[s][1]])
                if len(a) < 15 or len(b) < 15 or b.mean() == 0:
                    continue
                bs.append(a.mean() / b.mean())
            lo, hi = np.percentile(bs, [2.5, 97.5]) if bs else (np.nan, np.nan)
            lr = rp.mean() / rf.mean() if rf.mean() else float("nan")
            print(f"  {label:<12}{lead:>5}{len(P):>8}{len(F):>7}{len(names):>7}"
                  f"{rp.mean():>8.0%}{rf.mean():>7.0%}{lr:>7.2f}"
                  f"{f'[{lo:.2f}, {hi:.2f}]':>18}"
                  f"{'  <-' if lo > 1 else ''}")
        print()


if __name__ == "__main__":
    main()
