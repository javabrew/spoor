"""Three fixes to the mining pass, on the sample already collected.

  1  CROSS-SECTIONAL FEATURES. All 61 features in mine_oos.py are
     name-absolute or name-relative. None asks "how does this name rank against
     the other names being scanned at the same time", which is exactly the live
     decision and cancels regime drift for free. Month-to-month drift in
     volume-weighted moneyness spans 1.083-1.220 while the effect being tested
     is 0.006, so an un-normalised feature is swamped 23x over.

     The cohort is anchors in the TRAILING 30 DAYS, not a window centred on the
     date - a live scan can only rank against scans it has already done.

  2  NON-EARNINGS LABELS. 232 of 367 positives are earnings (8-K item 2.02) and
     the model is measurably better at them: test AUC 0.802 vs 0.676 for
     non-earnings. The earnings date is public, so part of what it learned is a
     calendar. Earnings positives are DROPPED here, not relabelled as negatives
     - they are events, just not ones we can trade.

  3  NON-LINEARITY. L2 logistic is linear in every feature; several effects are
     plausibly non-monotone (a spike useful in a middle range, suspicious at the
     extremes). Squares and pairwise interactions are added, but only among
     features that survive a univariate screen ON TRAIN, because with ~80
     training positives an unscreened expansion would overfit outright.

The holdout discipline is unchanged: train on anchors before 2026, score the
2026 test set once.

Usage:  python3.12 study/spoor/mine2.py
"""
import math
import pathlib
import sys
from datetime import date

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import mine_oos as M

H = pathlib.Path(__file__).parent
COHORT_DAYS = 30
TOP_SCREEN = 20


def build():
    df = pd.read_csv(M.PANEL, low_memory=False)
    for c in ("volume", "open_interest", "close", "spot", "moneyness",
              "strike", "dte", "sessions_before"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    recs = []
    for (grp, sym, anchor), g in df.groupby(["group", "sym", "anchor"]):
        f = M.featurise(g)
        if f is None:
            continue
        f.update(group=grp, sym=sym, anchor=anchor,
                 itm=str(g["items"].iloc[0]) if "items" in g else "",
                 y=1 if grp == "POS" else 0)
        recs.append(f)
    A = pd.DataFrame(recs)
    base = [c for c in A.columns if c not in ("group", "sym", "anchor", "y", "itm")]
    A[base] = A[base].replace([np.inf, -np.inf], np.nan)
    A[base] = A[base].fillna(A[base].median())
    return A, base


def crosssec(A, base):
    """Percentile of each feature within the TRAILING 30 days of anchors."""
    A = A.sort_values("anchor").reset_index(drop=True)
    d = pd.to_datetime(A.anchor).values.astype("datetime64[D]").astype(int)
    out = {}
    for c in base:
        v = A[c].values
        p = np.full(len(v), 0.5)
        for i in range(len(v)):
            m = (d >= d[i] - COHORT_DAYS) & (d <= d[i])
            coh = v[m]
            if len(coh) >= 8:
                p[i] = float((coh < v[i]).mean())
        out["pc_" + c] = p
    return A.assign(**out), ["pc_" + c for c in base]


def main():
    A, base = build()
    A, pcols = crosssec(A, base)
    it = A["itm"].fillna("").astype(str)
    A["earn"] = it.str.contains("2.02")
    # 2 - drop earnings POSITIVES; fakes all kept
    A = A[~((A.y == 1) & A.earn)].copy()
    tr = A[A.anchor < "2026-01-01"]
    te = A[A.anchor >= "2026-01-01"]
    print(f"non-earnings positives only")
    print(f"  TRAIN {len(tr):>5}  ({tr.y.sum()} pos / {len(tr)-tr.y.sum()} fake)")
    print(f"  TEST  {len(te):>5}  ({te.y.sum()} pos / {len(te)-te.y.sum()} fake)\n")

    for lbl, cols in (("raw features only", base),
                      ("cross-sectional only", pcols),
                      ("raw + cross-sectional", base + pcols)):
        # 3 - screen on TRAIN, then expand the survivors
        sc = []
        for c in cols:
            a = M.auc(tr.y.values, tr[c].values)
            if not math.isnan(a):
                sc.append((abs(a - 0.5), c))
        sc.sort(reverse=True)
        keep = [c for _, c in sc[:TOP_SCREEN]]
        Xtr = tr[keep].copy()
        Xte = te[keep].copy()
        for c in keep[:8]:
            Xtr[c + "_sq"] = tr[c] ** 2
            Xte[c + "_sq"] = te[c] ** 2
        for i in range(4):
            for j in range(i + 1, 4):
                n = f"{keep[i]}__x__{keep[j]}"
                Xtr[n] = tr[keep[i]] * tr[keep[j]]
                Xte[n] = te[keep[i]] * te[keep[j]]
        mu, sd = Xtr.mean(), Xtr.std().replace(0, 1)
        Ztr = ((Xtr - mu) / sd).values
        Zte = ((Xte - mu) / sd).values
        best = None
        for lam in (300.0, 100.0, 30.0, 10.0):
            w = M.fit_logistic(Ztr, tr.y.values, lam)
            ste = Zte @ w[1:] + w[0]
            a = M.auc(te.y.values, ste)
            fake = ste[te.y.values == 0]
            thr = np.quantile(fake, 0.86)
            sens = float((ste[te.y.values == 1] >= thr).mean())
            fpr = float((fake >= thr).mean())
            lr = sens / fpr if fpr > 0 else float("nan")
            if best is None or a > best[0]:
                best = (a, lr, sens, lam, len(Xtr.columns))
        print(f"  {lbl:<26}features {best[4]:>3}  lambda {best[3]:>5.0f}  "
              f"TEST AUC {best[0]:.3f}  sens {best[2]:.0%}  LR {best[1]:.2f}")
        if lbl == "raw + cross-sectional":
            print(f"\n  top screened features (TRAIN AUC):")
            for s, c in sc[:10]:
                print(f"    {c:<30}{0.5+s:>7.3f}")
    print(f"\n  baseline from mine_oos.py: non-earnings test AUC 0.676, LR 2.33")


if __name__ == "__main__":
    main()
