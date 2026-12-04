"""Are buyers overpaying relative to how much the stock actually moves?

The user's framing: a stock at $48 that barely moves, and someone pays $0.80
for the $51 strike. That premium is only rational if you expect movement.
Nobody pays it on a dead stock - unless they know something. So the signal is
not the strike or the premium alone, it is the premium RELATIVE TO THE STOCK'S
OWN REALISED VOLATILITY.

WHY THIS IS DIFFERENT FROM iv_sig, WHICH ALREADY SCORED WELL. iv_sig is the
implied-vol LEVEL, and that is mostly a company characteristic - large stable
names run near 35%, small caps near 50%. It separated POS from FAKE partly
because the two groups differ in company size (POS median spot $58, FAKE $80).
Dividing by the stock's own realised vol removes that and leaves the quantity
being described: is this contract expensive FOR THIS STOCK.

Computable only since the equity collection: 346 names, 326k daily bars with
high, low and close.

  rv_cc        close-to-close realised vol, trailing sessions 4-20
  rv_park      Parkinson range estimator, which uses high/low and is roughly
               5x more efficient per observation than close-to-close
  iv_over_rv   volume-weighted IV in the signal window / rv
  iv_minus_rv  the same as a difference, for scale-free comparison

EARNINGS STAY IN AS THE CONTROL. IV/RV rises into every scheduled release
whether or not anyone is informed, so a feature that separates POS from FAKE
and also separates EARNINGS from FAKE in the same direction is measuring
anticipation, not information. Splitting earnings by surprise size says which.

Scored at 14% and 5% FPR, bootstrapped, because LR cannot exceed 1/FPR and the
economics need us near 5%.

Usage:  python3.12 study/spoor/iv_over_rv.py
"""
import json
import math
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import mine_oos as M

H = pathlib.Path(__file__).parent
EQ = H / "data" / "equity_daily.json"
MNY_LO, MNY_HI = 0.95, 1.35
PX_MIN, DTE_MIN, SIG = 0.05, 7, 3


def rv_from(bars):
    """(close-to-close, Parkinson) annualised, from a list of [c,v,h,l,o]."""
    cl = np.array([b[0] for b in bars if b and b[0]], float)
    out = [np.nan, np.nan]
    if len(cl) >= 6:
        r = np.diff(np.log(cl))
        if len(r) >= 5 and np.isfinite(r).all():
            out[0] = float(np.std(r, ddof=1) * math.sqrt(252))
    hi = np.array([b[2] if b and b[2] else np.nan for b in bars], float)
    lo = np.array([b[3] if b and b[3] else np.nan for b in bars], float)
    m = np.isfinite(hi) & np.isfinite(lo) & (lo > 0) & (hi > lo)
    if m.sum() >= 5:
        v = np.log(hi[m] / lo[m]) ** 2
        out[1] = float(math.sqrt(np.mean(v) / (4 * math.log(2)) * 252))
    return out


def main():
    eq = json.loads(EQ.read_text())
    df = pd.read_csv(M.PANEL, low_memory=False)
    for c in ("volume", "open_interest", "close", "spot", "moneyness",
              "strike", "dte", "sessions_before"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    recs = []
    for (grp, sym, anchor), g in df.groupby(["group", "sym", "anchor"]):
        gg = g[(g.sessions_before.between(1, 20)) & (g.dte >= DTE_MIN)
               & (g.volume > 0) & (g.close >= PX_MIN)
               & (g.moneyness.between(MNY_LO, MNY_HI))]
        if gg.empty:
            continue
        sig = gg[gg.sessions_before <= SIG]
        if sig.empty or sig.volume.sum() < 20:
            continue
        ivs, ws = [], []
        for px, S, K, d, v in zip(sig.close, sig.spot, sig.strike, sig.dte, sig.volume):
            x = _iv(px, S, K, d / 365.0)
            if x:
                ivs.append(x); ws.append(v)
        if len(ivs) < 3:
            continue
        ivs, ws = np.array(ivs), np.array(ws)
        iv_vw = float((ivs * ws).sum() / ws.sum())
        iv_eq = float(ivs.mean())
        # realised vol from the stock, BASELINE sessions only (4-20), so the
        # signal window cannot leak into its own denominator
        dates = (gg[gg.sessions_before > SIG][["sessions_before", "date"]]
                 .drop_duplicates().sort_values("sessions_before",
                                                ascending=False).date.tolist())
        bars = [eq.get(sym, {}).get(d) for d in dates]
        rv_cc, rv_pk = rv_from([b for b in bars if b])
        f = {"iv_vw": iv_vw, "iv_eq": iv_eq, "rv_cc": rv_cc, "rv_park": rv_pk}
        for nm, rv in (("cc", rv_cc), ("park", rv_pk)):
            if rv and rv > 0.01 and np.isfinite(rv):
                f[f"iv_over_rv_{nm}"] = iv_vw / rv
                f[f"iv_minus_rv_{nm}"] = iv_vw - rv
        f.update(group=grp, sym=sym, anchor=anchor,
                 itm=str(g["items"].iloc[0]) if "items" in g else "",
                 y=1 if grp == "POS" else 0)
        recs.append(f)
    A = pd.DataFrame(recs)
    cols = [c for c in A.columns if c not in ("group", "sym", "anchor", "y", "itm")]
    A[cols] = A[cols].replace([np.inf, -np.inf], np.nan)
    A[cols] = A[cols].fillna(A[cols].median())
    A["earn"] = A["itm"].fillna("").astype(str).str.contains("2.02")
    NE = A[~((A.y == 1) & A.earn)]
    E = A[(A.y == 1) & A.earn]
    print(f"  {int(NE.y.sum())} non-earnings positives, {int((NE.y==0).sum())} fakes, "
          f"{len(E)} earnings\n")
    print(f"  {'feature':<20}{'POS':>9}{'FAKE':>9}{'EARN':>9}"
          f"{'E same dir?':>13}")
    print("  " + "-" * 62)
    for c in cols:
        p, f_, e = (NE[NE.y == 1][c].median(), NE[NE.y == 0][c].median(),
                    E[c].median() if len(E) else np.nan)
        same = ("yes" if (not math.isnan(e) and ((e > f_) == (p > f_))) else "no")
        print(f"  {c:<20}{p:>9.3f}{f_:>9.3f}{e:>9.3f}{same:>13}")

    te = NE[NE.anchor >= "2025-01-01"].reset_index(drop=True)
    y = te.y.values
    n = len(te)
    rng = np.random.default_rng(55)

    def lr(col, idx, fpr):
        s = te[col].values.astype(float)[idx]
        yy = y[idx]
        if M.auc(y, te[col].values.astype(float)) < 0.5:
            s = -s
        fk = s[yy == 0]
        if yy.sum() < 5 or len(fk) < 20:
            return np.nan
        thr = np.quantile(fk, 1 - fpr)
        se = (s[yy == 1] >= thr).mean(); fp = (fk >= thr).mean()
        return se / fp if fp > 0 else np.nan

    print(f"\n  {'feature':<20}" + "".join(
        f"{f'LR@{int(t*100)}%':>10}{'95% CI':>15}" for t in (0.14, 0.05)))
    print("  " + "-" * 70)
    for c in cols:
        line = f"  {c:<20}"
        for t in (0.14, 0.05):
            pt = lr(c, np.arange(n), t)
            bs = np.array([lr(c, rng.integers(0, n, n), t) for _ in range(500)], float)
            bs = bs[~np.isnan(bs)]
            lo, hi = (np.percentile(bs, [2.5, 97.5]) if len(bs) else (np.nan, np.nan))
            line += f"{pt:>10.2f}{f'{lo:.2f}-{hi:.2f}':>15}"
        print(line)
    print(f"\n  reference: iv_sig LR 3.0 @14%; model 2.5-2.8 @14%, 1.4-2.8 @5%")


def _iv(p, S, K, T):
    R = 0.045
    def nd(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))
    def bs(s):
        if s <= 0 or T <= 0: return max(0.0, S - K)
        d1 = (math.log(S / K) + (R + s * s / 2) * T) / (s * math.sqrt(T))
        return S * nd(d1) - K * math.exp(-R * T) * nd(d1 - s * math.sqrt(T))
    if T <= 0 or p <= 0 or S <= 0 or K <= 0: return None
    if p <= max(0.0, S - K * math.exp(-R * T)) + 1e-6 or p >= S: return None
    lo, hi = 1e-4, 5.0
    if bs(hi) < p: return None
    for _ in range(45):
        m = (lo + hi) / 2
        if bs(m) < p: lo = m
        else: hi = m
    return (lo + hi) / 2


if __name__ == "__main__":
    main()
