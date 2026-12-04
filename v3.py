"""SPOOR v3 = per-contract vol/OI  +  mb34.  spike3 and the gate dropped.

The user: "leave only vol/oi and the v2 filter, make v3 and see what happens."

WHY PER-CONTRACT. Production's vol_over_oi sums the whole band and divides by
the band's peak open interest, which ranked it 126th of 186 features. The
hindsight scan of blatant prints showed why: the signature is per CONTRACT.
INTC on 2026-04-24 printed 9,335 contracts against a prior open interest of
46 - a 203x print worth $1.7M - and an aggregate measure dilutes it against the
rest of the chain to nothing.

Blatant prints, identified in hindsight on non-earnings events, differ from all
other prints almost entirely on this one axis:

    volume / prior open interest   2.2   vs   0.1      (22x)
    $ in the print             126,945   vs   17,059
    prior open interest            115   vs      507
    days to expiry                  18   vs       42
    contract price                3.10   vs     3.10   <- identical
    moneyness                     1.06   vs     1.11   <- CLOSER to the money

Note the last two. Price is identical, so the payoff does NOT live in cheap
contracts - that conclusion came from the LE/SAFT five-cent cases, which were
lottery tickets. And blatant prints sit closer to the money than average, which
cuts against mb34. Both components are kept here so the data can arbitrate.

  BLAT   max over contract-days in sessions 1-6 of (volume / prior-session OI),
         among prints of at least $25,000. Open interest is reported a day
         late, so "prior" means session s+1.
  mb34   share of trailing-20 call volume at moneyness >= 1.12, over a
         0.80-1.60 denominator.
  v3     both above their rank cut.

Each component and the intersection are scored against the control windows at
14% and 5% FPR, bootstrapped.

Usage:  python3.12 study/spoor/v3.py
"""
import csv
import pathlib
import statistics as st
from collections import defaultdict

import numpy as np

H = pathlib.Path(__file__).parent
MIN_DOLLARS = 25_000
MIN_TOT = 1000


def main():
    ser = defaultdict(lambda: defaultdict(dict))
    num = defaultdict(float); den = defaultdict(float); tot = defaultdict(float)
    items = {}
    with (H / "panel_mine.csv").open() as f:
        for r in csv.DictReader(f):
            try:
                s = int(r["sessions_before"]); o = float(r["open_interest"] or 0)
                v = float(r["volume"] or 0); px = float(r["close"] or 0)
                m = float(r["moneyness"]); d = int(r["dte"])
            except (TypeError, ValueError):
                continue
            if v <= 0 or d < 7 or not (1 <= s <= 20):
                continue
            k = (r["group"], r["sym"], r["anchor"])
            items[k] = r.get("items", "")
            tot[k] += v
            if 0.80 <= m < 1.60:
                den[k] += v
                if m >= 1.12:
                    num[k] += v
            if s <= 7:
                ser[k][r["contract"]][s] = (o, v, px)
    rows = []
    for k in tot:
        if tot[k] < MIN_TOT or den[k] <= 0:
            continue
        if k[0] == "POS" and "2.02" in str(items.get(k, "")):
            continue
        best, bestd = 0.0, 0.0
        for con, d_ in ser[k].items():
            for s in range(1, 7):
                if s not in d_:
                    continue
                o, v, px = d_[s]
                dollars = v * px * 100
                if dollars < MIN_DOLLARS:
                    continue
                prior = d_.get(s + 1, (0.0,))[0]
                voi = v / prior if prior > 0 else (v / 1.0)
                if voi > best:
                    best, bestd = voi, dollars
        rows.append(dict(y=1 if k[0] == "POS" else 0, anchor=k[2],
                         blat=best, blat_d=bestd, mb34=num[k] / den[k]))
    import pandas as pd
    A = pd.DataFrame(rows)
    y = A.y.values
    n = len(A)
    print(f"  {n} windows, {int(y.sum())} non-earnings positives, "
          f"{int((y==0).sum())} controls")
    print(f"  (>= {MIN_TOT} contracts in the window; prints of >= ${MIN_DOLLARS:,})\n")
    print(f"  medians        BLAT (max v/prior OI)   mb34")
    print(f"    POS   {A[A.y==1].blat.median():>18.2f}{A[A.y==1].mb34.median():>12.3f}")
    print(f"    FAKE  {A[A.y==0].blat.median():>18.2f}{A[A.y==0].mb34.median():>12.3f}")
    rng = np.random.default_rng(303)

    def score(hit, idx):
        yy, hh = y[idx], hit[idx]
        fk = hh[yy == 0]
        if yy.sum() < 5 or len(fk) < 12 or fk.mean() == 0:
            return np.nan
        return hh[yy == 1].mean() / fk.mean()

    def rule(col, frac):
        v = A[col].values
        thr = np.quantile(v[y == 0], 1 - frac)
        return v >= thr

    print(f"\n  {'rule':<28}{'CATCH':>8}{'FPR':>7}{'LR':>7}{'95% CI':>15}")
    print("  " + "-" * 66)
    for lab, hit in (
            ("BLAT top 14%", rule("blat", 0.14)),
            ("BLAT top 5%", rule("blat", 0.05)),
            ("mb34 top 14%", rule("mb34", 0.14)),
            ("mb34 top 5%", rule("mb34", 0.05)),
            ("v3 = BLAT14 and mb34_14", rule("blat", 0.14) & rule("mb34", 0.14)),
            ("v3 tight = both top 5%", rule("blat", 0.05) & rule("mb34", 0.05)),
            ("BLAT14 and mb34 top 30%", rule("blat", 0.14) & rule("mb34", 0.30)),
            ("either (union)", rule("blat", 0.14) | rule("mb34", 0.14))):
        se = hit[y == 1].mean(); fp = hit[y == 0].mean()
        lr = se / fp if fp > 0 else float("nan")
        bs = np.array([score(hit, rng.integers(0, n, n)) for _ in range(800)],
                      float)
        bs = bs[np.isfinite(bs)]
        lo, hi = (np.percentile(bs, [2.5, 97.5]) if len(bs) > 50 else (np.nan, np.nan))
        print(f"  {lab:<28}{se:>7.0%}{fp:>7.1%}{lr:>7.2f}"
              f"{f'{lo:.2f}-{hi:.2f}':>15}"
              + (f"   {int(hit[y==1].sum())}/{int(hit[y==0].sum())}"
                 if hit[y == 1].sum() < 20 else ""))
    print(f"\n  correlation of BLAT with mb34: "
          f"{np.corrcoef(A.blat.rank(), A.mb34.rank())[0,1]:+.2f}"
          f"   (low = they stack)")
    BASE, POOL, PAY, LOSS = 1 / 337.0, 1.5, 7.12, 0.119
    be = LOSS / (PAY - (1 - LOSS))
    print(f"\n  ECONOMICS (breakeven 1 in {1/be:.0f} at the 7.12x payoff)")
    print(f"  {'rule':<28}{'LR':>7}{'hit rate':>12}{'E/trade':>10}")
    print("  " + "-" * 58)
    for lab, hit in (("mb34 top 14%", rule("mb34", 0.14)),
                     ("BLAT top 14%", rule("blat", 0.14)),
                     ("v3 = both top 14%", rule("blat", 0.14) & rule("mb34", 0.14)),
                     ("v3 tight = both top 5%", rule("blat", 0.05) & rule("mb34", 0.05))):
        se = hit[y == 1].mean(); fp = hit[y == 0].mean()
        if fp <= 0:
            continue
        lr = se / fp
        h = BASE * POOL * lr
        e = h * PAY + (1 - h) * (1 - LOSS) - 1
        print(f"  {lab:<28}{lr:>7.2f}{'1 in '+format(1/h,',.0f'):>12}{e:>+10.1%}")


if __name__ == "__main__":
    main()
