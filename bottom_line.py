"""THE BOTTOM LINE: debits per winner, and what the winner has to pay.

The user, 2026-11-05: "This stat 55 debits per winner and the winner pays 8x is
what I wanted to see all along."

So both halves get a confidence interval, and the trade-off is tabulated
against the base rate of the universe being scanned - which is the one input
we control, by choosing where to point the scanner.

  debits per winner N = 1 / P(event | fire)
  break-even requires  E[multiple | event]  >=  N
"""
import csv, math, random, statistics as st
from collections import defaultdict

BASE_LO, BASE_HI, THR, TARGET_OTM = 11, 20, 5.0, 0.08
prem = defaultdict(lambda: defaultdict(float)); grp = {}; gap = {}
cand = defaultdict(list)
for r in csv.DictReader(open("panel_signed.csv")):
    if r["side"] not in ("P", "C"):
        continue
    sb = int(r["sessions_before"])
    if sb < 1 or sb > BASE_HI:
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
        if S > 0 and cl > 0 and dte >= 3 and K < S:
            cand[k].append((abs((1 - K / S) - TARGET_OTM), K, S, cl))

ramp = {}
for k, d in prem.items():
    bm = st.median([d.get(s, 0.0) for s in range(BASE_LO, BASE_HI + 1)])
    if bm > 0:
        ramp[k] = d.get(1, 0.0) / bm

wins = []                                     # payoff multiple on a REAL event
for k in ramp:
    if grp[k] != "AMBUSH_DOWN" or ramp[k] < THR or not cand[k]:
        continue
    _, K, S, entry = sorted(cand[k])[0]
    wins.append(max(K - S * (1 + gap[k] / 100.0), 0.0) / entry)

pos = [ramp[k] for k in ramp if grp[k] == "AMBUSH_DOWN"]
neg = [ramp[k] for k in ramp if grp[k] == "CTRL"]
REC = sum(1 for x in pos if x >= THR) / len(pos)
FPR = sum(1 for x in neg if x >= THR) / len(neg)

rnd = random.Random(5)
bw = sorted(st.mean([wins[rnd.randrange(len(wins))] for _ in wins]) for _ in range(6000))
br = sorted(sum(1 for _ in range(len(pos))
                if pos[rnd.randrange(len(pos))] >= THR) / len(pos) for _ in range(6000))
bf = sorted(sum(1 for _ in range(len(neg))
                if neg[rnd.randrange(len(neg))] >= THR) / len(neg) for _ in range(6000))

print("  THE TRADE: ramp >= %.0fx at T-1, buy the put nearest %.0f%% OTM,"
      % (THR, 100 * TARGET_OTM))
print("  exit at intrinsic on the event day. A miss loses the whole debit.\n")
print("  HALF 1 - what a winner pays")
print("    E[multiple | real DOWN event]   %.2fx   95%% CI [%.2f, %.2f]   n=%d"
      % (st.mean(wins), bw[150], bw[5849], len(wins)))
print("    median %.2fx   >=2x: %d   >=5x: %d   >=10x: %d"
      % (st.median(wins), sum(1 for x in wins if x >= 2),
         sum(1 for x in wins if x >= 5), sum(1 for x in wins if x >= 10)))
print("    the mean is tail-driven: top 3 of %d trades are %.0f%% of all proceeds"
      % (len(wins), 100 * sum(sorted(wins)[-3:]) / sum(wins)))
print("\n  HALF 2 - how many debits per winner")
print("    recall at %.0fx   %.0f%%   95%% CI [%.0f%%, %.0f%%]   (%d of %d events)"
      % (THR, 100 * REC, 100 * br[150], 100 * br[5849],
         sum(1 for x in pos if x >= THR), len(pos)))
print("    fires on   %.1f%% of innocent windows   95%% CI [%.1f%%, %.1f%%]   (%d of %d)"
      % (100 * FPR, 100 * bf[150], 100 * bf[5849],
         sum(1 for x in neg if x >= THR), len(neg)))

print("\n\n  THE WHOLE THING, as one table")
print("  the base rate is the ONE input you control - by choosing what to scan\n")
print("    big moves in        P(event|fire)   debits per    winner pays   verdict")
print("    the universe                           winner      (observed)")
for b, lbl in ((0.009, "0.9 per 100  TRUE"), (0.02, "1 in 50"), (0.05, "1 in 20"),
               (0.10, "1 in 10"), (0.123, "1 in 8   BREAK-EVEN"), (0.20, "1 in 5")):
    pe = b * REC / (b * REC + (1 - b) * FPR)
    n = 1 / pe
    ev = st.mean(wins) * pe
    print("    %-20s%12.1f%%%13.0f%12.2fx     %s"
          % (lbl, 100 * pe, n, st.mean(wins),
             "%+.0f%%" % (100 * (ev - 1)) + ("  PROFITABLE" if ev > 1 else "")))
need = 1 / (0.009 * REC / (0.009 * REC + (1 - 0.009) * FPR))
print("\n    At the TRUE base rate you need a winner paying %.0fx. You get %.1fx."
      % (need, st.mean(wins)))
print("    Equivalently: hold the %.1fx payoff and you need the fire rate on"
      % st.mean(wins))
print("    innocent windows down from %.1f%% to %.2f%%  - a %.0fx purification."
      % (100 * FPR, 100 * 0.009 * REC * (st.mean(wins) - 1) / (1 - 0.009),
         FPR / (0.009 * REC * (st.mean(wins) - 1) / (1 - 0.009))))
