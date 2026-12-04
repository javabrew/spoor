"""Fit and - more importantly - try to break a model separating pre-event from control.

With ~78 rows and ~25 features, anything will fit.  So the script is built
around the checks rather than the fit:

  1. TIME SPLIT.  Train on the earlier deals, test on the later ones.  A random
     split would leak, because a filter that only works in the regime it was
     fitted on is precisely the failure mode here.

  2. LABEL SHUFFLE.  Refit on randomly permuted labels, many times.  That gives
     the in-sample AUC obtainable from pure noise at this sample size.  If the
     real in-sample AUC sits inside the shuffled distribution, there is nothing.

  3. SINGLE-FEATURE SCAN.  Each feature alone, with its out-of-sample AUC.  A
     real signal usually survives in one or two features; a fitted artifact
     needs all of them.

  4. LEAVE-ONE-NAME-OUT.  Refit dropping each name in turn.  ROKU alone
     produced a 7.8x "signal" in the earlier cut, so any result that collapses
     when one name is removed is that name, not a pattern.

No sklearn here - logistic regression by Newton-Raphson on standardised
features, which is enough for 78 rows and removes a dependency.

Usage:  python3.12 study/spoor/model.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv
import math
import pathlib
import random
import sys

import numpy as np

FEAT = pathlib.Path(_os.path.join(SPOOR_HOME, "features.csv"))
SKIP = {"sym", "event_date", "window", "label"}


def load():
    rows = list(csv.DictReader(FEAT.open()))
    names = [k for k in rows[0] if k not in SKIP]
    X = np.array([[float(r[k]) for k in names] for r in rows])
    y = np.array([int(r["label"]) for r in rows])
    meta = [(r["sym"], r["event_date"]) for r in rows]
    # heavy tails everywhere: log1p the level features, leave ratios alone
    for j, k in enumerate(names):
        if X[:, j].min() >= 0 and X[:, j].max() > 50:
            X[:, j] = np.log1p(X[:, j])
    return X, y, names, meta


def fit(X, y, l2=1.0, iters=50):
    """Ridge-penalised logistic regression, Newton-Raphson."""
    n, p = X.shape
    Xb = np.hstack([np.ones((n, 1)), X])
    w = np.zeros(p + 1)
    for _ in range(iters):
        z = Xb @ w
        pr = 1 / (1 + np.exp(-np.clip(z, -30, 30)))
        W = pr * (1 - pr) + 1e-6
        g = Xb.T @ (y - pr) - l2 * np.r_[0, w[1:]]
        H = Xb.T @ (Xb * W[:, None]) + l2 * np.diag(np.r_[0, np.ones(p)])
        try:
            w += np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
    return w


def predict(X, w):
    Xb = np.hstack([np.ones((X.shape[0], 1)), X])
    return 1 / (1 + np.exp(-np.clip(Xb @ w, -30, 30)))


def auc(y, s):
    pos, neg = s[y == 1], s[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    wins = (pos[:, None] > neg[None, :]).sum()
    ties = (pos[:, None] == neg[None, :]).sum()
    return (wins + 0.5 * ties) / (len(pos) * len(neg))


def standardise(tr, te):
    mu, sd = tr.mean(0), tr.std(0)
    sd[sd == 0] = 1
    return (tr - mu) / sd, (te - mu) / sd


def main():
    if not FEAT.exists():
        raise SystemExit("run features.py first")
    X, y, names, meta = load()
    dates = np.array([m[1] for m in meta])
    syms = np.array([m[0] for m in meta])
    print(f"{len(y)} rows, {X.shape[1]} features, {y.sum()} pre / {len(y)-y.sum()} ctrl\n")

    # ---- 1. time split
    cut = sorted(set(dates))[int(len(set(dates)) * 0.65)]
    tr, te = dates < cut, dates >= cut
    print(f"time split at {cut}: {tr.sum()} train, {te.sum()} test")
    Xtr, Xte = standardise(X[tr], X[te])
    w = fit(Xtr, y[tr])
    a_in, a_out = auc(y[tr], predict(Xtr, w)), auc(y[te], predict(Xte, w))
    print(f"  AUC in-sample {a_in:.3f}   OUT-OF-SAMPLE {a_out:.3f}   (0.5 = nothing)\n")

    # ---- 2. label shuffle
    rng = random.Random(0)
    sh = []
    for _ in range(200):
        yy = y[tr].copy()
        rng.shuffle(yy)
        sh.append(auc(yy, predict(Xtr, fit(Xtr, yy))))
    sh = np.array([s for s in sh if not math.isnan(s)])
    print(f"label-shuffle in-sample AUC: median {np.median(sh):.3f}, "
          f"95th {np.percentile(sh,95):.3f}")
    print(f"  real in-sample {a_in:.3f} -> "
          f"{'INSIDE the noise distribution' if a_in <= np.percentile(sh,95) else 'above it'}\n")

    # ---- 3. single features, out of sample
    print("single feature, out-of-sample AUC (|0.5 - auc| ranked):")
    singles = []
    for j, k in enumerate(names):
        a, b = standardise(X[tr][:, [j]], X[te][:, [j]])
        singles.append((auc(y[te], predict(b, fit(a, y[tr]))), k))
    singles.sort(key=lambda t: -abs(t[0] - 0.5))
    for a, k in singles[:10]:
        print(f"  {k:<22}{a:>7.3f}")

    # ---- 4. leave one name out
    print("\nleave-one-name-out, out-of-sample AUC:")
    base = a_out
    drops = []
    for s in sorted(set(syms)):
        m = syms != s
        if (y[tr & m].sum() < 3) or (y[te & m].sum() < 2):
            continue
        a, b = standardise(X[tr & m], X[te & m])
        drops.append((auc(y[te & m], predict(b, fit(a, y[tr & m]))), s))
    drops.sort()
    for a, s in drops[:5]:
        print(f"  without {s:<7}{a:>7.3f}   ({a-base:+.3f})")
    if drops:
        print(f"  ... range {drops[0][0]:.3f} to {drops[-1][0]:.3f} "
              f"against {base:.3f} with everything")
        print("\n  A result that swings widely here is one or two names, not a pattern.")


if __name__ == "__main__":
    main()
