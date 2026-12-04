"""CHAIN SHARE: the trace as a fraction of the chain's whole volume that session.

Found by reading individual chains. PLNT's trace was 72% of every option
contract traded in that name that day; IBM's was 2%. The metric is inherently
relative, so it handles name size automatically - which is the defect that sank
absolute clip thresholds and cross-sectional put ask share.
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

ROWS = defaultdict(lambda: defaultdict(list))   # case -> date -> rows
gap = {}
for r in csv.DictReader(open(H / "panel_sched.csv")):
    if r["grp"] != "EARN_GAP_DOWN": continue
    ROWS[(r["sym"], r["anchor"])][r["date"]].append(r)
    gap[(r["sym"], r["anchor"])] = f(r["gap"])

OUT = []
for case, bydate in ROWS.items():
    pre = sorted(d for d in bydate if bydate[d] and bydate[d][0]["half"] == "PRE")
    if len(pre) < 2: continue
    for i, d in enumerate(pre):
        day = bydate[d]
        tot = sum(f(r["volume"]) for r in day)
        if tot <= 0: continue
        for r in day:
            v = f(r["volume"])
            if v <= 0 or r["side"] != "P" or f(r["count"]) <= 0: continue
            a, b = f(r["ask_volume"]), f(r["bid_volume"])
            if a + b <= 0 or a/(a+b) < 0.65: continue
            prem = v * f(r["close"]) * 100
            if prem < 25000: continue
            # post-event value
            post = [x for x in bydate if bydate[x] and bydate[x][0]["half"] == "POST"]
            pr = [y for x in sorted(post) for y in bydate[x] if y["contract"] == r["contract"]]
            mult = (f(pr[0]["close"])/f(r["close"])) if (pr and f(r["close"]) > 0) else 0.0
            OUT.append(dict(case=case, con=r["contract"], date=d, v=v, tot=tot,
                share=v/tot, prem=prem, mult=mult, sb=len(pre)-1-i,
                prints=f(r["count"]), ask=a/(a+b), gap=gap[case]))

nc = len(ROWS)
print(f"  {len(OUT):,} put purchases >= $25k, bought at the offer, in {nc} crashes\n")
print("  BY CHAIN SHARE - the trace as a fraction of all option volume that session")
print("  %-18s%9s%8s%10s%11s%11s%10s"
      % ("chain share", "trades", "cases", "% crashes", "med mult", "med prem$", "med prints"))
for lo, hi, l in ((0,.05,"under 5%"),(.05,.10,"5 - 10%"),(.10,.20,"10 - 20%"),
                  (.20,.35,"20 - 35%"),(.35,.50,"35 - 50%"),(.50,1.01,"over 50%")):
    g = [o for o in OUT if lo <= o["share"] < hi]
    if len(g) < 3: continue
    cs = {o["case"] for o in g}
    print("  %-18s%9d%8d%9.0f%%%10.1fx%11.0f%10.0f"
          % (l, len(g), len(cs), 100*len(cs)/nc, st.median(o["mult"] for o in g),
             st.median(o["prem"] for o in g), st.median(o["prints"] for o in g)))

print("\n  THE DOMINANT TRADES - chain share >= 35%, premium >= $100k")
big = [o for o in OUT if o["share"] >= 0.35 and o["prem"] >= 1e5]
seen = {}
for o in big:
    if o["case"] not in seen or o["share"] > seen[o["case"]]["share"]: seen[o["case"]] = o
print("  %-6s%-11s%7s%-13s%8s%7s%8s%11s%7s%7s"
      % ("sym","anchor","gap","contract","vol","prnts","share","prem $","sess","mult"))
for c in sorted(seen, key=lambda c: -seen[c]["share"]):
    o = seen[c]
    print("  %-6s%-11s%+7.0f%-13s%8.0f%7.0f%7.0f%%%11.0f%7d%6.1fx"
          % (c[0], c[1], o["gap"], o["con"][-12:], o["v"], o["prints"],
             100*o["share"], o["prem"], o["sb"], o["mult"]))
print(f"\n  {len(seen)} of {nc} crashes = {100*len(seen)/nc:.0f}%")
