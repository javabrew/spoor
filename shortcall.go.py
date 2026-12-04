"""THE SHORT-CALL SIDE, on a writer's own footing.

A writer cannot clear a 2-3x bar - the ceiling is 100% of premium - so the
purchase ladder excludes them by construction. That exclusion is a finding
rather than an oversight: on the user's criterion the informed actor must be
long options. But the short-call expression still deserves the same scrutiny
with a metric that fits it.

WRITER METRIC   premium collected, and the fraction of it kept at the first
                post-event close:  kept = 1 - exit/entry, capped at 1.0
EQUIVALENT LADDER  large premium -> early -> outsized clip -> kept >=80%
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

CON = defaultdict(dict); gap = {}
for r in csv.DictReader(open(H / "panel_sched.csv")):
    if r["grp"] != "EARN_GAP_DOWN": continue
    oi = f(r["open_interest"])
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = dict(
        half=r["half"], oi=(oi if oi > 0 else None), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        K=f(r["strike"]), side=r["side"], spot=f(r["spot"]), dte=f(r["dte"]),
        c=f(r["close"]))
    gap[(r["sym"], r["anchor"])] = f(r["gap"])
clips = defaultdict(list)
for k, days in CON.items():
    for d, rr in days.items():
        if rr["half"] == "PRE" and rr["cnt"] > 0 and rr["v"] > 0:
            clips[(k[0], k[1])].append(rr["v"]/rr["cnt"])
medclip = {k: st.median(v) for k, v in clips.items() if v}

WR = []
for (sym, anch, con), days in CON.items():
    post = sorted(d for d in days if days[d]["half"] == "POST")
    if not post: continue
    x1 = days[post[0]]["c"]
    mc = medclip.get((sym, anch)) or 1.0
    pre = [d for d in sorted(days) if days[d]["half"] == "PRE"]
    for d in pre:
        rr = days[d]
        if rr["v"] <= 0 or rr["c"] <= 0 or rr["dte"] <= 1 or rr["cnt"] <= 0: continue
        tt = rr["a"] + rr["b"]
        if tt <= 0 or rr["a"]/tt > 0.35: continue        # WRITTEN (hit the bid)
        nx = [x for x in sorted(days) if x > d]
        if not nx or days[nx[0]]["oi"] is None or rr["oi"] is None: continue
        if days[nx[0]]["oi"] - rr["oi"] <= 0: continue   # OPENED
        if not rr["spot"]: continue
        kept = min(1.0, 1.0 - (x1/rr["c"] if x1 else 0.0))
        WR.append(dict(case=(sym, anch), con=con, side=rr["side"], kept=kept,
            prem=rr["v"]*rr["c"]*100, v=rr["v"], dte=rr["dte"],
            otm=((rr["K"]/rr["spot"]-1)*100 if rr["side"] == "C"
                 else (1-rr["K"]/rr["spot"])*100),
            clipx=(rr["v"]/rr["cnt"])/mc, sb=len(pre)-1-pre.index(d),
            gap=gap[(sym, anch)]))

ncase = len({b["case"] for b in WR})
calls = [b for b in WR if b["side"] == "C"]
print(f"  gapped-down cases with written-to-open positions: {ncase}")
print(f"  CALL writes: {len(calls):,}   PUT writes: {len(WR)-len(calls):,}\n")
print("  CALL WRITES - the equivalent ladder (metric: fraction of premium kept)")
print("  %-46s%8s%8s%9s%10s" % ("filter", "writes", "cases", "% crashes", "med kept"))
def rung(lbl, pred):
    g = [b for b in calls if pred(b)]
    cs = {b["case"] for b in g}
    print("  %-46s%8d%8d%8.0f%%%9.0f%%"
          % (lbl, len(g), len(cs), 100*len(cs)/ncase,
             100*st.median(b["kept"] for b in g) if g else 0))
    return g
rung("all call writes", lambda b: True)
rung("kept >= 80% of premium", lambda b: b["kept"] >= 0.80)
rung("+ premium >= $1M", lambda b: b["kept"] >= 0.80 and b["prem"] >= 1e6)
rung("+ written >= 10 sessions before", lambda b: b["kept"] >= 0.80 and b["prem"] >= 1e6 and b["sb"] >= 10)
core = rung("+ clip >= 3x chain median  <- CORE",
            lambda b: b["kept"] >= 0.80 and b["prem"] >= 1e6 and b["sb"] >= 10 and b["clipx"] >= 3)

print("\n  THE CORE SHORT-CALL SET")
if core:
    print("  %-6s%-11s%7s%-13s%8s%7s%6s%6s%12s%7s%8s"
          % ("sym","anchor","gap","contract","vol","otm%","dte","sess","prem $","clipx","kept"))
    seen = {}
    for b in core:
        c = b["case"]
        if c not in seen or b["prem"] > seen[c]["prem"]: seen[c] = b
    for c in sorted(seen, key=lambda c: -seen[c]["prem"]):
        b = seen[c]
        print("  %-6s%-11s%+7.0f%-13s%8.0f%7.1f%6.0f%6d%12.0f%6.0fx%7.0f%%"
              % (c[0],c[1],gap[c],b["con"][-12:],b["v"],b["otm"],b["dte"],
                 b["sb"],b["prem"],b["clipx"],100*b["kept"]))
    print(f"\n  {len(seen)} of {ncase} crashes = {100*len(seen)/ncase:.0f}%")
    print(f"  vs the long-put core: 12 of 322 = 4%")
else:
    print("  NONE pass the equivalent ladder.")
print("\n  MAXIMUM a writer could make, by premium band (ceiling is 100%)")
for lo, hi, l in ((0,1e5,"< $100k"),(1e5,5e5,"$100k - 500k"),(5e5,1e6,"$500k - 1M"),(1e6,9e9,">= $1M")):
    g = [b for b in calls if lo <= b["prem"] < hi]
    if len(g) < 5: continue
    print("    %-16s%6d writes   med kept %3.0f%%   med $ kept %,.0f"
          .replace(",", "") % (l, len(g), 100*st.median(b["kept"] for b in g),
                               st.median(b["kept"]*b["prem"] for b in g)))
