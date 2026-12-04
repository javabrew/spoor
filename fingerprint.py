"""TRADER FINGERPRINT: does one EXECUTION STYLE recur across names and stay right?

The user: "I thought you are after a trader not names." Correct - the within-name
result is about companies leaking, not about an account. Options tape carries no
identity, so the only route to a trader is an execution STYLE that recurs across
DIFFERENT companies: a desk works orders the same way - similar clip sizes,
similar distance out of the money, similar lead time, similar expiry choice.

So: bucket every signature fire by its execution style and look for cells that
(a) span many names and (b) are followed by down gaps disproportionately often.
This is a cell search, so the reported p is a MAX-STATISTIC over all cells.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, random, statistics as st
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
PM = 20000
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
CON = defaultdict(dict); grp = {}; gap = {}
for r in csv.DictReader(open(H / "panel_sched.csv")):
    oi = f(r["open_interest"])
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = dict(
        half=r["half"], oi=(oi if oi > 0 else None), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        K=f(r["strike"]), side=r["side"], spot=f(r["spot"]), dte=f(r["dte"]),
        c=f(r["close"]), exp=r["expiry"])
    grp[(r["sym"], r["anchor"])] = r["grp"]; gap[(r["sym"], r["anchor"])] = f(r["gap"])

FIRES = []
for (sym, anch, con), days in CON.items():
    if days[next(iter(days))]["side"] != "P": continue
    pre = [d for d in sorted(days) if days[d]["half"] == "PRE"]
    anc = [d for d in sorted(days) if days[d]["half"] == "ANCHOR"]
    post = sorted(d for d in days if days[d]["half"] == "POST")
    if len(pre) < 2: continue
    oiv = lambda d: days[d]["oi"]
    pk = max([oiv(d) for d in pre if oiv(d)] or [0])
    at = next((oiv(d) for d in (anc+post) if oiv(d)), None)
    if not (at is not None and pk and at >= 0.70*pk): continue
    for i, d in enumerate(pre):
        rr = days[d]
        if rr["v"] <= 0 or rr["c"] <= 0 or rr["dte"] <= 1 or rr["cnt"] <= 0: continue
        tt = rr["a"] + rr["b"]
        if tt <= 0 or rr["a"]/tt < 0.65: continue
        nx = [x for x in sorted(days) if x > d]
        if not nx or days[nx[0]]["oi"] is None or rr["oi"] is None: continue
        if days[nx[0]]["oi"] - rr["oi"] <= 0: continue
        if rr["v"]*rr["c"]*100 < PM: continue
        sb = len(pre)-1-i
        if not (1 <= sb <= 15): continue
        if not rr["spot"]: continue
        FIRES.append(dict(sym=sym, case=(sym, anch), clip=rr["v"]/rr["cnt"],
            prints=rr["cnt"], otm=(1-rr["K"]/rr["spot"])*100, dte=rr["dte"],
            sb=sb, down=(gap[(sym, anch)] <= -10)))

print(f"  {len(FIRES):,} signature fires in {len({x['case'] for x in FIRES})} cases, "
      f"{len({x['sym'] for x in FIRES})} names")
base = sum(1 for x in FIRES if x["down"])/len(FIRES)
print(f"  pooled P(down gap | fire) = {100*base:.1f}%\n")

CLIP = ((0,10,"clip<10"),(10,30,"clip 10-30"),(30,100,"clip 30-100"),(100,1e9,"clip 100+"))
OTM  = ((-99,0,"ITM"),(0,5,"otm 0-5"),(5,12,"otm 5-12"),(12,99,"otm 12+"))
DTE  = ((2,10,"dte 2-10"),(10,30,"dte 10-30"),(30,99,"dte 30+"))
SB   = ((1,3,"sess 1-3"),(4,8,"sess 4-8"),(9,15,"sess 9-15"))
cells = []
for c0,c1,cl in CLIP:
    for o0,o1,ol in OTM:
        for d0,d1,dl in DTE:
            for s0,s1,sl in SB:
                g=[x for x in FIRES if c0<=x["clip"]<c1 and o0<=x["otm"]<o1
                   and d0<=x["dte"]<d1 and s0<=x["sb"]<=s1]
                if len(g)<20: continue
                nn=len({x["sym"] for x in g})
                if nn<8: continue
                hit=sum(1 for x in g if x["down"])/len(g)
                cells.append((hit-base, hit, len(g), nn, f"{cl} | {ol} | {dl} | {sl}"))
cells.sort(reverse=True)
print(f"  {len(cells)} execution-style cells with >=20 fires across >=8 names")
print("  %-44s%8s%8s%9s%10s" % ("style", "fires", "names", "P(down)", "vs pooled"))
for d,h,n,nn,lbl in cells[:8]:
    print("  %-44s%8d%8d%8.0f%%%+9.0f pt" % (lbl,n,nn,100*h,100*d))
print("  ...")
for d,h,n,nn,lbl in cells[-3:]:
    print("  %-44s%8d%8d%8.0f%%%+9.0f pt" % (lbl,n,nn,100*h,100*d))

obs = cells[0][0] if cells else 0
rnd = random.Random(31); worse = 0; TR = 2000
labs = [x["down"] for x in FIRES]
for _ in range(TR):
    rnd.shuffle(labs)
    for x, l in zip(FIRES, labs): x["_d"] = l
    mx = -9
    for c0,c1,_cl in CLIP:
        for o0,o1,_ol in OTM:
            for d0,d1,_dl in DTE:
                for s0,s1,_sl in SB:
                    g=[x for x in FIRES if c0<=x["clip"]<c1 and o0<=x["otm"]<o1
                       and d0<=x["dte"]<d1 and s0<=x["sb"]<=s1]
                    if len(g)<20 or len({x["sym"] for x in g})<8: continue
                    mx=max(mx, sum(1 for x in g if x["_d"])/len(g)-base)
    if mx >= obs-1e-12: worse += 1
print(f"\n  best cell: {cells[0][4] if cells else '-'}  at {100*cells[0][1]:.0f}% vs pooled {100*base:.0f}%")
print(f"  max-statistic permutation over {len(cells)} cells, {TR} shuffles: p = {(worse+1)/(TR+1):.3f}")
