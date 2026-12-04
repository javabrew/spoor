"""The user's design: fire whenever, then rent Mondays.

  signal   the name fired at some point - the insider accumulation we detect
           sits 7-8 sessions before the announcement, not the day before
  entry    Friday close, every week the name is a live candidate
  exit     Monday close, unless a deal is announced
  flat     Tuesday to Thursday, paying nothing

This separates detection from timing.  It buys only the 1.74x hazard session
and refuses to pay theta on the 0.6-1.0x ones.

CORRECTION TO THE EARLIER NUMBER.  The -7.7% weekend decay measured in
weekend_theta.py was conditioned on the stock being FLAT, which is the right
way to isolate theta and the wrong number for sizing a trade.  A real weekend
includes stock movement, and for a long call that movement is convex: it
partly, sometimes wholly, offsets the decay.  What this trade loses when wrong
is the UNCONDITIONAL Friday->Monday return, measured here.

Both the volume-filtered and unfiltered versions are reported.  A DXFeed option
candle close is a LAST TRADE, so requiring volume on both days makes the prices
real but biases the sample toward active contracts; dropping the filter admits
stale closes that understate every move.  The truth is between them.

Usage:  python3.12 study/spoor/weekend_trade.py
"""
import csv
import pathlib
import statistics as st
from collections import defaultdict
from datetime import date

H = pathlib.Path(__file__).parent
MNY_LO, MNY_HI, PX_MAX, PX_MIN = 1.00, 1.30, 2.00, 0.10
DTE_MIN = 21                      # the floor adopted for coherence with the trade
PAYOFF = 12.0
iso = lambda s: date(*map(int, s.split("-")))


def load(fn, window=None):
    out = defaultdict(dict)
    p = H / fn
    if not p.exists():
        return out
    with p.open() as f:
        for r in csv.DictReader(f):
            if window and r.get("window") != window:
                continue
            try:
                m = float(r["moneyness"]); d = int(r["dte"])
                px = float(r["close"] or 0); v = float(r["volume"] or 0)
            except (TypeError, ValueError):
                continue
            if not (MNY_LO <= m < MNY_HI) or d < DTE_MIN:
                continue
            if not (PX_MIN <= px <= PX_MAX):
                continue
            out[(r["sym"], r["contract"])][r["date"]] = (px, v, d)
    return out


def hold_returns(src, sessions, vol_min):
    """Return the n-session forward return of every eligible entry."""
    rets = []
    for key, ser in src.items():
        ds = sorted(ser)
        idx = {d: i for i, d in enumerate(ds)}
        for a in ds:
            i = idx[a]
            if i + sessions >= len(ds):
                continue
            b = ds[i + sessions]
            if (iso(b) - iso(a)).days > sessions + 6:
                continue
            pa, va, _ = ser[a]
            pb, vb, _ = ser[b]
            if va < vol_min or vb < vol_min:
                continue
            rets.append(pb / pa - 1)
    return rets


def weekend_returns(src, vol_min):
    """Friday close -> next Monday close."""
    rets = []
    for key, ser in src.items():
        ds = sorted(ser)
        for a, b in zip(ds, ds[1:]):
            if iso(a).weekday() != 4 or iso(b).weekday() != 0:
                continue
            if (iso(b) - iso(a)).days != 3:
                continue
            pa, va, _ = ser[a]
            pb, vb, _ = ser[b]
            if va < vol_min or vb < vol_min:
                continue
            rets.append(pb / pa - 1)
    return rets


def show(lab, rets):
    if len(rets) < 20:
        print(f"  {lab:<34}{len(rets):>7}   too few")
        return None
    mean = st.mean(rets)
    print(f"  {lab:<34}{len(rets):>7}{st.median(rets):>11.2%}{mean:>11.2%}"
          f"{sum(1 for r in rets if r > 0)/len(rets):>10.0%}")
    return mean


def main():
    src = load("live_panel.csv")
    print(f"live_panel.csv   {len(src):,} contract paths  "
          f"(moneyness {MNY_LO}-{MNY_HI}, <= ${PX_MAX}, DTE >= {DTE_MIN})\n")
    print("UNCONDITIONAL RETURNS - no deal in any of these, this is the LOSS leg")
    print(f"  {'':<34}{'n':>7}{'median':>11}{'mean':>11}{'% up':>10}")
    print("  " + "-" * 73)
    res = {}
    for vm, tag in ((10, "vol>=10 both days"), (0, "no volume filter")):
        print(f"  [{tag}]")
        res[("wk", vm)] = show("    Fri close -> Mon close", weekend_returns(src, vm))
        for n in (3, 10):
            res[(n, vm)] = show(f"    {n}-session hold (any entry)",
                                hold_returns(src, n, vm))
    print("\n\nBREAKEVEN AND EXPECTANCY")
    print("  hazard: a Monday carries 1.74x an average session (35% of 121 deals)")
    print("  base:   1 in 6,250 per session unconditional")
    print("  LR:     2.0 for a standing candidate that fired at session 7-8")
    print(f"  payoff: {PAYOFF:.0f}x\n")
    print(f"  {'structure':<30}{'loss':>9}{'breakeven':>13}{'have':>12}"
          f"{'short':>8}{'bleed/cal day':>15}")
    print("  " + "-" * 87)
    per = 1 / 6250.0
    for key, lab, cal, haz, cycles in (
            (("wk", 10), "rent Mondays, vol>=10", 3, 1.74, 1),
            (("wk", 0), "rent Mondays, unfiltered", 3, 1.74, 1),
            ((10, 10), "hold 10 sessions, vol>=10", 14, 10.0, 1),
            ((10, 0), "hold 10 sessions, unfiltered", 14, 10.0, 1)):
        m = res.get(key)
        if m is None:
            continue
        loss = -m
        if loss <= 0:
            print(f"  {lab:<30}{m:>8.2%}   positive even with no deal -"
                  f" check for stale closes")
            continue
        be = loss / (PAYOFF - (1 - loss))
        h = per * haz * 2.0
        e = h * PAYOFF + (1 - h) * (1 - loss) - 1
        print(f"  {lab:<30}{m:>8.2%}{'1 in '+format(1/be,'.0f'):>13}"
              f"{'1 in '+format(1/h,',.0f'):>12}{be/h:>7.1f}x{e/cal:>14.2%}")


if __name__ == "__main__":
    main()
