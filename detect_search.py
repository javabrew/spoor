"""FIT a detection rule on individual contract-days. In-sample by design;
the user: "I don't care evidence. We will test later."

A rule = "the case contains at least one contract-day satisfying C". Never an
average. Reports the DOWN rate among cases that FIRE, the base rate, and the
noise floor from permuted labels so we know which lifts are even worth freezing.
"""
import csv, random, statistics as st
from collections import defaultdict

CASE = defaultdict(list); gap = {}
for r in csv.DictReader(open("panel_sched.csv")):
    k = (r["sym"], r["anchor"])
    try: gap[k] = float(r["gap"])
    except (TypeError, ValueError): pass
    if r.get("half") != "PRE": continue
    try:
        v = float(r["volume"] or 0); cnt = float(r["count"] or 0)
        c = float(r["close"] or 0); S = float(r["spot"] or 0)
        if v <= 0 or cnt <= 0 or c <= 0 or S <= 0: continue
        a = float(r["ask_volume"] or 0); b = float(r["bid_volume"] or 0)
        K = float(r["strike"] or 0); oi = float(r["open_interest"] or 0)
        CASE[k].append(dict(d=r["date"], side=r["side"], K=K, S=S, v=v, cnt=cnt,
            clip=v/cnt, prem=v*c*100, oi=oi, dte=float(r["dte"] or 0),
            ask=(100*a/(a+b)) if (a+b) else None,
            otm=100*(1-K/S)*(1 if r["side"]=="P" else -1),
            con=r["contract"]))
    except (TypeError, ValueError, KeyError): continue

# dOI per contract, lagged one session (OI(d+1) - OI(d))
for k, rs in CASE.items():
    byc = defaultdict(list)
    for x in rs: byc[x["con"]].append(x)
    for con, g in byc.items():
        g.sort(key=lambda x: x["d"])
        for i, x in enumerate(g):
            nx = g[i+1] if i+1 < len(g) else None
            x["opn"] = (100*(nx["oi"]-x["oi"])/x["v"]) if (nx and nx["oi"] > 0 and x["oi"] > 0) else None
    sp = sorted({x["d"] for x in rs})
    for x in rs: x["span"] = len(sp) - sp.index(x["d"])

cases = [(k, rs, gap[k] < 0) for k, rs in CASE.items() if k in gap and len(rs) >= 10]
nd = sum(1 for _,_,d in cases if d)
base = nd/len(cases)
print("  %d cases   base rate P(DOWN) = %.1f%%\n" % (len(cases), 100*base))

def fires(rs, side, ask, opn, otm, prem, clip, spanmax):
    for x in rs:
        if x["side"] != side: continue
        if x["ask"] is None or x["ask"] < ask: continue
        if opn is not None and (x["opn"] is None or x["opn"] < opn): continue
        if x["otm"] < otm or x["prem"] < prem or x["clip"] < clip: continue
        if x["span"] > spanmax: continue
        return True
    return False

RULES = []
for side in ("P", "C"):
    for ask in (70, 85, 95):
        for opn in (None, 50, 80):
            for otm in (0, 5, 10):
                for prem in (2e5, 1e6):
                    for clip in (1, 25, 100):
                        for spanmax in (5, 10, 99):
                            RULES.append((side, ask, opn, otm, prem, clip, spanmax))
res = []
for R in RULES:
    f = [d for _, rs, d in cases if fires(rs, *R)]
    if len(f) < 40: continue
    p = sum(f)/len(f)
    res.append((abs(p-base), p, len(f), R))
res.sort(reverse=True)

# noise floor: same search on permuted labels, keep the single best each time
rnd = random.Random(2)
lab = [d for _,_,d in cases]
FIRE = {}
for R in RULES:
    key = R
    FIRE[key] = [fires(rs, *R) for _, rs, _ in cases]
floor = []
for _ in range(120):
    rnd.shuffle(lab)
    best = 0.0
    for R in RULES:
        fl = FIRE[R]
        sel = [lab[i] for i, t in enumerate(fl) if t]
        if len(sel) < 40: continue
        best = max(best, abs(sum(sel)/len(sel) - base))
    floor.append(best)
floor.sort()
print("  NOISE FLOOR of this search (best rule on SHUFFLED labels):")
print("    median %.1f pt   95th pct %.1f pt\n" % (100*st.median(floor), 100*floor[int(.95*len(floor))]))
print("  BEST RULES, in-sample. 'lift' is P(DOWN|fires) minus the %.1f%% base." % (100*base))
print("  %-5s%6s%6s%6s%9s%7s%7s%8s%9s%8s" % ("side","ask","open","otm","prem$","clip","span","fires","P(DOWN)","lift"))
for _, p, n, R in res[:14]:
    side, ask, opn, otm, prem, clip, spanmax = R
    print("  %-5s%6d%6s%6d%9s%7d%7s%8d%8.1f%%%+7.1f" % (
        side, ask, str(opn) if opn else "-", otm,
        "%.0fk" % (prem/1000), clip, str(spanmax) if spanmax < 99 else "any",
        n, 100*p, 100*(p-base)))
print()
print("  a rule is worth freezing only if its lift clears the %.1f pt noise floor." % (100*floor[int(.95*len(floor))]))
