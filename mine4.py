"""Fold the virgin-strike features into the model and score at a 5% FPR.

WHY 5% AND NOT 86% DISCARD. The economics need an LR near 16, and LR can never
exceed 1/FPR, so a 14% false-positive rate caps the achievable LR at 7.1 no
matter how good the detector is. Everything tested today was scored at 14% or
looser, which is why it all looked respectable and none of it helps: the full
61-feature model falls from LR 2.33 at 14% FPR to 1.38 at 5%.

The virgin-strike features behave the other way - thin50_share goes 2.06 -> 2.92
as the threshold tightens, and thin10_share 1.67 -> 2.92. They are the only
thing found today that strengthens where it has to.

So this refits with them included and reports BOTH operating points, bootstrapped.

The honest comparison is model-vs-model at the same FPR, not feature-vs-model.

Usage:  python3.12 study/spoor/mine4.py
"""
import math
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import mine_oos as M
import virgin_strikes as V

H = pathlib.Path(__file__).parent
TOP = 20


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
        vf = V.featurise(g)
        if vf:
            f.update({f"v_{k}": x for k, x in vf.items()})
        f.update(group=grp, sym=sym, anchor=anchor,
                 itm=str(g["items"].iloc[0]) if "items" in g else "",
                 y=1 if grp == "POS" else 0)
        recs.append(f)
    A = pd.DataFrame(recs)
    cols = [c for c in A.columns if c not in ("group", "sym", "anchor", "y", "itm")]
    A[cols] = A[cols].replace([np.inf, -np.inf], np.nan)
    A[cols] = A[cols].fillna(A[cols].median())
    A["earn"] = A["itm"].fillna("").astype(str).str.contains("2.02")
    return A[~((A.y == 1) & A.earn)], cols


def fit_score(tr, te, use, lam=30.0):
    sc = []
    for c in use:
        a = M.auc(tr.y.values, tr[c].values)
        if not math.isnan(a):
            sc.append((abs(a - 0.5), c))
    sc.sort(reverse=True)
    keep = [c for _, c in sc[:TOP]]
    mu, sd = tr[keep].mean(), tr[keep].std().replace(0, 1)
    w = M.fit_logistic(((tr[keep] - mu) / sd).values, tr.y.values, lam)
    return ((te[keep] - mu) / sd).values @ w[1:] + w[0], keep


def lr_at(s, y, fpr):
    fk = s[y == 0]
    thr = np.quantile(fk, 1 - fpr)
    sens = float((s[y == 1] >= thr).mean())
    f = float((fk >= thr).mean())
    return sens, (sens / f if f > 0 else np.nan)


def main():
    A, cols = build()
    vc = [c for c in cols if c.startswith("v_")]
    orig = [c for c in cols if not c.startswith("v_")]
    print(f"  original {len(orig)} features + {len(vc)} virgin-strike features")
    print(f"  {int(A.y.sum())} non-earnings positives, {int((A.y==0).sum())} fakes\n")
    tr = A[A.anchor < "2026-01-01"]
    te = A[A.anchor >= "2026-01-01"].reset_index(drop=True)
    y = te.y.values
    print(f"  TRAIN {len(tr)} ({tr.y.sum()} pos)   TEST {len(te)} ({y.sum()} pos)\n")
    rng = np.random.default_rng(101)
    sets = (("original only", orig), ("virgin only", vc),
            ("original + virgin", orig + vc))
    print(f"  {'feature set':<20}" + "".join(
        f"{f'LR@{int(t*100)}%':>10}{'sens':>7}{'95% CI':>15}" for t in (0.14, 0.05)))
    print("  " + "-" * 84)
    scores = {}
    for lbl, use in sets:
        s, keep = fit_score(tr, te, use)
        scores[lbl] = s
        line = f"  {lbl:<20}"
        for t in (0.14, 0.05):
            sens, lr = lr_at(s, y, t)
            bs = []
            for _ in range(500):
                idx = rng.integers(0, len(te), len(te))
                yy = y[idx]
                if yy.sum() < 5 or (yy == 0).sum() < 20:
                    continue
                bs.append(lr_at(s[idx], yy, t)[1])
            bs = np.array(bs, float)
            bs = bs[~np.isnan(bs)]
            lo, hi = (np.percentile(bs, [2.5, 97.5]) if len(bs) else (np.nan, np.nan))
            line += f"{lr:>10.2f}{sens:>7.0%}{f'{lo:.2f}-{hi:.2f}':>15}"
        print(line)
    # did the virgin features actually get selected?
    s, keep = fit_score(tr, te, orig + vc)
    chosen = [c for c in keep if c.startswith("v_")]
    print(f"\n  virgin features surviving the screen: {len(chosen)} of {TOP}")
    for c in chosen:
        print(f"    {c:<24}train AUC {M.auc(tr.y.values, tr[c].values):>6.3f}")
    # head-to-head at 5%
    a = scores["original only"]
    b = scores["original + virgin"]
    d = []
    for _ in range(1500):
        idx = rng.integers(0, len(te), len(te))
        yy = y[idx]
        if yy.sum() < 5 or (yy == 0).sum() < 20:
            continue
        x1 = lr_at(a[idx], yy, 0.05)[1]
        x2 = lr_at(b[idx], yy, 0.05)[1]
        if not (math.isnan(x1) or math.isnan(x2)):
            d.append(x2 - x1)
    d = np.array(d)
    print(f"\n  head-to-head at 5% FPR, (orig+virgin) minus (orig):")
    print(f"    median {np.median(d):+.2f}   P(better) = {np.mean(d>0):.0%}")
    print(f"\n  requirement ~16x; hard ceiling at 5% FPR is 1/0.05 = 20")


if __name__ == "__main__":
    main()
