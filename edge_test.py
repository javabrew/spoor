"""Is there an EDGE in the 53 intraday cases? The literal trade, not an AUC.

Rank cases by d_persist (put-wing persistence minus call-wing). High = bet
DOWN, buy the put wing. Low = bet UP, buy the call wing. Enter at the span-1
close (the last session before the anchor), exit at the anchor close.
Equal DOLLARS across the OTM strikes of the chosen wing.

This is EVENT-CONDITIONAL: it assumes you already know a big move is coming,
which is what IV tells you at AUC 0.816 and charges you for in the premium.
The edge claimed here is DIRECTION only, which is the one thing the market is
roughly neutral on.

READ IT WITH THE CAVEATS. 53 cases. The feature was chosen from 9 tested. No
holdout. Entry is a 1h bar close, not a fill. So this is indicative of
magnitude and sign, not a backtest.

Usage:  python3.12 study/spoor/edge_test.py [win] [cost]
"""
import csv, pathlib, random, statistics as st, sys
from collections import defaultdict
from datetime import datetime

H = pathlib.Path(__file__).parent
WIN = int(sys.argv[1]) if len(sys.argv) > 1 else 7
COST = float(sys.argv[2]) if len(sys.argv) > 2 else 0.05

rows = list(csv.DictReader(open(H / "panel_intra.csv")))
case = defaultdict(list)
for r in rows:
    try:
        r["_k"] = float(r["strike"]); r["_c"] = float(r["close"] or 0)
        r["_v"] = float(r["volume"] or 0)
        r["_bv"] = float(r["bid_volume"] or 0); r["_av"] = float(r["ask_volume"] or 0)
        r["_ts"] = datetime.fromisoformat(r["ts"])
    except (TypeError, ValueError):
        continue
    case[(r["grp"], r["sym"], r["anchor"])].append(r)


def build(rs):
    anchor = rs[0]["anchor"]
    days = sorted({r["date"] for r in rs})
    pre = [d for d in days if d < anchor]
    if len(pre) < 3 or anchor not in days:
        return None
    span = set(pre[-WIN:])
    s1 = pre[-1]
    # d_persist over the measurement span
    pers = {}
    for side in ("P", "C"):
        bars = defaultdict(float)
        tot = 0.0
        for r in rs:
            if r["side"] != side or r["date"] not in span:
                continue
            bars[r["_ts"]] += r["_av"] - r["_bv"]
            tot += r["_av"] + r["_bv"]
        sg = list(bars.values())
        ta = sum(abs(x) for x in sg) or 1.0
        pers[side] = sum(sg) / ta
    dper = pers["P"] - pers["C"]
    # entry prices: last bar of span 1, per contract. exit: last bar on anchor
    ent, exi = {}, {}
    for r in rs:
        cn = r["contract"]
        if r["date"] == s1:
            if cn not in ent or r["_ts"] > ent[cn][0]:
                ent[cn] = (r["_ts"], r["_c"], r["side"], r["_k"])
        elif r["date"] == anchor:
            if cn not in exi or r["_ts"] > exi[cn][0]:
                exi[cn] = (r["_ts"], r["_c"])
    return dict(dper=dper, ent=ent, exi=exi, grp=rs[0]["grp"],
                sym=rs[0]["sym"], anchor=anchor, gap=float(rs[0]["gap"]))


def trade(c, side, cost):
    """equal dollars across OTM strikes of `side`; returns (cost, proceeds, n)"""
    ks = [(cn, k) for cn, (t, p, sd, k) in c["ent"].items()
          if sd == side and p > 0 and cn in c["exi"]]
    if not ks:
        return None
    # OTM only: need a spot proxy - use the median strike of traded contracts
    allk = sorted(k for cn, (t, p, sd, k) in c["ent"].items())
    spot = st.median(allk)
    sel = [(cn, k) for cn, k in ks if (k < spot if side == "P" else k > spot)]
    if not sel:
        return None
    per = 1.0 / len(sel)
    tc = tp = 0.0
    for cn, k in sel:
        buy = c["ent"][cn][1] * (1 + cost)
        if buy <= 0:
            continue
        q = per / buy
        tc += q * buy
        tp += q * c["exi"][cn][1] * (1 - cost)
    return (tc, tp, len(sel)) if tc > 0 else None


cs = [x for x in (build(v) for v in case.values()) if x]
cs = [c for c in cs if c["ent"] and c["exi"]]
print(f"  tradeable cases {len(cs)}   "
      f"DOWN {sum(1 for c in cs if c['grp']=='AMBUSH_DOWN')}   "
      f"UP {sum(1 for c in cs if c['grp']=='AMBUSH_UP')}")
dp = sorted(c["dper"] for c in cs)
print(f"  d_persist  q1 {dp[len(dp)//4]:+.2f}  med {dp[len(dp)//2]:+.2f}  "
      f"q3 {dp[3*len(dp)//4]:+.2f}")

print(f"\n  TRADE: d_persist > hi -> buy PUTS,  < lo -> buy CALLS."
      f"  cost {COST*100:.0f}% each way")
print(f"    {'cut':<12}{'trades':>8}{'hit rate':>10}{'total ret':>11}"
      f"{'per trade':>11}{'95% CI per trade':>20}")
print("    " + "-" * 72)
random.seed(314)
for q in (0.50, 0.40, 0.33, 0.25):
    hi = dp[int((1 - q) * len(dp))]
    lo = dp[int(q * len(dp))]
    legs = []
    for c in cs:
        if c["dper"] > hi:
            side, bet = "P", "AMBUSH_DOWN"
        elif c["dper"] < lo:
            side, bet = "C", "AMBUSH_UP"
        else:
            continue
        r = trade(c, side, COST)
        if not r:
            continue
        legs.append((r[0], r[1], c["grp"] == bet))
    if len(legs) < 8:
        print(f"    {('top/bot '+str(int(q*100))+'%'):<12}{len(legs):>8}   too few")
        continue
    tc = sum(x[0] for x in legs); tp = sum(x[1] for x in legs)
    hit = sum(1 for x in legs if x[2]) / len(legs)
    rets = [(x[1] / x[0] - 1) for x in legs if x[0] > 0]
    bs = []
    for _ in range(4000):
        s = [random.choice(rets) for _ in rets]
        bs.append(st.mean(s))
    bs.sort()
    print(f"    {('top/bot '+str(int(q*100))+'%'):<12}{len(legs):>8}{hit:>10.0%}"
          f"{(tp/tc-1)*100:>10.0f}%{st.mean(rets)*100:>10.0f}%"
          f"   [{bs[int(.025*len(bs))]*100:>+5.0f}%,{bs[int(.975*len(bs))]*100:>+5.0f}%]")

print(f"\n  BENCHMARK - buy the SAME wing on every case, no signal at all:")
for side, lbl in (("P", "always puts"), ("C", "always calls")):
    legs = [trade(c, side, COST) for c in cs]
    legs = [x for x in legs if x]
    if not legs:
        continue
    tc = sum(x[0] for x in legs); tp = sum(x[1] for x in legs)
    rets = [x[1] / x[0] - 1 for x in legs]
    print(f"    {lbl:<14}{len(legs):>8}{'':>10}{(tp/tc-1)*100:>10.0f}%"
          f"{st.mean(rets)*100:>10.0f}%")

# ---- PERMUTATION TEST: does the SIGNAL add anything, or is it the sample? ----
# Absolute returns here are meaningless - 100% of cases are 15-60% movers, so
# any option pays. Buying calls blindly beat the signal above. The only honest
# question is whether the REAL d_persist ordering beats a RANDOM one on the
# same cases and the same trade rule.
print(f"\n  PERMUTATION TEST - real signal vs 2,000 shuffles of it")
print(f"    {'cut':<12}{'real/trade':>12}{'shuffled mean':>15}"
      f"{'shuffled 95th':>15}{'percentile':>12}")
print("    " + "-" * 66)
random.seed(27)
for q in (0.50, 0.33, 0.25):
    def run(order):
        dpv = sorted(order)
        hi = dpv[int((1 - q) * len(dpv))]
        lo = dpv[int(q * len(dpv))]
        rr = []
        for c, d in zip(cs, order):
            side = "P" if d > hi else ("C" if d < lo else None)
            if side is None:
                continue
            t = trade(c, side, COST)
            if t:
                rr.append(t[1] / t[0] - 1)
        return st.mean(rr) if len(rr) >= 8 else None

    real = run([c["dper"] for c in cs])
    if real is None:
        continue
    sh = []
    base = [c["dper"] for c in cs]
    for _ in range(2000):
        p = base[:]
        random.shuffle(p)
        v = run(p)
        if v is not None:
            sh.append(v)
    sh.sort()
    pct = 100.0 * sum(1 for x in sh if x < real) / len(sh)
    print(f"    {('top/bot '+str(int(q*100))+'%'):<12}{real*100:>11.0f}%"
          f"{st.mean(sh)*100:>14.0f}%{sh[int(.95*len(sh))]*100:>14.0f}%"
          f"{pct:>11.0f}%")
print(f"\n    percentile is where the real signal lands in the shuffled"
      f" distribution.\n    50% = indistinguishable from random. >95% would be"
      f" a real effect.")
