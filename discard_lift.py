"""Does cleaning the POSITIVE labels raise mb34's measured LR?

The 2026-10-26 definition work removed two kinds of label from the funnel:
  - already-public deals  (Rule 425 chatter months after an announcement)
  - 8-Ks with no qualifying price move

If those were genuinely undetectable - nothing to front-run, because the news
was already out - then they were noise in the TARGET, and mb34 was being graded
on windows where no signal could exist. Removing them should RAISE the measured
LR. If it does not, the cleanup only changed the bookkeeping.

The panel's positives come from events_any.py, which is already gap-first, so
the "no price move" category cannot be present. The testable one is
ALREADY-PUBLIC DEALS, which entered through events_tradeable.json (199 past M&A
targets) with no requirement that the anchor be the announcement.

Design, per research-protocol.md:
  LIQUIDITY CONTROL  both groups restricted to names appearing in each
  PAIRED BOOTSTRAP   both LRs computed on the SAME resample, difference taken.
                     Two LRs with overlapping CIs is not a comparison.
  NULL TEST          dropping positives at random, in the same number, to see
                     what the lift would be from shrinking the sample alone.
                     This is the one that matters: fewer positives make LR
                     noisier and can raise it by accident.

Usage:  python3.12 study/spoor/discard_lift.py
"""
import csv
import json
import pathlib
from collections import defaultdict
from datetime import date, timedelta

import numpy as np

H = pathlib.Path(__file__).parent
D = H / "data"
SIG_MNY, MIN_VOL = 1.12, 1000
DEAL_QUIET = 180
MERGER = {"425", "PREM14A", "DEFM14A", "SC 14D9", "SC 13E3", "PREM14C",
          "DEFM14C", "SC TO-T"}
iso = lambda s: date(*map(int, s.split("-")))


def already_public(fil, sym, d):
    """a merger filing existed in the DEAL_QUIET days before the anchor"""
    try:
        a = iso(d)
    except ValueError:
        return False
    lo = (a - timedelta(days=DEAL_QUIET)).isoformat()
    for f in fil.get(sym, []):
        if len(f) < 3 or not f[2]:
            continue
        if str(f[0]).strip() in MERGER and lo <= f[2] < d:
            return True
    return False


def lr_at(x, y, fpr=0.05):
    fk = x[y == 0]
    if y.sum() < 5 or len(fk) < 12:
        return np.nan
    t = np.quantile(fk, 1 - fpr)
    return (x[y == 1] >= t).mean() / max((fk >= t).mean(), 1e-9)


def main():
    fil = json.loads((D / "filings.json").read_text())
    vol, far, items = defaultdict(float), defaultdict(float), {}
    with (H / "panel_mine.csv").open() as f:
        for r in csv.DictReader(f):
            try:
                v = float(r["volume"] or 0)
                m = float(r["moneyness"])
                dte = float(r["dte"])
                s = int(r["sessions_before"])
            except (TypeError, ValueError):
                continue
            if v <= 0 or dte < 7 or not (1 <= s <= 20):
                continue
            k = (r["group"], r["sym"], r["anchor"])
            items[k] = r.get("items", "")
            vol[k] += v
            if m >= SIG_MNY:
                far[k] += v

    rows = []
    for k, tv in vol.items():
        if tv < MIN_VOL:
            continue
        if k[0] == "POS" and "2.02" in str(items.get(k, "")):
            continue
        rows.append((k[0], k[1], k[2], far[k] / tv))

    pos_s = {s for g, s, _, _ in rows if g == "POS"}
    fake_s = {s for g, s, _, _ in rows if g == "FAKE"}
    both = pos_s & fake_s
    lc = [r for r in rows if r[1] in both]

    y = np.array([1 if g == "POS" else 0 for g, _, _, _ in lc])
    x = np.array([v for _, _, _, v in lc], float)
    stale = np.array([g == "POS" and already_public(fil, s, a)
                      for g, s, a, _ in lc])
    n_stale = int(stale.sum())
    n_pos = int(y.sum())
    print(f"  liquidity-controlled: {len(lc)} windows, {n_pos} positives")
    print(f"  positives whose anchor was an ALREADY-PUBLIC deal: "
          f"{n_stale} = {n_stale/max(n_pos,1):.1%}\n")
    if n_stale < 5:
        print("  too few to test - the panel's positives are mostly clean")
        return

    keep = ~stale
    lr_all = lr_at(x, y)
    lr_cln = lr_at(x[keep], y[keep])
    print(f"  {'':<26}{'positives':>11}{'LR@5%':>9}")
    print("  " + "-" * 48)
    print(f"  {'all positives':<26}{n_pos:>11}{lr_all:>9.2f}")
    print(f"  {'stale deals removed':<26}{n_pos-n_stale:>11}{lr_cln:>9.2f}")

    # PAIRED bootstrap of the difference, both on the same resample
    rng = np.random.default_rng(404)
    N = len(x)
    d = []
    for _ in range(4000):
        i = rng.integers(0, N, N)
        a = lr_at(x[i], y[i])
        kk = keep[i]
        b = lr_at(x[i][kk], y[i][kk])
        if np.isfinite(a) and np.isfinite(b):
            d.append(b - a)
    lo, hi = np.percentile(d, [2.5, 97.5])
    print(f"\n  LIFT from removing them: {lr_cln-lr_all:+.2f}  "
          f"95% CI [{lo:+.2f}, {hi:+.2f}]"
          f"   {'REAL' if lo > 0 else 'not distinguishable from zero'}")

    # NULL: drop the SAME NUMBER of positives at random
    nulls = []
    pos_idx = np.where(y == 1)[0]
    for _ in range(2000):
        drop = rng.choice(pos_idx, n_stale, replace=False)
        m = np.ones(N, bool)
        m[drop] = False
        v = lr_at(x[m], y[m])
        if np.isfinite(v):
            nulls.append(v - lr_all)
    nl, nh = np.percentile(nulls, [2.5, 97.5])
    print(f"  NULL - dropping {n_stale} positives AT RANDOM: "
          f"{np.mean(nulls):+.2f}  95% CI [{nl:+.2f}, {nh:+.2f}]")
    obs = lr_cln - lr_all
    p = float(np.mean(np.array(nulls) >= obs))
    print(f"  observed lift sits at the {100*(1-p):.0f}th percentile of the null"
          f"   (p = {p:.3f})")
    print(f"\n  -> {'the lift beats what shrinking the sample does by itself'
                   if p < 0.05 else
                   'indistinguishable from simply having fewer positives'}")


if __name__ == "__main__":
    main()
