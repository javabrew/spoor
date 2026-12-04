"""Committed premium, SCHEDULED and SURPRISE scored separately.

Asked 2026-10-28: *"a single 5K footprint is fine as long as footprints add
up"*, then *"We need to separate scheduled from surprise COMPLETELY. Scheduled
is a different animal."*

Every dollar measure in the screen so far has been a SINGLE print:
  BLATANT_MIN   dollars in ONE contract on ONE day, 68th percentile of all
                contract-days, and on its own it selects opening trades WORSE
                than baseline (10% vs 17%).
  tradeable_usd the 3-strike bracket on the 3 signal sessions only.
Neither adds up a campaign. Somebody building over eleven sessions in $5,000
clips commits $55,000 and shows up in neither.

  CUM_USD    total premium over every contract-day at moneyness >= SIG_MNY,
             from `lead` back to the start of the window. What was spent, as
             visible at the moment we must decide.
  PEAK_USD   the largest single contract-day in the same span - what
             BLATANT_MIN looks at, for comparison.
  N_DAYS     contract-days carrying any OTM premium.

WHY THE SPLIT IS MANDATORY FOR A DOLLAR FEATURE. Premium is volume x price. For
a scheduled event everyone knows the date, so implied vol and therefore price
rise mechanically with no informed activity at all. A surprise has no such ramp,
so elevated premium there is not explainable that way. Pooled, the earnings IV
ramp masquerades as informed money. This supersedes the note elsewhere that
excluding earnings "was never evidence-based" - that rested on mb34 separating
both classes equally, which says nothing about a DOLLAR feature's confound.

CLASSIFIER: 8-K item 2.02 is the earnings release -> SCHEDULED. Item 5.07, a
shareholder vote, is a known date -> SCHEDULED. Everything else -> SURPRISE.
On 634 POS windows with a 10%+ gap: 382 surprise (60%), 229 earnings (36%),
23 votes (4%). An earlier claim in this session that 72% was earnings was WRONG.
Control pool checked: only 0.6% of 1,394 FAKE windows carry a 15%+ earnings gap
within 30 days after their anchor, so controls do not carry their own IV ramp.

WHAT THIS CANNOT SEE: direction. Premium spent is unsigned - it counts money
that changed hands, not money that went long.

Usage:  python3.12 study/spoor/cumusd.py [lead]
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
SIG_MNY, MIN_GAP = 1.12, 0.10
EDGES = [0, 10_000, 50_000, 200_000, 1_000_000, 5_000_000, np.inf]


def scheduled(v):
    return bool(set(str(v).replace("|", ",").split(",")) & {"2.02", "5.07"})


def score(P, F, agg, label, rng):
    both = {w[1] for w in P} & {w[1] for w in F}
    P = [w for w in P if w[1] in both]
    F = [w for w in F if w[1] in both]
    names = sorted({w[1] for w in P + F})
    print(f"\n  == {label} ==   {len(P)} events, {len(F)} controls, "
          f"{len(names)} names, liquidity-controlled")
    if len(P) < 25 or len(F) < 25:
        print("     sample too small to score."); return
    print(f"     {'feature':<11}{'POS med':>13}{'FAKE med':>13}{'AUC':>8}"
          f"{'95% CI by name':>20}")
    print("     " + "-" * 64)
    for key, i in (("CUM_USD", 0), ("PEAK_USD", 1), ("N_DAYS", 2)):
        a = np.array([agg[w][i] for w in P], float)
        b = np.array([agg[w][i] for w in F], float)
        auc = (np.mean(a[:, None] > b[None, :])
               + 0.5 * np.mean(a[:, None] == b[None, :]))
        byn = defaultdict(lambda: ([], []))
        for w in P:
            byn[w[1]][0].append(agg[w][i])
        for w in F:
            byn[w[1]][1].append(agg[w][i])
        bs = []
        for _ in range(3000):
            pick = rng.choice(names, len(names), replace=True)
            x = np.array([t for s in pick for t in byn[s][0]], float)
            y = np.array([t for s in pick for t in byn[s][1]], float)
            if len(x) < 15 or len(y) < 15:
                continue
            bs.append(np.mean(x[:, None] > y[None, :])
                      + 0.5 * np.mean(x[:, None] == y[None, :]))
        lo, hi = np.percentile(bs, [2.5, 97.5]) if bs else (np.nan, np.nan)
        print(f"     {key:<11}{np.median(a):>13,.0f}{np.median(b):>13,.0f}"
              f"{auc:>8.3f}{f'[{lo:.3f}, {hi:.3f}]':>20}"
              f"{'  <-' if lo > 0.50 else ''}")
    allw = P + F
    y = np.array([1 if w[0] == "POS" else 0 for w in allw])
    t = np.array([agg[w][0] for w in allw], float)
    base = y.mean()
    print(f"\n     event share by CUM_USD bucket  (base {base:.0%})")
    print(f"     {'cumulative premium':<26}{'n':>6}{'ev':>5}{'share':>8}{'LR':>7}")
    print("     " + "-" * 52)
    for j in range(len(EDGES) - 1):
        m = (t >= EDGES[j]) & (t < EDGES[j + 1])
        if m.sum() < 5:
            continue
        hi_s = "inf" if EDGES[j + 1] == np.inf else f"${EDGES[j+1]:,.0f}"
        print(f"     ${EDGES[j]:>10,.0f} - {hi_s:<12}{m.sum():>6}{y[m].sum():>5}"
              f"{y[m].mean():>8.0%}{y[m].mean()/base:>7.2f}")


def main():
    lead = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    gap = {}
    for r in json.loads((D / "events_any.json").read_text()):
        if r.get("gap"):
            gap[(r["sym"], r["date"])] = float(r["gap"])
    agg = defaultdict(lambda: [0.0, 0.0, 0])
    kind = {}
    for r in csv.DictReader((H / "panel_mine.csv").open()):
        try:
            v = float(r["volume"] or 0); c = float(r["close"])
            m = float(r["moneyness"]); s = int(r["sessions_before"])
            dte = float(r["dte"])
        except (TypeError, ValueError):
            continue
        w = (r["group"], r["sym"], r["anchor"])
        kind.setdefault(w, r.get("items", ""))
        if dte < 7 or not (lead <= s <= 20) or m < SIG_MNY or v <= 0 or c <= 0:
            continue
        usd = v * c * 100
        a = agg[w]
        a[0] += usd
        a[1] = max(a[1], usd)
        a[2] += 1
    Pall = [w for w in agg if w[0] == "POS" and gap.get((w[1], w[2]), 0) >= MIN_GAP]
    F = [w for w in agg if w[0] == "FAKE"]
    print(f"\n  LEAD {lead}   premium summed over sessions {lead}-20, "
          f"moneyness >= {SIG_MNY}")
    rng = np.random.default_rng(1028)
    score([w for w in Pall if not scheduled(kind.get(w, ""))], F, agg,
          "SURPRISE", rng)
    score([w for w in Pall if scheduled(kind.get(w, ""))], F, agg,
          "SCHEDULED", rng)
    print()


if __name__ == "__main__":
    main()
