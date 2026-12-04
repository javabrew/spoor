"""Do the winners pay 5x+? The payoff distribution per fire, not the hit rate.

The user, 2026-11-05: "We don't care what quiet's do. We care if we get > 5x on
some. This way we will beat 4 false positives."

Correct framing for long options, and my implied-move test answered a different
question. A long put that expires worthless loses 100%; one that returns 5x
pays for four of them. So what matters is the PAYOFF DISTRIBUTION, carried by
the tail ([[spoor-existence-vs-prediction]]: 10 of 2,221 trades were 82% of the
payoff).

TRADE, fixed in advance, no hindsight in the construction:
  at T-1, on every case where the ramp >= 5x, buy the PUT nearest 8% OTM
  (otm-strike-choice: ~half the expected move) whose expiry is after the anchor.
  Entry = that contract's own close in the panel at T-1.
  Exit   = intrinsic value at the anchor. This IGNORES remaining time value, so
           it UNDERSTATES winners. Conservative on purpose.
  Multiple = exit / entry. A worthless expiry is 0.0x, i.e. -100%.
"""
import csv, math, statistics as st
from collections import defaultdict

BASE_LO, BASE_HI, THR, TARGET_OTM = 11, 20, 5.0, 0.08
prem = defaultdict(lambda: defaultdict(float)); grp = {}; gap = {}
cand = defaultdict(list)                 # case -> candidate puts at T-1
for r in csv.DictReader(open("panel_signed.csv")):
    sb = int(r["sessions_before"])
    if sb < 1 or sb > BASE_HI or r["side"] not in ("P", "C"):
        continue
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
    try:
        v, c = float(r["volume"] or 0), float(r["close"] or 0)
        gap[k] = float(r["gap"] or 0)
    except ValueError:
        continue
    if v > 0 and c > 0:
        prem[k][sb] += v * c * 100
    if sb == 1 and r["side"] == "P":
        try:
            K, S, dte, cl = (float(r["strike"]), float(r["spot"]),
                             float(r["dte"]), float(r["close"]))
        except (TypeError, ValueError):
            continue
        # expiry must survive to the anchor: dte counts calendar days, the
        # anchor is 1 trading session away, so require dte >= 3
        if S > 0 and cl > 0 and dte >= 3 and K < S:
            cand[k].append((abs((1 - K / S) - TARGET_OTM), K, S, cl, dte))

trades = []
for k, d in prem.items():
    bm = st.median([d.get(s, 0.0) for s in range(BASE_LO, BASE_HI + 1)])
    if bm <= 0 or d.get(1, 0.0) / bm < THR or not cand[k]:
        continue
    _, K, S, entry, dte = sorted(cand[k])[0]
    s_end = S * (1 + gap[k] / 100.0)
    exitv = max(K - s_end, 0.0)
    trades.append(dict(arm=grp[k], case=k, otm=100 * (1 - K / S), entry=entry,
                       mult=exitv / entry, gap=gap[k]))

n = len(trades)
print("  %d fires with a tradeable ~%.0f%% OTM put at T-1\n" % (n, 100 * TARGET_OTM))
print("    %-14s%6s%11s%11s%10s%10s%10s"
      % ("arm", "n", "med mult", "mean mult", ">=2x", ">=5x", ">=10x"))
for a in ("AMBUSH_DOWN", "AMBUSH_UP", "CTRL"):
    t = [x for x in trades if x["arm"] == a]
    if not t:
        continue
    m = [x["mult"] for x in t]
    print("    %-14s%6d%10.2fx%10.2fx%10d%10d%10d"
          % (a, len(t), st.median(m), st.mean(m),
             sum(1 for x in m if x >= 2), sum(1 for x in m if x >= 5),
             sum(1 for x in m if x >= 10)))

m = [x["mult"] for x in trades]
print("\n    ALL FIRES  n=%d" % n)
print("      median    %.2fx" % st.median(m))
print("      MEAN      %.2fx   <- equal size on every fire, 1.00x = break even"
      % st.mean(m))
print("      >=2x  %d of %d (%.0f%%)    >=5x  %d (%.0f%%)    >=10x  %d (%.0f%%)"
      % (sum(1 for x in m if x >= 2), n, 100 * sum(1 for x in m if x >= 2) / n,
         sum(1 for x in m if x >= 5), 100 * sum(1 for x in m if x >= 5) / n,
         sum(1 for x in m if x >= 10), 100 * sum(1 for x in m if x >= 10) / n))
print("      total return on equal-sized bets: %+.0f%%" % (100 * (st.mean(m) - 1)))
tops = sorted(trades, key=lambda x: -x["mult"])[:8]
print("\n    the tail - biggest 8 payoffs")
print("      %-10s%-12s%9s%9s%10s%9s" % ("sym", "arm", "OTM%", "entry$", "gap%", "mult"))
for x in tops:
    print("      %-10s%-12s%8.1f%%%9.2f%9.1f%%%8.1fx"
          % (x["case"][0], x["arm"].replace("AMBUSH_", ""), x["otm"],
             x["entry"], x["gap"], x["mult"]))
tot = sum(m)
print("\n    top 3 payoffs are %.0f%% of all gross proceeds"
      % (100 * sum(x["mult"] for x in tops[:3]) / tot if tot else 0))

# ---- correction 1: can you actually fill these? ----------------------------
# A $0.05 option quotes something like 0.01 x 0.10. The panel's close is a MARK,
# not an executable price. deep-otm-put-side-is-known: at $0.10 the median trade
# is $223 - no size available. Impose an entry-price floor and pay the mark.
print("\n\n  CORRECTION 1 - entry price floor (the mark is not a fill)")
print("    %-16s%7s%11s%11s%10s%14s" % ("min entry", "n", "med mult", "MEAN mult", ">=5x", "equal-bet P&L"))
for flo in (0.0, 0.10, 0.25, 0.50, 1.00):
    t = [x for x in trades if x["entry"] >= flo]
    if len(t) < 20:
        print("    $%-15.2f  too few" % flo); continue
    m = [x["mult"] for x in t]
    print("    $%-15.2f%7d%10.2fx%10.2fx%10d%12.0f%%"
          % (flo, len(t), st.median(m), st.mean(m),
             sum(1 for x in m if x >= 5), 100 * (st.mean(m) - 1)))

# ---- correction 2: the pool is not the world -------------------------------
# 70% of fires here are real movers. In a random universe the fire mix is
# dominated by quiet windows, which pay 0.00x every time.
print("\n  CORRECTION 2 - the same trade at the TRUE base rate")
dn = [x["mult"] for x in trades if x["arm"] == "AMBUSH_DOWN"]
Edn = st.mean(dn)
RECALL, FPR = 0.55, 0.28          # measured at the 5x threshold: 48/88 and 85/300
print("    E[multiple | a real DOWN event] = %.2fx   (n=%d)" % (Edn, len(dn)))
print("    at 5x the filter catches %.0f%% of events and fires on %.0f%% of non-events"
      % (100 * RECALL, 100 * FPR))
print("\n    %-28s%14s%16s%14s" % ("ambush DOWN frequency", "P(event|fire)", "E[mult|fire]", "P&L/trade"))
for b, lbl in ((len([x for x in trades if x['arm']=='AMBUSH_DOWN'])/len(trades), "this pool, as constructed"),
               (0.05, "1 in 20 windows"),
               (0.02, "1 in 50 windows"),
               (0.009, "TRUE ~0.9 per 100")):
    if lbl.startswith("this pool"):
        pe = b
    else:
        pe = b * RECALL / (b * RECALL + (1 - b) * FPR)
    em = pe * Edn
    print("    %-28s%13.1f%%%15.2fx%12.0f%%" % (lbl, 100 * pe, em, 100 * (em - 1)))
print("\n    break-even needs P(event|fire) >= %.1f%%, i.e. E[mult|event] x P = 1.00"
      % (100 / Edn))
