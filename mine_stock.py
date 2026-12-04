"""Stock action, generated mechanically and folded in alongside the option tape.

Why this matters more than it looked. mb34 - the far-OTM volume share - decayed
from LR 3.47 pooled to 2.69 in 2026, while the plain 20-session stock return
went the other way, 3.47 to 3.77. The user's explanation fits: a growing
population buying far-OTM calls adds noise to the OPTION channel, because
anyone can buy a call for pennies. It cannot add pre-announcement STOCK drift,
which requires someone actually accumulating shares. The cheap-to-pollute
channel got polluted; the expensive one did not.

An earlier attempt (mine3.py) reported stock features as non-replicating, AUC
0.726 falling to 0.593. That used volume spikes, close-in-range and absorption
WITHOUT the option-volume floor, so it was measured on windows where the share
statistics are not estimable. This rebuilds the stock side properly:

  RETURNS      over 1, 3, 5, 10, 20 sessions, and within each session block,
               so "drift" is separated from "a single jump"
  VOLUME       share-volume spike recent vs baseline, dollar volume, and the
               split between up-day and down-day volume (accumulation)
  RANGE        where the close sits in the day's range - buying pressure that
               a close-only series cannot see
  VOLATILITY   realised vol by block, and the ratio between blocks
  STRUCTURE    share of up days, longest up run, distance from the 20-session
               high, overnight gap behaviour
  JOINT        option volume divided by share volume, which is the dealer-hedge
               footprint, and the correlation between the two series

All features use sessions 1-20 only - never the anchor or after - so there is
no look-ahead. Evaluated on windows with >= 1000 option contracts, which is
where mb34 is estimable, and reported pooled AND 2026-only because the regime
is visibly shifting.

Usage:  python3.12 study/spoor/mine_stock.py
"""
import csv
import json
import math
import pathlib
import sys
from collections import defaultdict

import numpy as np

H = pathlib.Path(__file__).parent
D = H / "data"
BLOCKS = [(1, 3), (4, 6), (7, 10), (11, 20)]
LO, CUT, HI = 0.80, 1.12, 1.60
MIN_OPT_VOL = 1000


def stock_feats(bars):
    """bars ordered session 20 -> 1, each [close, volume, high, low, open]."""
    f = {}
    b = [x for x in bars if x and x[0]]
    if len(b) < 12:
        return f
    cl = np.array([x[0] for x in b], float)
    vo = np.array([x[1] if x[1] else np.nan for x in b], float)
    hi = np.array([x[2] if x[2] else np.nan for x in b], float)
    lo = np.array([x[3] if x[3] else np.nan for x in b], float)
    op = np.array([x[4] if x[4] else np.nan for x in b], float)
    n = len(cl)
    # returns over horizons, measured back from the last pre-event session
    for k in (1, 3, 5, 10, 20):
        if n > k:
            f[f"ret{k}"] = float(cl[-1] / cl[-1 - k] - 1)
    # return inside each session block
    for i, (a, z) in enumerate(BLOCKS):
        if n >= z:
            lo_i, hi_i = n - z, n - a
            if hi_i > lo_i:
                f[f"bret{i}"] = float(cl[hi_i] / cl[lo_i] - 1)
    r = np.diff(np.log(cl))
    f["up_share"] = float((r > 0).mean())
    run = best = 0
    for x in r:
        run = run + 1 if x > 0 else 0
        best = max(best, run)
    f["up_run"] = float(best)
    f["from_high"] = float(cl[-1] / np.max(cl) - 1)
    f["from_low"] = float(cl[-1] / np.min(cl) - 1)
    # volume
    if np.isfinite(vo).sum() >= 10:
        sig, base = vo[-3:], vo[:-3]
        if np.nanmean(base) > 0:
            f["svol_spike"] = float(np.nanmean(sig) / np.nanmean(base))
        f["svol_log"] = float(math.log10(np.nanmean(vo) + 1))
        f["dollar_log"] = float(math.log10(np.nanmean(vo * cl) + 1))
        up = r > 0
        vu, vd = vo[1:][up], vo[1:][~up]
        if np.nansum(vo[1:]) > 0:
            f["vol_on_up"] = float(np.nansum(vu) / np.nansum(vo[1:]))
        for i, (a, z) in enumerate(BLOCKS):
            if n >= z:
                seg = vo[n - z:n - a + 1]
                if np.isfinite(seg).any() and np.nanmean(vo) > 0:
                    f[f"bvol{i}"] = float(np.nanmean(seg) / np.nanmean(vo))
    # range / buying pressure
    rng = hi - lo
    with np.errstate(invalid="ignore", divide="ignore"):
        pos = np.where(rng > 0, (cl - lo) / rng, np.nan)
        gap = np.where(cl[:-1] > 0, op[1:] / cl[:-1] - 1, np.nan)
    if np.isfinite(pos).sum() >= 8:
        f["close_in_range"] = float(np.nanmean(pos))
        f["cir_last3"] = float(np.nanmean(pos[-3:]))
        f["cir_trend"] = float(np.nanmean(pos[-6:]) - np.nanmean(pos[:-6]))
    if np.isfinite(gap).sum() >= 8:
        f["gap_mean"] = float(np.nanmean(gap))
        f["gap_up_share"] = float(np.nanmean(gap > 0))
    # volatility by block and the ratio between early and late
    def rv(seg):
        if len(seg) < 4:
            return np.nan
        rr = np.diff(np.log(seg))
        return float(np.std(rr, ddof=1) * math.sqrt(252)) if len(rr) > 2 else np.nan
    for i, (a, z) in enumerate(BLOCKS):
        if n >= z:
            f[f"brv{i}"] = rv(cl[n - z:n - a + 1])
    if f.get("brv0") and f.get("brv3") and f["brv3"] > 0:
        f["rv_ratio"] = f["brv0"] / f["brv3"]
    return f


def main():
    eq = json.loads((D / "equity_daily.json").read_text())
    num = defaultdict(float); den = defaultdict(float)
    optvol = defaultdict(float)
    dts = defaultdict(dict); items = {}
    with (H / "panel_mine.csv").open() as f:
        for r in csv.DictReader(f):
            try:
                m = float(r["moneyness"]); v = float(r["volume"] or 0)
                d = int(r["dte"]); s = int(r["sessions_before"])
            except (TypeError, ValueError):
                continue
            if v <= 0 or d < 7 or not (1 <= s <= 20):
                continue
            k = (r["group"], r["sym"], r["anchor"])
            items[k] = r.get("items", "")
            dts[k][s] = r["date"]
            optvol[k] += v
            if LO <= m < HI:
                den[k] += v
                if m >= CUT:
                    num[k] += v
    recs = []
    for k in den:
        if optvol[k] < MIN_OPT_VOL or den[k] <= 0:
            continue
        if k[0] == "POS" and "2.02" in str(items.get(k, "")):
            continue
        order = [dts[k].get(s) for s in range(20, 0, -1)]
        bars = [eq.get(k[1], {}).get(d) if d else None for d in order]
        sf = stock_feats(bars)
        if not sf:
            continue
        sf["mb34"] = num[k] / den[k]
        # joint: option volume per share traded
        sv = [x[1] for x in bars if x and x[1]]
        if sv:
            sf["opt_per_share"] = optvol[k] * 100 / max(np.mean(sv), 1.0)
        sf.update(y=1 if k[0] == "POS" else 0, anchor=k[2], sym=k[1])
        recs.append(sf)
    import pandas as pd
    A = pd.DataFrame(recs)
    cols = [c for c in A.columns if c not in ("y", "anchor", "sym")]
    A[cols] = A[cols].replace([np.inf, -np.inf], np.nan)
    A[cols] = A[cols].fillna(A[cols].median())
    y = A.y.values
    print(f"  {len(A)} windows, {int(y.sum())} positives, "
          f"{len(cols)} features ({sum(1 for c in cols if c!='mb34')} stock + mb34)")
    print(f"  option-volume floor {MIN_OPT_VOL}\n")
    rng = np.random.default_rng(8181)
    m26 = A.anchor.astype(str).str.startswith("2026").values

    def lr(s, yy, fpr):
        fk = s[yy == 0]
        if yy.sum() < 5 or len(fk) < 12:
            return np.nan
        t = np.quantile(fk, 1 - fpr)
        return ((s[yy == 1] >= t).mean()) / max((fk >= t).mean(), 1e-9)

    out = []
    n = len(A)
    for c in cols:
        v = A[c].values.astype(float)
        # orient on the POOLED sample, then read both periods
        if lr(v, y, 0.14) < lr(-v, y, 0.14):
            v = -v
        p5 = lr(v, y, 0.05)
        if not np.isfinite(p5):
            continue
        bs = np.array([lr(v[i], y[i], 0.05)
                       for i in (rng.integers(0, n, n) for _ in range(400))], float)
        bs = bs[np.isfinite(bs)]
        if len(bs) < 80:
            continue
        lo_, hi_ = np.percentile(bs, [2.5, 97.5])
        out.append((lo_, p5, hi_, lr(v, y, 0.14), lr(v[m26], y[m26], 0.05), c))
    out.sort(reverse=True)
    print(f"  RANKED BY THE LOWER BOUND of the 95% interval at a 5% FPR")
    print(f"  {'feature':<16}{'LR@14%':>9}{'LR@5%':>8}{'95% CI':>15}"
          f"{'2026 LR@5%':>12}")
    print("  " + "-" * 62)
    for lo_, p5, hi_, p14, p26, c in out[:16]:
        print(f"  {c:<16}{p14:>9.2f}{p5:>8.2f}{f'{lo_:.2f}-{hi_:.2f}':>15}"
              f"{p26:>12.2f}")
    survivors = [o for o in out if o[0] > 1.0]
    print(f"\n  {len(survivors)} of {len(out)} have a lower bound above 1.0"
          f"   (chance at a 95% interval: ~{0.025*len(out):.0f})")


if __name__ == "__main__":
    main()
