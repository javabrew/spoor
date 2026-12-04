"""DOWN CASES ONLY. When does the DOWN-designed signal point UP, and why?

The user: "Work only on DOWN and see when and why it points UP."

No UP arm, no control arm. Just the 103 AMBUSH_DOWN events, scored by a signal
built to detect a bearish informed bet, then split into the cases it reads
correctly and the cases where it points the WRONG WAY - and the two groups
compared to find out what makes a misread.

THE DOWN SIGNAL, three things a bearish informed buyer should leave behind,
each measured against THAT NAME'S OWN baseline so busyness cannot drive it:
    put_pull   put share of premium, NEAR minus the name's own baseline share
    put_bought put ask share, NEAR minus its own baseline ask share
    put_build  share of near-window put premium in contracts whose open
               interest rises the next session
A case "points UP" when the first two are negative: the flow tilted to CALLS
and the puts that did trade were being SOLD.
"""
import csv, math, statistics as st
from collections import defaultdict
import numpy as np

BASE_LO, BASE_HI, NEAR = 11, 20, 3
agg = defaultdict(lambda: defaultdict(lambda: {"p": 0.0, "a": 0.0, "t": 0.0}))
oiseq = defaultdict(lambda: defaultdict(dict))
near_rows = defaultdict(list)
grp = {}; gap = {}; spot = {}; ivc = defaultdict(lambda: [0.0, 0.0])
for r in csv.DictReader(open("panel_signed.csv")):
    sd = r["side"]
    if sd not in ("P", "C"):
        continue
    sb = int(r["sessions_before"])
    if sb < 1 or sb > BASE_HI:
        continue
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
    if grp[k] != "AMBUSH_DOWN":
        continue
    try:
        v, c = float(r["volume"] or 0), float(r["close"] or 0)
        K, S, dte = float(r["strike"] or 0), float(r["spot"] or 0), float(r["dte"] or 0)
        a, b = float(r["ask_volume"] or 0), float(r["bid_volume"] or 0)
        iv = float(r["iv"] or 0); oi = float(r["open_interest"] or 0)
        gap[k] = float(r["gap"] or 0)
    except ValueError:
        continue
    if oi > 0:
        oiseq[k][r["contract"]][sb] = oi
    if v <= 0 or c <= 0 or S <= 0:
        continue
    win = "near" if sb <= NEAR else ("base" if BASE_LO <= sb <= BASE_HI else None)
    if win is None:
        continue
    p = v * c * 100
    d = agg[k][(sd, win)]
    d["p"] += p; d["a"] += a; d["t"] += a + b
    if win == "near":
        spot.setdefault(k, S)
        near_rows[k].append(dict(sb=sb, side=sd, K=K, S=S, dte=dte, p=p,
                                 a=a, b=b, con=r["contract"], iv=iv))
        if 0.03 < iv < 6:
            ivc[k][0] += p * iv; ivc[k][1] += p

CASES = []
for k, byw in agg.items():
    need = [("P", "near"), ("P", "base"), ("C", "near"), ("C", "base")]
    if not all(byw[q]["p"] > 0 and byw[q]["t"] > 0 for q in need):
        continue
    pn, pb = byw[("P", "near")], byw[("P", "base")]
    cn, cb = byw[("C", "near")], byw[("C", "base")]
    put_pull = pn["p"] / (pn["p"] + cn["p"]) - pb["p"] / (pb["p"] + cb["p"])
    put_bought = pn["a"] / pn["t"] - pb["a"] / pb["t"]
    bld = 0.0
    for x in near_rows[k]:
        if x["side"] != "P":
            continue
        o = oiseq[k].get(x["con"], {})
        if x["sb"] - 1 in o and x["sb"] in o and o[x["sb"] - 1] > o[x["sb"]]:
            bld += x["p"]
    CASES.append(dict(
        case=k, sym=k[0], anchor=k[1], gap=gap[k], spot=spot.get(k, 0.0),
        iv=(ivc[k][0] / ivc[k][1]) if ivc[k][1] else 0.0,
        put_pull=put_pull, put_bought=put_bought,
        put_build=bld / pn["p"] if pn["p"] else 0.0,
        put_share_near=pn["p"] / (pn["p"] + cn["p"]),
        put_ask_near=pn["a"] / pn["t"], call_ask_near=cn["a"] / cn["t"],
        prem_near=pn["p"] + cn["p"],
        call_pull=cn["p"] / (cn["p"] + pn["p"]) - cb["p"] / (cb["p"] + pb["p"]),
        ramp=math.log((pn["p"] + cn["p"]) / (pb["p"] + cb["p"]))))

for c in CASES:
    c["reads"] = "DOWN" if (c["put_pull"] > 0 and c["put_bought"] > 0) else (
        "UP" if (c["put_pull"] < 0 and c["put_bought"] < 0) else "MIXED")

n = len(CASES)
print("  %d AMBUSH_DOWN cases. Every one of them FELL. What does the" % n)
print("  DOWN-designed signal say about them?\n")
for lab in ("DOWN", "MIXED", "UP"):
    g = [c for c in CASES if c["reads"] == lab]
    print("    reads %-6s %3d cases  (%2.0f%%)" % (lab, len(g), 100 * len(g) / n))

print("\n  WHEN it points UP - the two groups compared")
A = [c for c in CASES if c["reads"] == "DOWN"]
B = [c for c in CASES if c["reads"] == "UP"]
print("    %-22s%14s%14s" % ("", "reads DOWN", "reads UP"))
print("    %-22s%14d%14d" % ("cases", len(A), len(B)))
for key, lab, fmt in (("gap", "median gap %", "%14.1f"),
                      ("spot", "median spot $", "%14.0f"),
                      ("iv", "median case IV", "%14.2f"),
                      ("prem_near", "median near premium $M", "%14.1f"),
                      ("ramp", "median log ramp", "%14.2f"),
                      ("put_share_near", "put share of premium", "%14.2f"),
                      ("put_ask_near", "put ask share", "%14.2f"),
                      ("call_ask_near", "CALL ask share", "%14.2f"),
                      ("put_build", "put premium in OI builds", "%14.2f")):
    va = st.median([c[key] / (1e6 if key == "prem_near" else 1) for c in A])
    vb = st.median([c[key] / (1e6 if key == "prem_near" else 1) for c in B])
    print(("    %-22s" + fmt + fmt) % (lab, va, vb))


def boot(key, nb=4000, seed=5):
    import random
    rnd = random.Random(seed); out = []
    for _ in range(nb):
        out.append(st.median([A[rnd.randrange(len(A))][key] for _ in A])
                   - st.median([B[rnd.randrange(len(B))][key] for _ in B]))
    out.sort()
    return out[int(.025 * nb)], out[int(.975 * nb)]


print("\n  WHY - which differences are real? (DOWN-reading minus UP-reading)")
for key, lab in (("gap", "gap %"), ("iv", "case IV"), ("ramp", "log ramp"),
                 ("call_ask_near", "call ask share"), ("spot", "spot $")):
    d = st.median([c[key] for c in A]) - st.median([c[key] for c in B])
    lo, hi = boot(key)
    print("    %-18s%+10.3f   95%% CI [%+.3f, %+.3f]%s"
          % (lab, d, lo, hi, "   REAL" if (lo > 0 or hi < 0) else ""))

print("\n  the 10 worst misreads - DOWN events whose tape pointed hardest UP")
print("    %-7s%-12s%8s%7s%8s%11s%9s%9s"
      % ("sym", "anchor", "gap%", "IV", "put sh", "put pull", "put ask", "call ask"))
for c in sorted(B, key=lambda z: z["put_pull"])[:10]:
    print("    %-7s%-12s%8.1f%7.2f%8.2f%11.3f%9.2f%9.2f"
          % (c["sym"], c["anchor"], c["gap"], c["iv"], c["put_share_near"],
             c["put_pull"], c["put_ask_near"], c["call_ask_near"]))
