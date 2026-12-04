"""IDENTIFY BY REALISED MULTIPLE. Full look-ahead, as licensed.

The user: "You have a privilege to look ahead, right after the anouncment.
Made money was a good column for INDIVIDUAL trades. Informed should make at
least 2-3x or otherwise he is not that informed."

So the label is no longer "positive P&L" - which a writer satisfies by letting
an OTM option expire worthless, the ordinary outcome - but a MULTIPLE on the
entry premium, measured at the first post-announcement close.

Only PURCHASES can multiply; a writer's return is capped at the premium, so
call sales cannot pass a 2x bar by construction and are excluded here. That is
itself a finding: on these economics an informed actor has to be long options.

DTE <= 1 dropped (expiry-day prices from this feed are junk).
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, statistics as st
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d

CON = defaultdict(dict); gap = {}; grp = {}
for r in csv.DictReader(open(H / "panel_sched.csv")):
    if r["grp"] != "EARN_GAP_DOWN": continue
    oi = f(r["open_interest"])
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = dict(
        half=r["half"], oi=(oi if oi > 0 else None), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        K=f(r["strike"]), side=r["side"], spot=f(r["spot"]), dte=f(r["dte"]),
        c=f(r["close"]), iv=f(r["imp_volatility"]))
    gap[(r["sym"], r["anchor"])] = f(r["gap"])

clips = defaultdict(list)
for k, days in CON.items():
    for d, rr in days.items():
        if rr["half"] == "PRE" and rr["cnt"] > 0 and rr["v"] > 0:
            clips[(k[0], k[1])].append(rr["v"] / rr["cnt"])
medclip = {k: st.median(v) for k, v in clips.items() if v}

BUY = []
for (sym, anch, con), days in CON.items():
    post = sorted(d for d in days if days[d]["half"] == "POST")
    if not post: continue
    x1 = days[post[0]]["c"]
    best = max(days[d]["c"] for d in post)
    mc = medclip.get((sym, anch)) or 1.0
    pre = [d for d in sorted(days) if days[d]["half"] == "PRE"]
    for d in pre:
        rr = days[d]
        if rr["v"] <= 0 or rr["c"] <= 0 or rr["dte"] <= 1 or rr["cnt"] <= 0: continue
        tt = rr["a"] + rr["b"]
        if tt <= 0 or rr["a"] / tt < 0.65: continue
        nx = [x for x in sorted(days) if x > d]
        if not nx or days[nx[0]]["oi"] is None or rr["oi"] is None: continue
        if days[nx[0]]["oi"] - rr["oi"] <= 0: continue
        if not rr["spot"]: continue
        BUY.append(dict(case=(sym, anch), con=con, date=d, side=rr["side"],
            otm=((1 - rr["K"]/rr["spot"]) * 100 if rr["side"] == "P"
                 else (rr["K"]/rr["spot"] - 1) * 100),
            dte=rr["dte"], entry=rr["c"], mult=(x1/rr["c"]) if x1 else 0.0,
            best=(best/rr["c"]) if best else 0.0, v=rr["v"],
            prem=rr["v"]*rr["c"]*100, clipx=(rr["v"]/rr["cnt"])/mc,
            sb=len(pre)-1-pre.index(d), gap=gap[(sym, anch)], iv=rr["iv"]))

ncase = len({b["case"] for b in BUY})
print(f"  gapped-down cases with option purchases: {ncase}")
print(f"  individual purchases (contract-days): {len(BUY):,}\n")
print("  HOW MANY PURCHASES CLEARED EACH MULTIPLE, at the first post-event close")
print("  %-14s%10s%9s%10s%11s%10s%10s%10s"
      % ("bar", "purchases", "cases", "% of 1,", "med otm%", "med dte", "med prem$", "med clipx"))
for bar, l in ((1.0,"any gain"),(2.0,"2x"),(3.0,"3x"),(5.0,"5x"),(10.0,"10x")):
    g = [b for b in BUY if b["mult"] >= bar]
    if not g: continue
    print("  %-14s%10d%9d%9.0f%%%11.1f%%%10.0f%10.0f%10.0f"
          % (l, len(g), len({b['case'] for b in g}),
             100*len({b['case'] for b in g})/ncase,
             st.median(b["otm"] for b in g), st.median(b["dte"] for b in g),
             st.median(b["prem"] for b in g), st.median(b["clipx"] for b in g)))

print("\n  PUTS vs CALLS among the 3x+ winners")
g3 = [b for b in BUY if b["mult"] >= 3.0]
np_ = sum(1 for b in g3 if b["side"] == "P")
print(f"    {np_} puts / {len(g3)-np_} calls")
print("    (a call purchase can 3x before a CRASH only by accident or roll)")

print("\n  THE 3x+ PUT PURCHASES, biggest premium per case, worst gap first")
print("  %-6s%-11s%7s%-12s%8s%7s%6s%6s%11s%7s%8s"
      % ("sym","anchor","gap","contract","vol","otm%","dte","sess","prem $","mult","best"))
bycase = {}
for b in g3:
    if b["side"] != "P": continue
    c = b["case"]
    if c not in bycase or b["prem"] > bycase[c]["prem"]: bycase[c] = b
for c in sorted(bycase, key=lambda c: gap[c]):
    b = bycase[c]
    print("  %-6s%-11s%+7.0f%-12s%8.0f%7.1f%6.0f%6d%11.0f%7.1fx%7.1fx"
          % (c[0], c[1], gap[c], b["con"][-11:], b["v"], b["otm"], b["dte"],
             b["sb"], b["prem"], b["mult"], b["best"]))
print(f"\n  {len(bycase)} of {ncase} gapped-down cases contain a 3x+ put purchase "
      f"({100*len(bycase)/ncase:.0f}%)")

print("\n\n  ======== MULTIPLE *AND* SIZE ========")
print("  3x alone fires on 71% of crashes - conditioned on a 15% fall almost")
print("  any pre-existing put triples. Size is what has to carry the filter.\n")
print("  %-12s" % "premium >=" + "".join("%12s" % ("%gx"%b) for b in (1,2,3,5,10)))
for pm in (0, 50000, 250000, 1000000, 5000000):
    row = []
    for bar in (1.0, 2.0, 3.0, 5.0, 10.0):
        g = [b for b in BUY if b["side"]=="P" and b["mult"] >= bar and b["prem"] >= pm]
        cs = len({b["case"] for b in g})
        row.append("%d (%.0f%%)" % (cs, 100*cs/ncase))
    print("  %-12s" % ("$%s" % format(pm, ",")) + "".join("%12s" % x for x in row))
print("\n  cells are: cases containing such a purchase (as %% of the %d crashes)" % ncase)

print("\n  THE JOINT FILTER: >=3x AND >=$1M premium")
g = [b for b in BUY if b["side"]=="P" and b["mult"] >= 3.0 and b["prem"] >= 1000000]
bycase2 = {}
for b in g:
    c = b["case"]
    if c not in bycase2 or b["prem"] > bycase2[c]["prem"]: bycase2[c] = b
print(f"  {len(g)} purchases in {len(bycase2)} of {ncase} crashes "
      f"({100*len(bycase2)/ncase:.0f}%)\n")
print("  %-6s%-11s%7s%-12s%8s%7s%6s%6s%12s%7s"
      % ("sym","anchor","gap","contract","vol","otm%","dte","sess","prem $","mult"))
for c in sorted(bycase2, key=lambda c: -bycase2[c]["prem"]):
    b = bycase2[c]
    print("  %-6s%-11s%+7.0f%-12s%8.0f%7.1f%6.0f%6d%12.0f%6.1fx"
          % (c[0], c[1], gap[c], b["con"][-11:], b["v"], b["otm"], b["dte"],
             b["sb"], b["prem"], b["mult"]))
if bycase2:
    print("\n  shape of these: med otm %.1f%%   med dte %.0f   med sessions before %.0f"
          % (st.median(b["otm"] for b in bycase2.values()),
             st.median(b["dte"] for b in bycase2.values()),
             st.median(b["sb"] for b in bycase2.values())))

print("\n\n  ======== THE IDENTIFICATION LADDER ========")
print("  multiple -> size -> EARLY -> execution anomaly\n")
print("  %-46s%8s%8s%9s" % ("filter", "buys", "cases", "% of crashes"))
def rung(lbl, pred):
    g = [b for b in BUY if b["side"] == "P" and pred(b)]
    cs = {b["case"] for b in g}
    print("  %-46s%8d%8d%8.0f%%" % (lbl, len(g), len(cs), 100*len(cs)/ncase))
    return g
rung(">=3x", lambda b: b["mult"] >= 3)
rung("+ premium >= $1M", lambda b: b["mult"] >= 3 and b["prem"] >= 1e6)
rung("+ bought >= 5 sessions before", lambda b: b["mult"] >= 3 and b["prem"] >= 1e6 and b["sb"] >= 5)
rung("+ bought >= 10 sessions before", lambda b: b["mult"] >= 3 and b["prem"] >= 1e6 and b["sb"] >= 10)
core = rung("+ clip >= 3x the chain median  <- CORE",
            lambda b: b["mult"] >= 3 and b["prem"] >= 1e6 and b["sb"] >= 10 and b["clipx"] >= 3)

print("\n  TIMING GRADIENT at >=3x and >=$1M - does buying early pay more?")
print("  %-22s%8s%8s%11s%11s%10s" % ("sessions before", "buys", "cases", "med mult", "med otm%", "med dte"))
for lo, hi, l in ((0,0,"0  the eve"),(1,4,"1-4"),(5,9,"5-9"),(10,19,"10-19"),(20,99,"20+")):
    g = [b for b in BUY if b["side"]=="P" and b["mult"]>=3 and b["prem"]>=1e6
         and lo <= b["sb"] <= hi]
    if len(g) < 3: continue
    print("  %-22s%8d%8d%10.1fx%10.1f%%%10.0f"
          % (l, len(g), len({b['case'] for b in g}), st.median(b["mult"] for b in g),
             st.median(b["otm"] for b in g), st.median(b["dte"] for b in g)))

print("\n  THE CORE SET - large, early, outsized execution, paid 3x+")
print("  %-6s%-11s%7s%-13s%8s%7s%6s%6s%12s%7s%7s"
      % ("sym","anchor","gap","contract","vol","otm%","dte","sess","prem $","clipx","mult"))
seen = {}
for b in core:
    c = b["case"]
    if c not in seen or b["prem"] > seen[c]["prem"]: seen[c] = b
for c in sorted(seen, key=lambda c: -seen[c]["prem"]):
    b = seen[c]
    print("  %-6s%-11s%+7.0f%-13s%8.0f%7.1f%6.0f%6d%12.0f%6.0fx%6.1fx"
          % (c[0], c[1], gap[c], b["con"][-12:], b["v"], b["otm"], b["dte"],
             b["sb"], b["prem"], b["clipx"], b["mult"]))
print(f"\n  {len(seen)} of {ncase} crashes = {100*len(seen)/ncase:.0f}%")
