"""The low-IV gate, costed properly: it changes RECALL and FPR too."""
import csv, math, random, statistics as st
from collections import defaultdict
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
ramp = {}; ivc = {}
for k, d in prem.items():
    bm = st.median([d.get(s, 0.0) for s in range(BASE_LO, BASE_HI + 1)])
    if bm > 0:
        ramp[k] = d.get(1, 0.0) / bm
    if ivw[k][1] > 0:
        ivc[k] = ivw[k][0] / ivw[k][1]
have = [k for k in ramp if k in ivc]
# the IV cut is taken on the WHOLE pool, not on the winners only
cut = st.median([ivc[k] for k in have])
cut33 = sorted(ivc[k] for k in have)[len(have) // 3]
POS = [k for k in have if grp[k] == "AMBUSH_DOWN"]
NEG = [k for k in have if grp[k] == "CTRL"]
print("  IV cut taken on the whole pool: median %.2f, lower third %.2f\n" % (cut, cut33))


def mult(k):
    if not cand[k]:
        return None
    _, K, S, entry = sorted(cand[k])[0]
    return max(K - S * (1 + gap[k] / 100.0), 0.0) / entry


print("  %-26s%8s%9s%12s%16s%20s" % ("gate", "recall", "FPR", "E[mult]",
                                     "P(evt|fire) @0.9%", "break-even universe"))
for lbl, ok in (("ramp>=5x only", lambda k: ramp[k] >= THR),
                ("ramp>=5x AND IV<median", lambda k: ramp[k] >= THR and ivc[k] < cut),
                ("ramp>=5x AND IV<lower3rd", lambda k: ramp[k] >= THR and ivc[k] < cut33)):
    tp = [k for k in POS if ok(k)]
    fp = [k for k in NEG if ok(k)]
    rec = len(tp) / len(POS); fpr = max(len(fp), 1) / len(NEG)
    ms = [mult(k) for k in tp if mult(k) is not None]
    if not ms:
        continue
    E = st.mean(ms)
    b = 0.009
    pe = b * rec / (b * rec + (1 - b) * fpr)
    # universe base rate b* where pe reaches 1/E
    need = 1.0 / E
    bstar = need * fpr / (rec * (1 - need) + need * fpr)
    print("  %-26s%7.0f%%%8.1f%%%11.2fx%15.1f%%%18s"
          % (lbl, 100 * rec, 100 * fpr, E, 100 * pe, "1 in %.0f" % (1 / bstar)))
    print("    %s(%d of %d events, %d of %d innocent, n=%d priced)"
          % (" " * 24, len(tp), len(POS), len(fp), len(NEG), len(ms)))
