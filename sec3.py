"""ENFORCEMENT SCREEN v3 - VIRGIN swept, not assumed.

The user: "Does not have to be pure virgin" - and earlier, "virgin is not a
rigid requirement at all. I was guessing." The project's own labelling work
found confirmed informed positions started from ZERO open interest LESS often
than the ones that did not pay (58% vs 77%): a buyer has to get filled, and a
dormant strike has no size to absorb.

So the prior-OI requirement is swept from strict to absent, with every other
marker held fixed.

MARKERS (fixed)      MATERIAL >= $100k, PAID >= 3x, TIMED 1-15 sessions,
                     UNHEDGED (no SOLD comparable same-wing leg within +/-1
                     session), HELD (OI at the announcement >= 70% of peak),
                     EXITED (post OI <= 50% of peak)
SWEPT                prior OI as a fraction of the position after the build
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
        c=f(r["close"]), exp=r["expiry"])
    gap[(r["sym"], r["anchor"])] = f(r["gap"])
SOLD = defaultdict(dict)
for (sym, anch, con), days in CON.items():
    for d, rr in days.items():
        if rr["half"] != "PRE" or rr["v"] <= 0: continue
        tt = rr["a"] + rr["b"]
        if tt <= 0: continue
        SOLD[(sym, anch, rr["exp"], rr["side"])].setdefault(d, []).append(
            (con, rr["v"], rr["a"]/tt))

CAND = []
for (sym, anch, con), days in CON.items():
    if days[next(iter(days))]["side"] != "P": continue
    pre = [d for d in sorted(days) if days[d]["half"] == "PRE"]
    anc = [d for d in sorted(days) if days[d]["half"] == "ANCHOR"]
    post = sorted(d for d in days if days[d]["half"] == "POST")
    if len(pre) < 2 or not post: continue
    x1 = days[post[0]]["c"]
    oiv = lambda d: days[d]["oi"]
    pk = max([oiv(d) for d in pre if oiv(d)] or [0])
    at = next((oiv(d) for d in (anc + post) if oiv(d)), None)
    pmin = min([oiv(d) for d in post if oiv(d)] or [0])
    for i, d in enumerate(pre):
        rr = days[d]
        if rr["v"] <= 0 or rr["c"] <= 0 or rr["dte"] <= 1 or rr["cnt"] <= 0: continue
        tt = rr["a"] + rr["b"]
        if tt <= 0 or rr["a"]/tt < 0.65: continue
        nx = [x for x in sorted(days) if x > d]
        if not nx or days[nx[0]]["oi"] is None or rr["oi"] is None: continue
        build = days[nx[0]]["oi"] - rr["oi"]
        if build <= 0: continue
        hedged = False
        for wd in [x for x in pre if abs(pre.index(x) - i) <= 1]:
            for (ocon, ov, oask) in SOLD[(sym, anch, rr["exp"], "P")].get(wd, []):
                if ocon != con and oask <= 0.40 and 0.4 <= ov/max(rr["v"], 1) <= 2.5:
                    hedged = True; break
            if hedged: break
        CAND.append(dict(sym=sym, anch=anch, con=con, date=d, v=rr["v"],
            cnt=rr["cnt"], prem=rr["v"]*rr["c"]*100, sb=len(pre)-1-i,
            mult=(x1/rr["c"]) if x1 else 0.0, dte=rr["dte"],
            otm=(1-rr["K"]/rr["spot"])*100 if rr["spot"] else None,
            prior=rr["oi"]/max(days[nx[0]]["oi"], 1), unhedged=not hedged,
            held=bool(at is not None and pk and at >= 0.70*pk),
            exited=bool(pk and pmin is not None and pmin <= 0.50*pk)))

nc = len({(c["sym"], c["anch"]) for c in CAND})
print(f"  {len(CAND):,} put purchases that opened a position, in {nc} crashes")
print("  fixed: >=$100k, >=3x, 1-15 sessions, unhedged, held to the print, exited after\n")
print("  SWEEPING THE PRIOR-OI REQUIREMENT")
print("  %-34s%9s%8s%11s%11s%11s"
      % ("prior OI limit", "trades", "cases", "% crashes", "med mult", "med prem$"))
base = lambda c: (c["prem"] >= 1e5 and c["mult"] >= 3 and 1 <= c["sb"] <= 15
                  and c["unhedged"] and c["held"] and c["exited"])
for lim, l in ((0.20,"< 20% of final  (strict virgin)"),(0.50,"< 50%"),
               (0.80,"< 80%"),(1.01,"no requirement")):
    g = [c for c in CAND if base(c) and c["prior"] < lim]
    cs = {(c["sym"], c["anch"]) for c in g}
    if not g: continue
    print("  %-34s%9d%8d%10.0f%%%10.1fx%11.0f"
          % (l, len(g), len(cs), 100*len(cs)/nc,
             st.median(c["mult"] for c in g), st.median(c["prem"] for c in g)))

print("\n  THE FULL LIST with NO prior-OI requirement, largest premium per case")
g = [c for c in CAND if base(c)]
seen = {}
for c in g:
    k = (c["sym"], c["anch"])
    if k not in seen or c["prem"] > seen[k]["prem"]: seen[k] = c
print("  %-6s%-11s%7s%-13s%8s%6s%7s%6s%6s%11s%7s%8s"
      % ("sym","anchor","gap","contract","vol","prnts","otm%","dte","sess","prem $","mult","priorOI"))
for k in sorted(seen, key=lambda k: -seen[k]["prem"]):
    c = seen[k]
    print("  %-6s%-11s%+7.0f%-13s%8.0f%6.0f%7.1f%6.0f%6d%11.0f%6.1fx%7.0f%%"
          % (c["sym"], c["anch"], gap[k], c["con"][-12:], c["v"], c["cnt"],
             c["otm"], c["dte"], c["sb"], c["prem"], c["mult"], 100*c["prior"]))
print(f"\n  {len(seen)} of {nc} crashes = {100*len(seen)/nc:.1f}%")
print("  total premium $%s   gross profit $%s"
      % (format(int(sum(c['prem'] for c in seen.values())), ","),
         format(int(sum(c['prem']*(c['mult']-1) for c in seen.values())), ",")))
