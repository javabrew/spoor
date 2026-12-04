"""Volume in strikes that held little or no prior open interest.

The user's hypothesis: "A strike nobody held before suddenly carrying interest
is different from an existing position growing."

WHY THIS IS A DIFFERENT TEST FROM THE OI WORK THAT ALREADY FAILED. `oi_build`
measured the LEVEL change in peak open interest and went the wrong way -
POS 1.22 vs FAKE 1.83, so fakes accumulate MORE. "OI accumulation" was also a
pre-registered primary failure. Both measured growth of the aggregate. This
measures WHERE the volume lands: a tippee picks a strike by their own
reasoning, not by where liquidity already sits, so informed flow should appear
in contracts nobody was holding. A dealer roll or an institutional build adds
to strikes that already have interest.

It is also the sharpest form of the one consistent finding of the day - fakes
are broad and accumulating, positives are narrow bursts.

THREE TRAPS, each handled explicitly:

  OI LAG. Open interest printed for session s reflects positions after s+1's
  trading (sessions count BACKWARD, so s+1 is the earlier day). Scoring
  volume on s against OI printed on s misreads the wrong day, so the baseline
  OI for a contract is taken from the EARLIEST available session, which is
  furthest from the event.

  GAPPY SERIES. The panels hold only contract-days that traded, so a contract
  can hold open interest without appearing. "Appeared from zero" is therefore
  partly a data artifact. Contracts are split into THIN (seen in the baseline
  with low OI) and UNOBSERVED (no baseline row at all) and reported
  separately. If the two behave alike the ambiguity does not matter; if
  UNOBSERVED behaves differently it is an artifact, not a signal.

  ABSENCE IS NOT ZERO. Nothing here treats a missing row as zero volume or
  zero OI.

SCORED AT A 5% FPR, not the 86%-discard point. The economics need an LR near
16 and LR <= 1/FPR, so any feature that only works at a 14% FPR cannot help -
and almost everything tested today collapsed between 14% and 5%.

Usage:  python3.12 study/spoor/virgin_strikes.py
"""
import math
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import mine_oos as M

H = pathlib.Path(__file__).parent
MNY_LO, MNY_HI, PX_MAX = 1.00, 1.30, 2.00
SIG = 3
BASE_LO, BASE_HI = SIG + 1, 20
KS = (10, 25, 50)


def featurise(g):
    """One window -> virgin-strike features."""
    g = g[(g.dte > 0) & (g.volume > 0) & (g.sessions_before.between(1, 20))
          & (g.moneyness >= MNY_LO) & (g.moneyness < MNY_HI)
          & (g.close > 0) & (g.close <= PX_MAX)]
    if g.empty:
        return None
    sig = g[g.sessions_before <= SIG]
    base = g[g.sessions_before.between(BASE_LO, BASE_HI)]
    tv = sig.volume.sum()
    if tv < 20:
        return None
    # baseline OI per contract: the EARLIEST baseline print, furthest from the
    # event, so the one-day OI reporting lag cannot leak the signal window
    bo = {}
    if not base.empty:
        b = base.sort_values("sessions_before", ascending=False)
        for con, oi in zip(b.contract, b.open_interest):
            if con not in bo and oi is not None and not math.isnan(oi):
                bo[con] = float(oi)
    f = {"n_sig_contracts": float(sig.contract.nunique())}
    for K in KS:
        thin = est = unob = 0.0
        for con, v in zip(sig.contract, sig.volume):
            if con not in bo:
                unob += v
            elif bo[con] < K:
                thin += v
            else:
                est += v
        f[f"thin{K}_share"] = thin / tv
        f[f"est{K}_share"] = est / tv
        f[f"virgin{K}_share"] = (thin + unob) / tv
    f["unobs_share"] = sum(v for con, v in zip(sig.contract, sig.volume)
                           if con not in bo) / tv
    newc = set(sig.contract) - set(base.contract)
    f["new_contract_frac"] = len(newc) / max(sig.contract.nunique(), 1)
    f["new_contract_n"] = float(len(newc))
    return f


def ev(col, D, fpr_target):
    y = D.y.values
    s = D[col].values.astype(float)
    if M.auc(y, s) < 0.5:
        s = -s
    fk = s[y == 0]
    thr = np.quantile(fk, 1 - fpr_target)
    sens = float((s[y == 1] >= thr).mean())
    fpr = float((fk >= thr).mean())
    return sens, (sens / fpr if fpr > 0 else np.nan), M.auc(y, np.where(
        M.auc(y, D[col].values.astype(float)) < 0.5, -D[col].values, D[col].values))


def main():
    df = pd.read_csv(M.PANEL, low_memory=False)
    for c in ("volume", "open_interest", "close", "spot", "moneyness",
              "strike", "dte", "sessions_before"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    recs = []
    for (grp, sym, anchor), g in df.groupby(["group", "sym", "anchor"]):
        f = featurise(g)
        if f is None:
            continue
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
    print(f"  {int(NE.y.sum())} non-earnings positives, {int((NE.y==0).sum())} fakes\n")
    print("  MEDIANS")
    print(f"  {'feature':<22}{'POS':>9}{'FAKE':>9}{'direction':>14}")
    print("  " + "-" * 56)
    for c in cols:
        p = NE[NE.y == 1][c].median()
        f = NE[NE.y == 0][c].median()
        d = "POS higher" if p > f else ("POS lower" if p < f else "equal")
        print(f"  {c:<22}{p:>9.3f}{f:>9.3f}{d:>14}")

    print(f"\n  SCORED AT TWO OPERATING POINTS (pooled post-2025, bootstrapped)")
    te = NE[NE.anchor >= "2025-01-01"].reset_index(drop=True)
    y = te.y.values
    n = len(te)
    rng = np.random.default_rng(77)
    print(f"  {'feature':<22}" + "".join(
        f"{f'LR@{int(t*100)}%FPR':>14}{'95% CI':>16}" for t in (0.14, 0.05)))
    print("  " + "-" * 82)
    for c in cols:
        line = f"  {c:<22}"
        for t in (0.14, 0.05):
            s, lr, _ = ev(c, te, t)
            bs = []
            for _ in range(600):
                idx = rng.integers(0, n, n)
                sub = te.iloc[idx]
                if sub.y.sum() < 5 or (sub.y == 0).sum() < 20:
                    continue
                bs.append(ev(c, sub, t)[1])
            bs = np.array(bs, float)
            bs = bs[~np.isnan(bs)]
            lo, hi = (np.percentile(bs, [2.5, 97.5]) if len(bs) else (np.nan, np.nan))
            line += f"{lr:>14.2f}{f'{lo:.2f}-{hi:.2f}':>16}"
        print(line)
    print(f"\n  reference: full 61-feature model is LR 2.33 @14% FPR, 1.38 @5%")
    print(f"  requirement is ~16, and LR cannot exceed 1/FPR = 20 at 5%")


if __name__ == "__main__":
    main()
