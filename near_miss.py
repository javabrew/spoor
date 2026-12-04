"""How do NEAR-MISSES perform? Do windows just below the cut carry signal?

The question behind it: if a name sits at the 76th percentile when the cut is at
the 86th, is that a threshold we are leaving money on, or is it indistinguishable
from the 40th? ASST on 2026-10-26 sat at the 76th and its "event" turned out to
be a dilutive share offering - so the near-miss band needs measuring, not
anecdotes.

Method: rank every window by mb34, split into percentile bands, and report the
POS rate in each. A threshold is worth moving only if the band immediately below
it is ENRICHED relative to the bottom of the distribution.

Three controls, all mandatory (research-protocol.md):
  LIQUIDITY   both groups restricted to names appearing in each. The fake pool
              is drawn from names with deep price history and is more liquid
              than the event names; this control has killed more artifacts here
              than anything else.
  EARNINGS    2.02 positives dropped. Earnings is the control, not the signal.
  BOOTSTRAP   the DIFFERENCE between the near-miss band and the bottom band is
              resampled directly. Two overlapping CIs are not a comparison.

WHAT THIS CANNOT SEE: the gate. Every window here already cleared collection
and has a usable chain, so it says nothing about the 7-of-14 events lost at the
liquidity floors. It answers only "among names we DID measure, is just-below-
the-cut different from far-below".

Usage:  python3.12 study/spoor/near_miss.py
"""
import csv
import pathlib
from collections import defaultdict

import numpy as np

H = pathlib.Path(__file__).parent
SIG_MNY = 1.12          # the data's own 60th-percentile edge
MIN_VOL = 1000          # mb34 is a SHARE; below this it is not estimable
BANDS = [(0.0, 0.50, "bottom half"), (0.50, 0.70, "50-70th"),
         (0.70, 0.80, "70-80th"), (0.80, 0.86, "80-86th  NEAR MISS"),
         (0.86, 1.01, "86th+    FIRES")]


def main():
    vol = defaultdict(float)
    far = defaultdict(float)
    items = {}
    with (H / "panel_mine.csv").open() as f:
        for r in csv.DictReader(f):
            try:
                v = float(r["volume"] or 0)
                m = float(r["moneyness"])
                d = float(r["dte"])
                s = int(r["sessions_before"])
            except (TypeError, ValueError):
                continue
            if v <= 0 or d < 7 or not (1 <= s <= 20):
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
            continue                      # earnings is the control
        rows.append((k[0], k[1], far[k] / tv))

    pos_syms = {s for g, s, _ in rows if g == "POS"}
    fake_syms = {s for g, s, _ in rows if g == "FAKE"}
    both = pos_syms & fake_syms
    lc = [r for r in rows if r[1] in both]

    for label, data in (("RAW", rows), ("LIQUIDITY-CONTROLLED", lc)):
        y = np.array([1 if g == "POS" else 0 for g, _, _ in data])
        x = np.array([v for _, _, v in data], float)
        n = len(x)
        if n < 50 or y.sum() < 10:
            print(f"\n  {label}: too few windows ({n}, {int(y.sum())} pos)")
            continue
        base = y.mean()
        print(f"\n  {label}   {n} windows, {int(y.sum())} positives, "
              f"base rate {base:.1%}")
        print(f"  {'band':<20}{'n':>6}{'pos':>6}{'POS rate':>11}"
              f"{'vs base':>10}{'mb34 range':>16}")
        print("  " + "-" * 69)
        q = np.array([np.mean(x < v) for v in x])      # own-sample percentile
        for lo, hi, name in BANDS:
            m = (q >= lo) & (q < hi)
            if m.sum() < 5:
                continue
            rate = y[m].mean()
            print(f"  {name:<20}{m.sum():>6}{int(y[m].sum()):>6}{rate:>10.1%}"
                  f"{rate/base:>9.2f}x"
                  f"{f'{x[m].min():.3f}-{x[m].max():.3f}':>16}")

        # paired bootstrap of the DIFFERENCE: near-miss band vs bottom half
        rng = np.random.default_rng(99)
        nm = (q >= 0.80) & (q < 0.86)
        bot = q < 0.50
        if nm.sum() >= 5 and bot.sum() >= 5:
            d0 = y[nm].mean() - y[bot].mean()
            bs = []
            for _ in range(4000):
                i = rng.integers(0, n, n)
                yy, qq = y[i], q[i]
                a = (qq >= 0.80) & (qq < 0.86)
                b = qq < 0.50
                if a.sum() < 3 or b.sum() < 3:
                    continue
                bs.append(yy[a].mean() - yy[b].mean())
            lo_, hi_ = np.percentile(bs, [2.5, 97.5])
            print(f"\n    NEAR MISS minus BOTTOM HALF: {d0:+.1%}  "
                  f"95% CI [{lo_:+.1%}, {hi_:+.1%}]"
                  f"   {'ENRICHED' if lo_ > 0 else 'not distinguishable'}")


if __name__ == "__main__":
    main()
