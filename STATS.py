"""The definitive statistics for every Spoor filter variant, on one footing.

Numbers have been quoted all day from runs with different samples, thresholds
and session windows. This computes them once, consistently, so they can be
compared:

  sample      non-earnings events vs control windows, from panel_mine.csv
  v1          the production filter: gate >= 8 active sessions and >= 100
              contracts in the cheap near-money band, then spike3 >= 3.0 and
              vol/OI >= 0.5
  mb34        share of trailing-20 call volume at moneyness >= 1.12, over a
              0.80-1.60 denominator, on windows with >= 1000 contracts, fired
              as a RANK (top 5% / top 14%) rather than a threshold

Reported for each: catch rate (sensitivity), false-positive rate, likelihood
ratio with a bootstrap interval, and the implied real-world hit rate and
expectancy using measured inputs - a 1-in-674 base rate per 20-session window,
the 1.5x strategic-review enrichment, the 7.12x spot-relative payoff and the
-11.9% loss leg.

Pooled AND 2026-only, because four separate pooled results failed to replicate
out of sample today and the 2026 column is the honest one.

Usage:  python3.12 study/spoor/STATS.py
"""
import csv
import pathlib
import statistics as st
from collections import defaultdict

import numpy as np

H = pathlib.Path(__file__).parent
BASE, POOL, PAY, LOSS = 1 / 674.0, 1.5, 7.12, 0.119


def load():
    band = defaultdict(lambda: defaultdict(float))
    oi = defaultdict(float)
    num = defaultdict(float); den = defaultdict(float); allv = defaultdict(float)
    items = {}
    with (H / "panel_mine.csv").open() as f:
        for r in csv.DictReader(f):
            try:
                s = int(r["sessions_before"]); d = int(r["dte"])
                m = float(r["moneyness"]); px = float(r["close"] or 0)
                v = float(r["volume"] or 0); o = float(r["open_interest"] or 0)
            except (TypeError, ValueError):
                continue
            if v <= 0 or d < 7 or not (1 <= s <= 20):
                continue
            k = (r["group"], r["sym"], r["anchor"])
            items[k] = r.get("items", "")
            allv[k] += v
            if 0.80 <= m < 1.60:
                den[k] += v
                if m >= 1.12:
                    num[k] += v
            if 1.00 <= m < 1.30 and 0 < px <= 2.00 and d > 0:
                band[k][s] += v
                oi[k] = max(oi[k], o)
    return band, oi, num, den, allv, items


def v1_fires(byday, pk):
    act = [s for s in range(1, 21) if byday.get(s, 0) > 0]
    tot = sum(byday.get(s, 0) for s in range(1, 21))
    if len(act) < 8 or tot < 100:
        return False
    sig = st.mean([byday.get(s, 0) for s in (1, 2, 3)])
    base = st.mean([byday.get(s, 0) for s in range(4, 21)])
    sp = (sig / base) if base > 0 else (999.0 if sig > 0 else 0.0)
    voi = (sum(byday.get(s, 0) for s in (1, 2, 3)) / pk) if pk > 0 else 0.0
    return sp >= 3.0 and voi >= 0.5


def main():
    band, oi, num, den, allv, items = load()
    keys = [k for k in allv
            if not (k[0] == "POS" and "2.02" in str(items.get(k, "")))]
    rows = []
    for k in keys:
        rows.append(dict(
            y=1 if k[0] == "POS" else 0, anchor=k[2],
            v1=v1_fires(band[k], oi[k]),
            mb=(num[k] / den[k]) if den[k] > 0 else np.nan,
            optvol=allv[k]))
    rng = np.random.default_rng(13)

    def stats(sub, rule, lbl):
        y = np.array([r["y"] for r in sub])
        if rule == "v1":
            hit = np.array([r["v1"] for r in sub], bool)
        else:
            frac = 0.05 if rule == "mb5" else 0.14
            ok = np.array([np.isfinite(r["mb"]) and r["optvol"] >= 1000
                           for r in sub])
            sc = np.array([r["mb"] if np.isfinite(r["mb"]) else -1 for r in sub])
            elig = sc[ok]
            if len(elig) < 20:
                return
            thr = np.quantile(elig, 1 - frac)
            hit = ok & (sc >= thr)
        np_, nf = int(y.sum()), int((y == 0).sum())
        if np_ < 5 or nf < 20:
            return
        sens = hit[y == 1].mean(); fpr = hit[y == 0].mean()
        lr = sens / fpr if fpr > 0 else float("nan")
        bs = []
        m = len(y)
        for _ in range(800):
            i = rng.integers(0, m, m)
            yy, hh = y[i], hit[i]
            if yy.sum() < 5 or (yy == 0).sum() < 20 or hh[yy == 0].mean() == 0:
                continue
            bs.append(hh[yy == 1].mean() / hh[yy == 0].mean())
        bs = np.array(bs, float)
        bs = bs[np.isfinite(bs)]
        lo, hi = (np.percentile(bs, [2.5, 97.5]) if len(bs) > 50 else (np.nan, np.nan))
        h = BASE * POOL * lr if np.isfinite(lr) else float("nan")
        be = LOSS / (PAY - (1 - LOSS))
        e = h * PAY + (1 - h) * (1 - LOSS) - 1 if np.isfinite(h) else float("nan")
        print(f"  {lbl:<22}{np_:>5}{nf:>6}{sens:>8.0%}{fpr:>7.0%}{lr:>7.2f}"
              f"{f'{lo:.2f}-{hi:.2f}':>13}"
              f"{('1 in '+format(1/h,',.0f')) if h > 0 else '-':>11}{e:>10.1%}")

    for plab, sel in (("POOLED 2023-2026", lambda r: True),
                      ("2026 ONLY", lambda r: str(r["anchor"]).startswith("2026"))):
        sub = [r for r in rows if sel(r)]
        print(f"\n  {plab}")
        print(f"  {'filter':<22}{'pos':>5}{'fake':>6}{'CATCH':>8}{'FPR':>7}"
              f"{'LR':>7}{'95% CI':>13}{'hit rate':>11}{'E/trade':>10}")
        print("  " + "-" * 90)
        stats(sub, "v1", "v1 spike3 + vol/OI")
        stats(sub, "mb14", "mb34 top 14%")
        stats(sub, "mb5", "mb34 top 5%")
    be = LOSS / (PAY - (1 - LOSS))
    print(f"\n  breakeven hit rate at a {PAY:.2f}x payoff and -{LOSS:.1%} loss:"
          f"  1 in {1/be:.0f}")
    print(f"  hit rate = 1/674 base x {POOL} pool enrichment x LR")
    print(f"  payoff and loss are the spot-relative-cap measurements; the loss"
          f" leg is still the weakest input")


if __name__ == "__main__":
    main()
