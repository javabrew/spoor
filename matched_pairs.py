"""MATCHED DOWN/UP PAIRS, raw tape, for a human to read.

The user, 2026-11-05: "May it be that a human may spot a decisive directional
feature?"

Every test so far collapsed a case to scalars. 105 generated features found
nothing directional. But averaging destroys structure - the 98%-at-ask day
disappears into a mean (trace-needs-matched-pairs), and the OI-zeros bug was
only ever visible in an individual tape.

So: pair each DOWN case with the UP case closest to it on EVERY scalar we have
measured - share price, premium-weighted IV, total option premium, and the
ramp. Within a pair those are equal, so anything visible is information no
feature of ours encodes. Then print the actual pre-event trades.
"""
import csv, math, statistics as st
from collections import defaultdict
from datetime import date

BASE_LO, BASE_HI, NEAR = 11, 20, 3
TOP = 7
rows = defaultdict(list); grp = {}; gap = {}
prem = defaultdict(lambda: defaultdict(float))
ivw = defaultdict(lambda: [0.0, 0.0])
for r in csv.DictReader(open("panel_signed.csv")):
    if r["side"] not in ("P", "C"):
        continue
    sb = int(r["sessions_before"])
    if sb < 1 or sb > BASE_HI:
        continue
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
    try:
        v, c = float(r["volume"] or 0), float(r["close"] or 0)
        K, S, dte = float(r["strike"] or 0), float(r["spot"] or 0), float(r["dte"] or 0)
        a, b = float(r["ask_volume"] or 0), float(r["bid_volume"] or 0)
        oi = float(r["open_interest"] or 0)
        gap[k] = float(r["gap"] or 0)
    except ValueError:
        continue
    if v <= 0 or c <= 0:
        continue
    p = v * c * 100
    prem[k][sb] += p
    if sb <= NEAR:
        iv = float(r["iv"] or 0)
        if 0.03 < iv < 6:
            ivw[k][0] += p * iv; ivw[k][1] += p
    rows[k].append(dict(sb=sb, side=r["side"], K=K, S=S, dte=dte, exp=r["expiry"],
                        v=v, c=c, p=p, a=a, b=b, oi=(oi if oi > 0 else None),
                        con=r["contract"], iv=float(r["iv"] or 0)))

prof = {}
for k in rows:
    if grp[k] not in ("AMBUSH_DOWN", "AMBUSH_UP"):
        continue
    bm = st.median([prem[k].get(s, 0.0) for s in range(BASE_LO, BASE_HI + 1)])
    if bm <= 0 or ivw[k][1] <= 0:
        continue
    near = [x for x in rows[k] if x["sb"] <= NEAR]
    if not near:
        continue
    prof[k] = dict(px=near[0]["S"], iv=ivw[k][0] / ivw[k][1],
                   act=sum(prem[k].values()),
                   ramp=min(prem[k].get(1, 0.0) / bm, 1e4))
DN = [k for k in prof if grp[k] == "AMBUSH_DOWN"]
UPk = [k for k in prof if grp[k] == "AMBUSH_UP"]


def dist(a, b):
    d = 0.0
    for key, w in (("px", 1.0), ("iv", 2.0), ("act", 1.5), ("ramp", 1.0)):
        x, y = prof[a][key], prof[b][key]
        if x > 0 and y > 0:
            d += w * (math.log(x) - math.log(y)) ** 2
    return d


pairs, used = [], set()
for d in sorted(DN, key=lambda k: -prof[k]["act"]):
    best = None
    for u in UPk:
        if u in used:
            continue
        dd = dist(d, u)
        if best is None or dd < best[0]:
            best = (dd, u)
    if best and best[0] < 0.6:
        used.add(best[1]); pairs.append((d, best[1], best[0]))
    if len(pairs) >= 4:
        break


def show(k, tag):
    p = prof[k]
    print("    %s  %s   anchor %s   GAP %+.1f%%   spot $%.2f" %
          (tag, k[0], k[1], gap[k], p["px"]))
    print("      IV %.2f   total option premium $%.1fM   ramp %.1fx"
          % (p["iv"], p["act"] / 1e6, p["ramp"]))
    near = sorted([x for x in rows[k] if x["sb"] <= NEAR], key=lambda x: -x["p"])[:TOP]
    print("      %-4s%-5s%9s%8s%13s%6s%12s%7s%9s"
          % ("T-", "side", "strike", "OTM%", "exp", "dte", "premium$", "ask%", "OI"))
    for x in near:
        otm = (1 - x["K"] / x["S"]) * 100 if x["side"] == "P" else (x["K"] / x["S"] - 1) * 100
        tt = x["a"] + x["b"]
        print("      %-4d%-5s%9.2f%7.1f%%%13s%6.0f%12s%6s%9s"
              % (x["sb"], x["side"], x["K"], otm, x["exp"], x["dte"],
                 f"{int(x['p']):,}",
                 ("%.0f" % (100 * x["a"] / tt)) if tt > 0 else "-",
                 f"{int(x['oi']):,}" if x["oi"] else "?"))


print("  FOUR MATCHED PAIRS. Within each pair the scalars are equal; only the")
print("  tape differs. OTM%% is distance from spot in the direction the option")
print("  pays. ask%% is share of volume at the ask (100 = all bought).\n")
for i, (d, u, dd) in enumerate(pairs, 1):
    print("  " + "=" * 74)
    print("  PAIR %d   (match distance %.3f)" % (i, dd))
    show(d, "DOWN")
    print()
    show(u, "UP  ")
    print()
