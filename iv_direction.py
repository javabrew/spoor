"""Were the calls BOUGHT or SOLD? Inferred from implied volatility.

Daily candles carry no trade direction - an opening trade has a buyer and a
seller, so open-interest change cannot distinguish them. That is why the
earlier "net direction" test was vacuous.

But aggressive BUYING lifts implied vol and aggressive SELLING compresses it.
Every input needed to solve for IV is already on disk: close, spot, strike,
days to expiry. So direction is derivable without new collection.

TWO MEASURES, the second being the sharper one:

  iv_lift     volume-weighted IV on the 3 signal sessions, divided by
              volume-weighted IV on the baseline sessions 4-20. Mixes
              contracts, so a shift in WHICH strikes trade moves it too.
  div_peak    per CONTRACT, its IV on its own heaviest-volume day minus its IV
              the prior session. Same contract, consecutive days, so the strike
              mix and the vol surface shape are held fixed. This isolates the
              IV move at the moment the volume arrived.

A positive div_peak means the heavy volume arrived with IV rising - bought.
Negative means IV fell as volume arrived - sold.

EARNINGS are kept as the benign control: IV rises into every earnings date
whether or not anyone is informed, so if earnings and positives lift IV alike,
the lift is just event anticipation.

Restricted to moneyness 1.00-1.30, price >= $0.05, DTE >= 7 - an IV solved from
a 2-cent quote or a 3-day option is noise.

Usage:  python3.12 study/spoor/iv_direction.py
"""
import csv
import math
import pathlib
import statistics as st
from collections import defaultdict

H = pathlib.Path(__file__).parent
SRC = [("panel_full.csv", "pre", "POSITIVE"),
       ("panel_nonma.csv", "pre", "POSITIVE"),
       ("panel_full.csv", "ctrl", "FAKE"),
       ("panel_nonma.csv", "ctrl", "FAKE"),
       ("panel_earn.csv", "pre", "EARNINGS")]
R = 0.045
MNY_LO, MNY_HI, PX_MIN, DTE_MIN = 1.00, 1.30, 0.05, 7
SIG_N = 3


def _nd(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def bs_call(S, K, T, sig):
    if sig <= 0 or T <= 0:
        return max(0.0, S - K)
    d1 = (math.log(S / K) + (R + sig * sig / 2) * T) / (sig * math.sqrt(T))
    d2 = d1 - sig * math.sqrt(T)
    return S * _nd(d1) - K * math.exp(-R * T) * _nd(d2)


def iv(price, S, K, T):
    """Bisection. None when the price is outside what the model can produce."""
    if T <= 0 or S <= 0 or K <= 0 or price <= 0:
        return None
    intr = max(0.0, S - K * math.exp(-R * T))
    if price <= intr + 1e-6 or price >= S:
        return None
    lo, hi = 1e-4, 6.0
    if bs_call(S, K, T, hi) < price:
        return None
    for _ in range(60):
        mid = (lo + hi) / 2
        if bs_call(S, K, T, mid) < price:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def mwu(a, b):
    n1, n2 = len(a), len(b)
    if n1 < 5 or n2 < 5:
        return float("nan")
    av = sorted(a + b)
    rk = {}
    i = 0
    while i < len(av):
        j = i
        while j + 1 < len(av) and av[j + 1] == av[i]:
            j += 1
        rk[av[i]] = (i + j) / 2 + 1
        i = j + 1
    u = sum(rk[x] for x in a) - n1 * (n1 + 1) / 2
    sd = math.sqrt(n1 * n2 * (n1 + n2 + 1) / 12)
    if sd == 0:
        return float("nan")
    z = (u - n1 * n2 / 2) / sd
    return 2 * (1 - _nd(abs(z)))


def main():
    # (group, sym) -> contract -> session -> (iv, volume)
    data = defaultdict(lambda: defaultdict(dict))
    for panel, w, lab in SRC:
        p = H / panel
        if not p.exists():
            continue
        with p.open() as f:
            for r in csv.DictReader(f):
                if r.get("window") != w:
                    continue
                try:
                    s = int(r["sessions_before"]); d = int(r["dte"])
                    m = float(r["moneyness"]); px = float(r["close"] or 0)
                    v = float(r["volume"] or 0); K = float(r["strike"])
                    S = float(r["spot"])
                except (TypeError, ValueError):
                    continue
                if not (1 <= s <= 20) or d < DTE_MIN:
                    continue
                if not (MNY_LO <= m < MNY_HI) or px < PX_MIN:
                    continue
                sig = iv(px, S, K, d / 365.0)
                if sig is None:
                    continue
                data[(lab, r["sym"])][r["contract"]][s] = (sig, v)

    out = defaultdict(lambda: defaultdict(list))
    for (lab, sym), cons in data.items():
        sig_iv = sig_v = base_iv = base_v = 0.0
        dpk = []
        for con, ser in cons.items():
            for s, (x, v) in ser.items():
                if v <= 0:
                    continue
                if s <= SIG_N:
                    sig_iv += x * v; sig_v += v
                elif s <= 20:
                    base_iv += x * v; base_v += v
            # IV move on this contract's own heaviest day vs the prior session
            traded = {s: t for s, t in ser.items() if t[1] > 0}
            if traded:
                pk = max(traded, key=lambda s: traded[s][1])
                prev = pk + 1          # sessions count BACKWARD from the event
                if prev in ser:
                    dpk.append((ser[pk][0] - ser[prev][0], traded[pk][1]))
        if sig_v > 0 and base_v > 0:
            out[lab]["iv_lift"].append((sig_iv / sig_v) / (base_iv / base_v))
        if dpk:
            tw = sum(w for _, w in dpk)
            out[lab]["div_peak"].append(sum(d * w for d, w in dpk) / tw)

    labs = ["POSITIVE", "FAKE", "EARNINGS"]
    print("IMPLIED-VOL DIRECTION  (rising IV on volume = BOUGHT)")
    print(f"  n: " + "  ".join(f"{l} {len(out[l]['div_peak'])}" for l in labs) + "\n")
    print(f"  {'measure':<16}" + "".join(f"{l:>12}" for l in labs)
          + f"{'P vs F':>9}{'E vs F':>9}")
    print("  " + "-" * 64)
    for k, f in (("iv_lift", "{:>11.3f} "), ("div_peak", "{:>11.4f} ")):
        pv, fv, ev = (out[l][k] for l in labs)
        if len(pv) < 5 or len(fv) < 5:
            continue
        print(f"  {k:<16}"
              + "".join(f.format(st.median(x)) for x in (pv, fv, ev))
              + f"{mwu(pv,fv):>8.3f}{mwu(ev,fv):>9.3f}")
    print("\n  sign of div_peak = net direction of the heavy flow")
    for l in labs:
        v = out[l]["div_peak"]
        if not v:
            continue
        up = sum(1 for x in v if x > 0)
        print(f"    {l:<10}median {st.median(v):+.4f}   IV rose in "
              f"{up}/{len(v)} = {up/len(v):.0%}  -> "
              f"{'BOUGHT' if st.median(v)>0 else 'SOLD'}")


if __name__ == "__main__":
    main()
