"""Does pre-earnings DAILY flow balance out, while 5-minute flow does not?

The user, 2026-11-05: "pre-earnings daily flow balances everything out."

A precise mechanism, and it resolves a contradiction I had been treating as a
puzzle: the DAILY earnings test gave AUC 0.506 on 2,062 cases, while the
5-MINUTE earnings cell gave +22.5 pt. If pre-earnings flow is two-sided -
hedgers, premium sellers and speculators on both wings - then summing a session
nets it to ~0.50 ask share whatever is underneath, and the one-sided orders
vanish into the average.

THE TEST, on the SAME cases and the SAME bars, so nothing differs but the
aggregation:
  (a) roll the 5-minute bars up to contract-DAYS and measure ask share
  (b) leave them at 5 minutes and count one-sided bars
If (a) is flat across DOWN/UP while (b) separates, the mechanism is confirmed
and daily resolution is not merely weaker - it is destructive.
"""
import csv, json, math, pathlib, random, statistics as st
from collections import defaultdict
from datetime import date

cal = json.loads(pathlib.Path("data/earn_cal.json").read_text())
ed = {s: {d for d, _ in v["ev"] if d}
      for s, v in cal.items() if isinstance(v, dict) and v.get("ev")}


def is_earn(sym, anchor, pad=4):
    ds = ed.get(sym)
    if not ds:
        return None
    a = date.fromisoformat(anchor)
    return any(abs((date.fromisoformat(x) - a).days) <= pad
               for x in ds if len(x) == 10)


def f(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


MEAS_LO, MEAS_HI, PREM_MIN, ASK_MIN = 1, 7, 25000.0, 0.60
bars = defaultdict(list); spot_at = defaultdict(dict)
grp = {}; gap = {}; dates = defaultdict(set)
for r in csv.DictReader(open("panel_parts.csv")):
    k = (r["sym"], r["anchor"])
    if r["date"] >= r["anchor"]:
        continue
    grp[k] = r["grp"]; gap[k] = f(r["gap"], 0.0); dates[k].add(r["date"])
    if r["side"] == "EQ":
        c = f(r["close"])
        if c:
            spot_at[k][r["ts"]] = c
        continue
    if r["side"] != "P":
        continue
    v, c = f(r["volume"], 0.0) or 0.0, f(r["close"], 0.0) or 0.0
    a, b = f(r["ask_volume"]), f(r["bid_volume"])
    if v <= 0 or c <= 0 or a is None or b is None:
        continue
    bars[k].append(dict(ts=r["ts"], date=r["date"], con=r["contract"],
                        K=f(r["strike"], 0.0) or 0.0, v=v, p=v * c * 100, a=a, b=b))

span = {}
for k, ds in dates.items():
    for i, d in enumerate(sorted(ds, reverse=True), start=1):
        span[(k, d)] = i

cases = [k for k in bars if is_earn(k[0], k[1]) is True]
M = {}
for k in cases:
    sel = [x for x in bars[k]
           if span.get((k, x["date"])) and MEAS_LO <= span[(k, x["date"])] <= MEAS_HI]
    if not sel:
        continue
    # (a) DAILY roll-up: sum each contract-day, then weight by premium
    byday = defaultdict(lambda: [0.0, 0.0, 0.0])
    for x in sel:
        d = byday[(x["con"], x["date"])]
        d[0] += x["a"]; d[1] += x["b"]; d[2] += x["p"]
    num = den = 0.0
    for a_, b_, p_ in byday.values():
        if a_ + b_ > 0:
            num += p_ * a_ / (a_ + b_); den += p_
    daily_ask = num / den if den else None
    # how many contract-DAYS look one-sided once summed?
    d_one = sum(1 for a_, b_, p_ in byday.values()
                if a_ + b_ > 0 and p_ >= PREM_MIN and a_ / (a_ + b_) > ASK_MIN)
    # (b) 5-MINUTE: how many individual bars look one-sided?
    m_one = sum(1 for x in sel
                if x["a"] + x["b"] > 0 and x["p"] >= PREM_MIN
                and x["a"] / (x["a"] + x["b"]) > ASK_MIN)
    if daily_ask is None:
        continue
    M[k] = dict(daily_ask=daily_ask, d_one=d_one, m_one=m_one,
                down=gap[k] < 0, ncd=len(byday), nbar=len(sel))

D = [k for k in M if M[k]["down"]]; U = [k for k in M if not M[k]["down"]]
print("  %d earnings cases   %d DOWN / %d UP   spans %d..%d\n"
      % (len(M), len(D), len(U), MEAS_LO, MEAS_HI))


def boot(A, B, fn, nb=6000, seed=5):
    rnd = random.Random(seed); o = []
    for _ in range(nb):
        o.append(fn([A[rnd.randrange(len(A))] for _ in A])
                 - fn([B[rnd.randrange(len(B))] for _ in B]))
    o.sort()
    return fn(A) - fn(B), o[int(.025 * nb)], o[int(.975 * nb)]


print("  (a) AGGREGATED TO DAILY - premium-weighted put ask share per case")
med = lambda ks: st.median([M[k]["daily_ask"] for k in ks])
d, lo, hi = boot(D, U, med)
print("      DOWN %.3f    UP %.3f    difference %+.3f  95%% CI [%+.3f, %+.3f]  %s"
      % (med(D), med(U), d, lo, hi, "SEPARATES" if (lo > 0 or hi < 0) else "FLAT"))
rate_d = lambda ks: sum(1 for k in ks if M[k]["d_one"] > 0) / len(ks)
d2, lo2, hi2 = boot(D, U, rate_d, seed=7)
print("      share of cases with a one-sided contract-DAY >= $25k:")
print("      DOWN %.0f%%   UP %.0f%%   difference %+.1f pt  95%% CI [%+.1f, %+.1f]  %s"
      % (100 * rate_d(D), 100 * rate_d(U), 100 * d2, 100 * lo2, 100 * hi2,
         "SEPARATES" if lo2 > 0 else "FLAT"))

print("\n  (b) LEFT AT 5 MINUTES - same bars, same cases, no roll-up")
rate_m = lambda ks: sum(1 for k in ks if M[k]["m_one"] > 0) / len(ks)
d3, lo3, hi3 = boot(D, U, rate_m, seed=9)
print("      share of cases with a one-sided 5-MINUTE BAR >= $25k:")
print("      DOWN %.0f%%   UP %.0f%%   difference %+.1f pt  95%% CI [%+.1f, %+.1f]  %s"
      % (100 * rate_m(D), 100 * rate_m(U), 100 * d3, 100 * lo3, 100 * hi3,
         "SEPARATES" if lo3 > 0 else "FLAT"))

print("\n  WHAT THE ROLL-UP DESTROYS")
tb = sum(M[k]["nbar"] for k in M); tc = sum(M[k]["ncd"] for k in M)
mo = sum(M[k]["m_one"] for k in M); do_ = sum(M[k]["d_one"] for k in M)
print("      %s 5-minute bars collapse into %s contract-days (%.1f bars each)"
      % (f"{tb:,}", f"{tc:,}", tb / tc if tc else 0))
print("      one-sided >=$25k objects: %d at 5 minutes -> %d after the roll-up"
      % (mo, do_))
print("      median per-case daily ask share %.3f  (0.50 = perfectly balanced)"
      % st.median([M[k]["daily_ask"] for k in M]))
