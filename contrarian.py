"""CONVICTION vs CORRECTNESS: does buying puts AGAINST the chart separate them?

Every marker tested so far - size, clip, virginity, timing, unhedged, held,
chain share, delta - selects for CONVICTION. A speculator can be large, early,
unhedged and certain. So those markers cannot separate the ~2% of informed put
buyers from the 98% who are merely confident.

A marker that might: an informed actor does not care about the chart, while
speculative and systematic bearishness FOLLOWS price. So put purchases made
while the stock sits near its recent HIGH should be enriched in informed flow,
and those made after a decline should be depleted.

Forward-visible, relative to the name's own range, so no absolute threshold.

  position = (spot - 20d low) / (20d high - 20d low) at the purchase session
             1.0 = at the top of its own 20-day range, 0.0 = at the bottom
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

CON = defaultdict(dict); grp = {}; gap = {}; spots = defaultdict(dict)
for r in csv.DictReader(open(H / "panel_sched.csv")):
    oi = f(r["open_interest"])
    key = (r["sym"], r["anchor"])
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = dict(
        half=r["half"], oi=(oi if oi > 0 else None), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        K=f(r["strike"]), side=r["side"], spot=f(r["spot"]), dte=f(r["dte"]),
        c=f(r["close"]), exp=r["expiry"])
    grp[key] = r["grp"]; gap[key] = f(r["gap"])
    if f(r["spot"]) > 0: spots[key][r["date"]] = f(r["spot"])

HIT = defaultdict(list)
for (sym, anch, con), days in CON.items():
    if days[next(iter(days))]["side"] != "P": continue
    key = (sym, anch)
    sp = spots[key]
    pre = [d for d in sorted(days) if days[d]["half"] == "PRE"]
    anc = [d for d in sorted(days) if days[d]["half"] == "ANCHOR"]
    post = sorted(d for d in days if days[d]["half"] == "POST")
    if len(pre) < 2: continue
    oiv = lambda d: days[d]["oi"]
    pk = max([oiv(d) for d in pre if oiv(d)] or [0])
    at = next((oiv(d) for d in (anc+post) if oiv(d)), None)
    if not (at is not None and pk and at >= 0.70*pk): continue
    sd = sorted(sp)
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
        # where is the stock in its own 20-session range at the purchase?
        if d not in sp: continue
        j = sd.index(d)
        win = [sp[x] for x in sd[max(0, j-19):j+1]]
        if len(win) < 10: continue
        lo, hi = min(win), max(win)
        if hi <= lo: continue
        HIT[key].append(dict(pos=(sp[d]-lo)/(hi-lo), prem=rr["v"]*rr["c"]*100, sb=sb))

cases = defaultdict(set)
for c, g in grp.items(): cases[g].add(c)
pdn, pup, pqt = 0.125, 0.128, 0.746
print("  put purchases >= $%s, on the offer, OI rising, 1-15 sessions, held to the print"
      % format(PM, ","))
print("  position = where the stock sat in its OWN 20-session range when bought\n")
print("  %-24s%9s%9s%9s%12s%12s%11s"
      % ("range position", "DOWN%", "UP%", "QUIET%", "P(down|fire)", "lift", "informed x"))
for lo, hi, l in ((0.0,0.25,"bottom quarter"),(0.25,0.50,"0.25 - 0.50"),
                  (0.50,0.75,"0.50 - 0.75"),(0.75,1.01,"TOP quarter (vs chart)")):
    rates = {}
    for g in ("EARN_GAP_DOWN", "EARN_GAP_UP", "EARN_QUIET"):
        cs = cases[g]
        fired = {c for c in cs if any(lo <= h["pos"] < hi for h in HIT.get(c, []))}
        rates[g] = len(fired)/len(cs) if cs else 0
    rd, ru, rq = rates["EARN_GAP_DOWN"], rates["EARN_GAP_UP"], rates["EARN_QUIET"]
    den = rd*pdn + ru*pup + rq*pqt
    if den <= 0: continue
    pd_ = rd*pdn/den
    x = (pd_ - pdn)/(1 - pdn)
    print("  %-24s%8.1f%%%8.1f%%%8.1f%%%11.1f%%%11.2fx%10.1f%%"
          % (l, 100*rd, 100*ru, 100*rq, 100*pd_, pd_/pdn, 100*x))
print("\n  informed x = implied informed fraction from observed = x*1.0 + (1-x)*0.125")
