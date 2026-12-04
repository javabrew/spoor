"""Does PERSISTENT option flow predict drift when NO event ever arrives?

The user's thesis, 2026-10-26: as detection commoditises, a visible footprint
stops being information and becomes crowding. Day one is the informed print;
days two and three are the detectors arriving. The second wave is itself
forecastable - "follow the followers" - and it pays through DRIFT, not events:
"the stock may get there for us with alas no events."

This reframes a finding we already had and filed under the wrong hypothesis.
Persistence was measured as a DISQUALIFIER - a fire still firing three days
later is less deal-like, 12% vs 25%. True for the informed hypothesis: a buyer
with information accumulates and stops. But that same signature is exactly what
a follower wave looks like, and it was scored against EVENTS, which the user
has since argued is the wrong target anyway.

THE CLEAN TEST IS ON THE CONTROLS. FAKE windows were built by collect_mine.py
with EVENT_GUARD=40 calendar days around every known event, so they are
GUARANTEED event-free. If persistent flow predicts drift there, it predicts
drift with no event - which is the whole claim, with no classification needed.

Measured in SIGMA, not percent. A raw-return comparison rewards picking
volatile names, which is the error that turned a 2.8x gap-clustering result
into 0.83x once each name was its own control.

WHAT THIS CANNOT SEE: the regime. The commoditisation thesis is about the next
few years; this is history from before it arrived. A null here does not refute
the thesis, it only says the effect was not present in 2023-2026.

Usage:  python3.12 study/spoor/follow_followers.py
"""
import csv
import json
import pathlib
from collections import defaultdict

import numpy as np

H = pathlib.Path(__file__).parent
D = H / "data"
SIG_N, BASE_N = 3, 17
FWD = 20


def main():
    eq = json.loads((D / "equity_daily.json").read_text())

    def ser(s):
        return {k: (v[0] if isinstance(v, list) else v)
                for k, v in (eq.get(s) or {}).items()
                if (v[0] if isinstance(v, list) else v) and len(k) == 10
                and k <= "2099-01-01"}

    # band volume per session per window
    byday = defaultdict(lambda: defaultdict(float))
    with (H / "panel_mine.csv").open() as f:
        for r in csv.DictReader(f):
            try:
                v = float(r["volume"] or 0)
                m = float(r["moneyness"])
                dte = float(r["dte"])
                s = int(r["sessions_before"])
            except (TypeError, ValueError):
                continue
            if v <= 0 or dte < 7 or not (1 <= s <= 20):
                continue
            if not (1.00 <= m < 1.30):
                continue
            byday[(r["group"], r["sym"], r["anchor"])][s] += v

    rows = []
    for k, d in byday.items():
        if k[0] != "FAKE":          # controls only - guaranteed event-free
            continue
        sig = [d.get(s, 0.0) for s in range(1, SIG_N + 1)]
        base = [d.get(s, 0.0) for s in range(SIG_N + 1, SIG_N + BASE_N + 1)]
        tot = sum(sig) + sum(base)
        if tot < 1000:
            continue
        b = np.median([x for x in base if x > 0]) if any(base) else 0.0
        if b <= 0:
            continue
        # PERSISTENCE: how many of the last 3 sessions ran hot
        hot = sum(1 for x in sig if x >= 2.0 * b)
        if hot == 0:
            continue                # nothing fired at all - not the question
        s0 = ser(k[1])
        ks = sorted(s0)
        if k[2] not in s0:
            prior = [x for x in ks if x < k[2]]
            if not prior:
                continue
            a = prior[-1]
        else:
            a = k[2]
        i = ks.index(a)
        fwd = ks[i + 1:i + 1 + FWD]
        if len(fwd) < FWD:
            continue
        lr = np.diff(np.log([s0[x] for x in ks[max(0, i - 250):i + 1]]))
        sd = float(np.std(lr)) if len(lr) > 30 else 0.0
        if sd <= 0:
            continue
        ret = s0[fwd[-1]] / s0[a] - 1
        peak = max(s0[x] for x in fwd) / s0[a] - 1
        rows.append((hot, ret / (sd * np.sqrt(FWD)), peak / (sd * np.sqrt(FWD)),
                     ret, peak))

    if len(rows) < 60:
        print(f"  only {len(rows)} usable control windows - not testable")
        return
    hot = np.array([r[0] for r in rows])
    z20 = np.array([r[1] for r in rows])
    zpk = np.array([r[2] for r in rows])
    raw = np.array([r[3] for r in rows])
    print(f"  {len(rows)} EVENT-FREE control windows where the band fired at "
          f"least once\n")
    print(f"  {'sessions hot':<16}{'n':>6}{'20d drift, sigma':>19}"
          f"{'peak, sigma':>14}{'raw 20d':>10}{'% up':>8}")
    print("  " + "-" * 74)
    for h in (1, 2, 3):
        m = hot == h
        if m.sum() < 10:
            continue
        print(f"  {h} of {SIG_N:<12}{m.sum():>6}{z20[m].mean():>+19.3f}"
              f"{zpk[m].mean():>+14.3f}{raw[m].mean():>+10.1%}"
              f"{100*(raw[m] > 0).mean():>7.0f}%")

    a, b = hot >= 2, hot == 1
    if a.sum() < 10 or b.sum() < 10:
        print("\n  too few in one bucket to compare")
        return
    rng = np.random.default_rng(77)
    for lab, x in (("20-day drift", z20), ("peak", zpk)):
        d0 = x[a].mean() - x[b].mean()
        bs = []
        for _ in range(6000):
            i = rng.integers(0, len(x), len(x))
            xa, xb = x[i][a[i]], x[i][b[i]]
            if len(xa) < 5 or len(xb) < 5:
                continue
            bs.append(xa.mean() - xb.mean())
        lo, hi = np.percentile(bs, [2.5, 97.5])
        v = "DIFFERENT" if lo > 0 or hi < 0 else "not distinguishable"
        print(f"\n  PERSISTENT (2-3 hot) minus ONE-SHOT, {lab}: {d0:+.3f} sigma"
              f"   95% CI [{lo:+.3f}, {hi:+.3f}]   {v}")
    print(f"\n  NOTE: these windows are event-free BY CONSTRUCTION, so any drift"
          f"\n  here is exactly the 'gets there with no event' case. A null does"
          f"\n  not refute the commoditisation thesis - this is 2023-2026 data,"
          f"\n  from before the regime it describes.")


if __name__ == "__main__":
    main()
