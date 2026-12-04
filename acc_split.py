"""Split ACC into its two units and calibrate a bar for each. Measure only.

ACC is cumulative volume in one contract / that contract's open interest at the
START of the window, with the denominator floored at 1. Measured 2026-10-28 on
the 220 live fires, that floor means the column holds TWO DIFFERENT UNITS:

    window-start OI == 0    164  (74.5%)   ACC == raw contract volume
    window-start OI 1-9      14  ( 6.4%)   ACC inflated 10x or more
    window-start OI >= 10    42  (19.1%)   ACC is a real multiple

One threshold, ACC_MIN = 498, is applied to both. The evidence that this costs
something: correlation of ACC with the open interest actually CREATED over the
window is 0.766 in the zero-OI branch and 0.745 in the ratio branch, but only
0.477 pooled. Mixing incompatible scales into one column destroys information.

NOT a claim that the zero-OI branch is broken - it is the CLEANER of the two.
A contract starting at zero OI cannot be closed into, so its volume is almost
necessarily new positioning: 76% of volume becomes open interest and only 4% of
those names end the window with less than they started. The ratio branch runs
48% and 12%. The problem is the shared threshold, not the branch.

    ACC_RATIO   start OI >= OI_FLOOR   cumulative volume / start OI
    ACC_NEW     start OI <  OI_FLOOR   cumulative volume, in contracts

OI_FLOOR is 10, not 0, because a ratio against an open interest of 3 is noise.

Each bar is set where it fires on TARGET_FPR of CONTROL windows - the same rate
PRINT and REACH were calibrated to, so the branches stay comparable. Then the
split BUILD is compared against the single-threshold version it would replace,
and the whole 220-rule is re-measured to check nothing moved.

SHIP ONLY IF THE SPLIT BEATS ACC_MIN = 498. If it does not, the honest finding
is that the naming was wrong and the behaviour was fine.

Usage:  python3.12 study/spoor/acc_split.py [lead]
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
import sys
from collections import defaultdict

import numpy as np

H = pathlib.Path(SPOOR_HOME)
D = H / "data"
SIG_MNY, SIG_N, MIN_GAP = 1.12, 3, 0.10
OI_FLOOR, TARGET_FPR = 10.0, 0.20
ACC_MIN_OLD, BLATANT_MIN = 498, 10_000
RESCUE_OTM, RESCUE_VOL, OTM_FLOOR = 0.50, 200, 0.40


def load():
    gap = {}
    for r in json.loads((D / "events_any.json").read_text()):
        if r.get("gap"):
            gap[(r["sym"], r["date"])] = float(r["gap"])
    win = defaultdict(lambda: defaultdict(dict))
    for r in csv.DictReader((H / "panel_mine.csv").open()):
        try:
            v = float(r["volume"] or 0); o = float(r["open_interest"] or 0)
            c = float(r["close"]); m = float(r["moneyness"])
            s = int(r["sessions_before"]); dte = float(r["dte"])
        except (TypeError, ValueError):
            continue
        if dte < 7 or not (0 <= s <= 20):
            continue
        win[(r["group"], r["sym"], r["anchor"])][r["contract"]][s] = (v, o, c, m)
    return win, gap


def feats(cons, lead):
    """everything BUILD and the full rule need, in one pass"""
    acc_old = acc_ratio = acc_new = 0.0
    bl = tot = otm = 0.0
    for con, by in cons.items():
        ss = sorted([s for s in by if s >= lead])   # ss[0] newest, ss[-1] oldest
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
        if len(ss) < 2 or by[ss[0]][3] < SIG_MNY:
            continue
        cum = sum(by[s][0] for s in ss)
        if cum <= 0:
            continue
        oi0 = by[ss[-1]][1]
        acc_old = max(acc_old, cum / max(oi0, 1.0))
        if oi0 >= OI_FLOOR:
            acc_ratio = max(acc_ratio, cum / oi0)
        else:
            acc_new = max(acc_new, cum)
    return dict(acc_old=acc_old, acc_ratio=acc_ratio, acc_new=acc_new,
                bl=bl, otm_share=otm / max(tot, 1.0), tot=tot)


def boot(P, F, fn, names, rng, n=2000):
    rp = np.array([fn(x) for x in P], float)
    rf = np.array([fn(x) for x in F], float)
    byn = defaultdict(lambda: ([], []))
    for (k, _), x in zip(P_keys, rp):
        byn[k][0].append(x)
    for (k, _), x in zip(F_keys, rf):
        byn[k][1].append(x)
    bs = []
    for _ in range(n):
        pick = rng.choice(names, len(names), replace=True)
        a = np.array([t for s in pick for t in byn[s][0]])
        b = np.array([t for s in pick for t in byn[s][1]])
        if len(a) < 15 or len(b) < 15 or b.mean() == 0:
            continue
        bs.append(a.mean() / b.mean())
    lo, hi = np.percentile(bs, [2.5, 97.5]) if bs else (np.nan, np.nan)
    lr = rp.mean() / rf.mean() if rf.mean() else float("nan")
    return rp.mean(), rf.mean(), lr, lo, hi


if __name__ == "__main__":
    lead = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    win, gap = load()
    Pw = [w for w in win if w[0] == "POS" and gap.get((w[1], w[2]), 0) >= MIN_GAP]
    Fw = [w for w in win if w[0] == "FAKE"]
    both = {w[1] for w in Pw} & {w[1] for w in Fw}
    Pw = [w for w in Pw if w[1] in both]
    Fw = [w for w in Fw if w[1] in both]
    P = [feats(win[w], lead) for w in Pw]
    F = [feats(win[w], lead) for w in Fw]
    P_keys = [(w[1], w[2]) for w in Pw]
    F_keys = [(w[1], w[2]) for w in Fw]
    names = sorted({w[1] for w in Pw + Fw})
    rng = np.random.default_rng(2810)
    print(f"\n  LEAD {lead}   {len(P)} events, {len(F)} controls, "
          f"{len(names)} names, liquidity-controlled")

    # STEP 1 - bars at TARGET_FPR of controls, per branch
    print(f"\n  STEP 1  bars set where each fires on {TARGET_FPR:.0%} of CONTROLS")
    bars = {}
    for key in ("acc_old", "acc_ratio", "acc_new"):
        b = np.array([x[key] for x in F], float)
        nz = b[b > 0]
        t = float(np.quantile(nz, 1 - TARGET_FPR / (len(nz) / len(b)))) \
            if len(nz) and TARGET_FPR * len(b) < len(nz) else float(np.quantile(b, 1 - TARGET_FPR))
        bars[key] = t
        print(f"    {key:<11} bar {t:>12,.0f}   "
              f"(controls with a non-zero value: {len(nz)}/{len(b)})")

    # STEP 2 - each branch alone
    print(f"\n  STEP 2  each branch alone")
    print(f"    {'rule':<34}{'recall':>8}{'ctrl':>7}{'LR':>7}{'95% CI':>18}")
    print("    " + "-" * 74)
    for key, lab in (("acc_old", f"ACC_MIN = {ACC_MIN_OLD} (current)"),
                     ("acc_ratio", f"ACC_RATIO >= {bars['acc_ratio']:,.0f}"),
                     ("acc_new", f"ACC_NEW >= {bars['acc_new']:,.0f}")):
        t = ACC_MIN_OLD if key == "acc_old" else bars[key]
        r, f_, lr, lo, hi = boot(P, F, lambda x, k=key, tt=t: x[k] >= tt, names, rng)
        print(f"    {lab:<34}{r:>8.0%}{f_:>7.0%}{lr:>7.2f}"
              f"{f'[{lo:.2f}, {hi:.2f}]':>18}{'  <-' if lo > 1 else ''}")

    # STEP 3 - split BUILD vs single-threshold BUILD
    print(f"\n  STEP 3  BUILD as a whole")
    print(f"    {'rule':<34}{'recall':>8}{'ctrl':>7}{'LR':>7}{'95% CI':>18}")
    print("    " + "-" * 74)
    splitC = lambda x: (x["acc_ratio"] >= bars["acc_ratio"]
                        or x["acc_new"] >= bars["acc_new"])
    for lab, fn in ((f"CURRENT  acc >= {ACC_MIN_OLD}",
                     lambda x: x["acc_old"] >= ACC_MIN_OLD),
                    ("SPLIT    ratio OR new", splitC)):
        r, f_, lr, lo, hi = boot(P, F, fn, names, rng)
        print(f"    {lab:<34}{r:>8.0%}{f_:>7.0%}{lr:>7.2f}"
              f"{f'[{lo:.2f}, {hi:.2f}]':>18}{'  <-' if lo > 1 else ''}")

    # STEP 4 - the whole 220-rule, both ways
    print(f"\n  STEP 4  the FULL rule (B or C or D) and otm_share >= {OTM_FLOOR}")
    print(f"    {'rule':<34}{'recall':>8}{'ctrl':>7}{'LR':>7}{'95% CI':>18}")
    print("    " + "-" * 74)
    def full(x, c_fn):
        return ((x["bl"] >= BLATANT_MIN or c_fn(x)
                 or (x["otm_share"] >= RESCUE_OTM and x["tot"] >= RESCUE_VOL))
                and x["otm_share"] >= OTM_FLOOR)
    for lab, cfn in (("CURRENT  BUILD = acc >= 498",
                      lambda x: x["acc_old"] >= ACC_MIN_OLD),
                     ("SPLIT    BUILD = ratio OR new", splitC)):
        r, f_, lr, lo, hi = boot(P, F, lambda x, c=cfn: full(x, c), names, rng)
        print(f"    {lab:<34}{r:>8.0%}{f_:>7.0%}{lr:>7.2f}"
              f"{f'[{lo:.2f}, {hi:.2f}]':>18}{'  <-' if lo > 1 else ''}")
    print()
