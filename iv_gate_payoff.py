"""Does LOW IV pay more? The user's point, tested on the payoff not the AUC.

The user, 2026-11-05: "High IV = earnings included = expensive options = market
'knows' some. Maybe exclude earnings."

Earnings are already out: ambush_draw.py requires an 8-K that is NOT item 2.02.
But the deeper claim stands on its own - if high IV means the market has
already priced the move, then the CHEAP trades should pay a bigger multiple,
and the 8.23x average is being dragged down by expensive ones. That also
matches iv-gate-was-the-wrong-filter: in this cell IV is a DISQUALIFIER.

Tested on the 8%-OTM put trade at T-1, split by the case's own near-window
premium-weighted IV.
"""
import csv, json, math, pathlib, random, statistics as st
from collections import defaultdict
from datetime import date

BASE_LO, BASE_HI, THR, TARGET_OTM = 11, 20, 5.0, 0.08
prem = defaultdict(lambda: defaultdict(float)); grp = {}; gap = {}
cand = defaultdict(list); ivw = defaultdict(lambda: [0.0, 0.0])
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
        iv = float(r["iv"] or 0)
        if sb <= 3 and 0.03 < iv < 6:
            ivw[k][0] += v * c * 100 * iv; ivw[k][1] += v * c * 100
    if sb == 1 and r["side"] == "P":
        try:
            K, S, dte, cl = (float(r["strike"]), float(r["spot"]),
                             float(r["dte"]), float(r["close"]))
        except (TypeError, ValueError):
            continue
        if S > 0 and cl > 0 and dte >= 3 and K < S:
            cand[k].append((abs((1 - K / S) - TARGET_OTM), K, S, cl))

# cross-check: any AMBUSH anchor sitting on an earnings date after all?
cal = json.loads(pathlib.Path("data/earn_cal.json").read_text())
edates = {}
for sym, v in cal.items():
    if isinstance(v, dict) and v.get("ev"):
        edates[sym] = {d for d, _ in v["ev"]}
near_earn = 0; checked = 0
for k in grp:
    if grp[k] != "AMBUSH_DOWN":
        continue
    checked += 1
    ad = date.fromisoformat(k[1])
    for d in edates.get(k[0], ()):
        try:
            if abs((date.fromisoformat(d) - ad).days) <= 4:
                near_earn += 1; break
        except ValueError:
            pass
print("  EARNINGS CROSS-CHECK (independent of the 8-K rule)")
print("    %d of %d AMBUSH_DOWN anchors fall within 4 days of an earnings date"
      % (near_earn, checked))
print("    -> %.0f%% contamination\n" % (100 * near_earn / checked))

trades = []
for k in prem:
    if grp[k] != "AMBUSH_DOWN" or not cand[k] or ivw[k][1] <= 0:
        continue
    bm = st.median([prem[k].get(s, 0.0) for s in range(BASE_LO, BASE_HI + 1)])
    if bm <= 0 or prem[k].get(1, 0.0) / bm < THR:
        continue
    _, K, S, entry = sorted(cand[k])[0]
    trades.append(dict(iv=ivw[k][0] / ivw[k][1], entry=entry,
                       mult=max(K - S * (1 + gap[k] / 100.0), 0.0) / entry))

print("  PAYOFF BY THE CASE'S OWN IV   (n=%d winning-eligible fires)" % len(trades))
srt = sorted(trades, key=lambda x: x["iv"])
t = len(srt) // 3
print("    %-18s%7s%10s%12s%12s%9s" % ("IV tercile", "n", "med IV", "med mult", "MEAN mult", ">=5x"))
for lbl, ch in (("low IV", srt[:t]), ("mid IV", srt[t:2 * t]), ("high IV", srt[2 * t:])):
    m = [x["mult"] for x in ch]
    print("    %-18s%7d%10.2f%11.2fx%11.2fx%9d"
          % (lbl, len(ch), st.median([x["iv"] for x in ch]),
             st.median(m), st.mean(m), sum(1 for x in m if x >= 5)))

lo_, hi_ = srt[:t], srt[2 * t:]
rnd = random.Random(7); bs = []
for _ in range(6000):
    bs.append(st.mean([lo_[rnd.randrange(len(lo_))]["mult"] for _ in lo_])
              - st.mean([hi_[rnd.randrange(len(hi_))]["mult"] for _ in hi_]))
bs.sort()
d = st.mean([x["mult"] for x in lo_]) - st.mean([x["mult"] for x in hi_])
print("\n    low IV minus high IV, mean multiple: %+.2fx   95%% CI [%+.2f, %+.2f]   %s"
      % (d, bs[150], bs[5849],
         "LOW IV PAYS MORE" if bs[150] > 0 else "no difference"))
print("    all fires mean %.2fx" % st.mean([x["mult"] for x in trades]))

# what the low-IV gate does to the break-even universe
REC_ALL = 0.55
print("\n  WHAT THAT DOES TO THE REQUIREMENT")
print("    %-20s%12s%16s%22s" % ("gate", "E[mult|event]", "debits needed", "break-even universe"))
for lbl, ch in (("no IV gate", trades), ("low-IV third only", lo_)):
    e = st.mean([x["mult"] for x in ch])
    print("    %-20s%11.2fx%15.0f%19s" % (lbl, e, e, "1 in %.0f windows" % (e / REC_ALL * 0.236 / (1 - 0) * 1)))
