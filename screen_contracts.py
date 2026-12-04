"""Contract-first screen: weird price, meaningful size, real potential payoff.
Then the Spoor name-level filter on top.

The user's architecture:
  1) from the universe find contracts that are WEIRD but MEANINGFUL in volume
     and POTENTIAL PAY-OFF
  2) then apply the Spoor filter

This inverts what was built. Spoor screens NAMES on volume ratios and then a
human researches them. Here the primitive is the CONTRACT, and it must satisfy
three things at once:

  WEIRD        its print sits ABOVE the chain's own fitted smile that day, so
               someone paid through where the rest of the strikes say it should
               be. A buyer expecting 20x lifts the offer; a gambler bids under
               the mid.
  MEANINGFUL   enough premium changed hands in that single contract to be a
               real position rather than three lottery tickets. LE's 40x came
               from $15 of premium - nobody with information buys $15.
  PAYS         if the stock gaps 25% - the median takeover premium - this
               contract returns at least Nx. That folds cheapness and
               moneyness into one economically meaningful number instead of
               two arbitrary bands:

                   potential = max(0, spot x 1.25 - strike) / price

               A $2.00 contract 5% out of the money returns ~3x on a 25% gap
               and is useless to us. A $0.20 contract 15% out returns ~12x.

A window fires if ANY contract passes all three. Reported against the real base
rate, with the Spoor filter layered second so its incremental value is visible.

Usage:  python3.12 study/spoor/screen_contracts.py
"""
import csv
import math
import pathlib
import statistics as st
import sys
from collections import defaultdict

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import mine_oos as M
from smile_residual import iv

H = pathlib.Path(__file__).parent
GAP = 0.25            # median takeover premium
MIN_CHAIN, SIG = 4, 6
BASE_RATE, POOL = 1 / 674.0, 1.5


def scan(panel, akey, wins):
    """window -> list of (resid, dollar_vol, potential, price, mny) for sessions 1-SIG"""
    raw = defaultdict(lambda: defaultdict(list))
    items, spoor = {}, {}
    with (H / panel).open() as f:
        for r in csv.DictReader(f):
            w = r.get("window") or r.get("group")
            if w not in wins:
                continue
            try:
                s = int(r["sessions_before"]); d = int(r["dte"])
                m = float(r["moneyness"]); px = float(r["close"] or 0)
                v = float(r["volume"] or 0); K = float(r["strike"])
                S = float(r["spot"]); o = float(r["open_interest"] or 0)
            except (TypeError, ValueError):
                continue
            k = (w, r["sym"], r.get(akey))
            items[k] = r.get("items", "")
            if 1 <= s <= 20 and d > 0 and 1.00 <= m < 1.30 and 0 < px <= 2.00:
                a = spoor.setdefault(k, [defaultdict(float), 0.0])
                a[0][s] += v
                a[1] = max(a[1], o)
            if not (1 <= s <= SIG) or d < 7 or v <= 0 or px < 0.03:
                continue
            if not (0.90 <= m <= 1.80):
                continue
            raw[k][(s, r["date"])].append((m, px, S, K, d, v))
    out = {}
    for k, days in raw.items():
        got = []
        for (s, dt), chain in days.items():
            pts = []
            for m, px, S, K, d, v in chain:
                x = iv(px, S, K, d / 365.0)
                if x and 0.05 < x < 3.0:
                    pts.append((m, x, px, S, K, v))
            if len(pts) < MIN_CHAIN:
                continue
            X = np.array([p[0] for p in pts]); Y = np.array([p[1] for p in pts])
            A = np.vstack([np.ones_like(X), X]).T
            try:
                beta, *_ = np.linalg.lstsq(A, Y, rcond=None)
            except Exception:
                continue
            res = Y - A @ beta
            for (m, x, px, S, K, v), rr in zip(pts, res):
                pot = max(0.0, S * (1 + GAP) - K) / px
                got.append((float(rr), px * 100 * v, pot, px, m))
        if got:
            out[k] = got
    return out, items, spoor


def fired_spoor(a):
    if not a:
        return False
    byday, pk = a
    act = sum(1 for s in range(1, 21) if byday.get(s, 0) > 0)
    tot = sum(byday.get(s, 0) for s in range(1, 21))
    sig = st.mean([byday.get(s, 0) for s in (1, 2, 3)])
    base = st.mean([byday.get(s, 0) for s in range(4, 21)])
    sp = (sig / base) if base > 0 else (999.0 if sig > 0 else 0.0)
    voi = (sum(byday.get(s, 0) for s in (1, 2, 3)) / pk) if pk > 0 else 0.0
    return act >= 8 and tot >= 100 and sp >= 3.0 and voi >= 0.5


def main():
    data, items, spoor = scan("panel_mine.csv", "anchor", {"POS", "FAKE"})
    keys = [k for k in data
            if not (k[0] == "POS" and "2.02" in str(items.get(k, "")))
            and k[2] and k[2] >= "2025-01-01"]
    P = [k for k in keys if k[0] == "POS"]
    F = [k for k in keys if k[0] == "FAKE"]
    print(f"  {len(P)} non-earnings positives, {len(F)} fakes, post-2025")
    print(f"  potential = max(0, spot x {1+GAP:.2f} - strike) / price\n")
    print(f"  {'$ vol >=':>10}{'pot >=':>8}{'sens':>7}{'FPR':>7}{'LR':>7}"
          f"{'hit rate':>11}{'+Spoor LR':>11}{'+Spoor hit':>12}")
    print("  " + "-" * 76)
    for T in (2_000, 5_000, 20_000):
        for Pm in (5, 10, 20):
            def ok(k):
                return any(r > 0 and dv >= T and pot >= Pm
                           for r, dv, pot, px, m in data[k])
            sp_ = sum(1 for k in P if ok(k)); sf = sum(1 for k in F if ok(k))
            se = sp_ / len(P); fp = sf / len(F)
            lr = se / fp if fp > 0 else float("nan")
            # layer the Spoor filter second
            sp2 = sum(1 for k in P if ok(k) and fired_spoor(spoor.get(k)))
            sf2 = sum(1 for k in F if ok(k) and fired_spoor(spoor.get(k)))
            se2 = sp2 / len(P); fp2 = sf2 / len(F)
            lr2 = se2 / fp2 if fp2 > 0 else float("nan")
            h = BASE_RATE * lr * POOL if lr == lr else float("nan")
            h2 = BASE_RATE * lr2 * POOL if lr2 == lr2 else float("nan")
            print(f"  ${T:>9,}{Pm:>8}{se:>6.0%}{fp:>7.0%}{lr:>7.2f}"
                  f"{('1 in '+format(1/h,',.0f')) if h == h and h > 0 else '-':>11}"
                  f"{lr2:>11.2f}"
                  f"{('1 in '+format(1/h2,',.0f')) if h2 == h2 and h2 > 0 else '-':>12}"
                  + (f"   n={sp2}/{sf2}" if sp2 < 6 else ""))
    print(f"\n  hit rate includes the 1.5x strategic-review pool.")
    print(f"  breakeven at a 9.4x payoff is 1 in 72.")


if __name__ == "__main__":
    main()
