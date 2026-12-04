"""IF THE SIGNATURE FIRES, SELL A CALL INSTEAD OF BUYING A PUT.

The user: "short calls in this group (DOWN) wouldn't help?"

Economically this is the right question. The long put loses -19.2%/trade because
the options are EXPENSIVE when the signature fires - realised moves land 1.0-1.24
implied units below the non-firing cases. A buyer pays that premium; a SELLER
collects it. And a short call profits from BOTH the down-tilt and the
overpricing, where a long put gets the tilt and pays the overpricing.

Rule: when the put signature fires, SELL the call at comparable moneyness and
expiry at that session's close, buy it back at the first post-announcement
close. Every fire included - the up gaps are the disasters and they are in.

Return is on PREMIUM COLLECTED. A naked short is unbounded, so the tail is
reported explicitly, not averaged away.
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
PM = 20000
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
ROWS = defaultdict(lambda: defaultdict(list)); grp = {}; gap = {}
CON = defaultdict(dict)
for r in csv.DictReader(open(H / "panel_sched.csv")):
    oi = f(r["open_interest"])
    key = (r["sym"], r["anchor"])
    rec = dict(half=r["half"], oi=(oi if oi > 0 else None), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        K=f(r["strike"]), side=r["side"], spot=f(r["spot"]), dte=f(r["dte"]),
        c=f(r["close"]), exp=r["expiry"], con=r["contract"])
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = rec
    ROWS[key][r["date"]].append(rec)
    grp[key] = r["grp"]; gap[key] = f(r["gap"])

# when does the put signature fire, and on what session
FIRE = {}
for (sym, anch, con), days in CON.items():
    if days[next(iter(days))]["side"] != "P": continue
    pre = [d for d in sorted(days) if days[d]["half"] == "PRE"]
    anc = [d for d in sorted(days) if days[d]["half"] == "ANCHOR"]
    post = sorted(d for d in days if days[d]["half"] == "POST")
    if len(pre) < 2 or not post: continue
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
        key = (sym, anch)
        if key not in FIRE or rr["c"]*rr["v"] > FIRE[key][2]:
            FIRE[key] = (d, rr["dte"], rr["c"]*rr["v"], rr["spot"])

TR = []
for key, (d, dte, _p, spot) in FIRE.items():
    # pick the call on that session: 5-12% OTM, expiry closest to the put's
    day = ROWS[key].get(d) or []
    cands = [r for r in day if r["side"] == "C" and r["c"] > 0.05 and r["spot"] > 0
             and 1.05 <= r["K"]/r["spot"] <= 1.12 and r["dte"] >= 2]
    if not cands: continue
    call = min(cands, key=lambda r: abs(r["dte"] - dte))
    post = sorted(x for x in ROWS[key] if ROWS[key][x] and ROWS[key][x][0]["half"] == "POST")
    if not post: continue
    ex = [r for r in ROWS[key][post[0]] if r["con"] == call["con"]]
    if not ex: continue
    entry, exitp = call["c"], ex[0]["c"]
    TR.append(dict(key=key, grp=grp[key], entry=entry, exitp=exitp,
                   ret=(entry-exitp)/entry, gap=gap[key],
                   otm=(call["K"]/call["spot"]-1)*100, dte=call["dte"]))

print(f"  {len(TR)} cases where the put signature fired AND a 5-12% OTM call was priceable\n")
print("  SELLING THE CALL - return on premium collected")
print("  %-18s%8s%11s%11s%11s%12s"
      % ("group", "trades", "mean ret", "median", "% winners", "worst"))
for g in ("EARN_GAP_DOWN", "EARN_GAP_UP", "EARN_QUIET"):
    s = [t for t in TR if t["grp"] == g]
    if not s: continue
    r = [t["ret"] for t in s]
    print("  %-18s%8d%10.0f%%%10.0f%%%10.0f%%%11.0f%%"
          % (g, len(s), 100*st.mean(r), 100*st.median(r),
             100*sum(1 for x in r if x > 0)/len(r), 100*min(r)))
pdn, pup, pqt = 0.125, 0.128, 0.746
fr = {}
for g, p in (("EARN_GAP_DOWN", pdn), ("EARN_GAP_UP", pup), ("EARN_QUIET", pqt)):
    s = [t["ret"] for t in TR if t["grp"] == g]
    if s: fr[g] = (p, s)
tot = sum(p for p, _ in fr.values())
mw = sum(p*st.mean(r) for p, r in fr.values())/tot
print(f"\n  population-weighted mean return on premium: {100*mw:+.1f}%")
for hc, l in ((0.0,"no spread"),(0.05,"5%"),(0.10,"10%"),(0.20,"20%")):
    m = sum(p*st.mean([x-hc for x in r]) for p, r in fr.values())/tot
    print("    after %-12s%+7.1f%%" % (l, 100*m))
print("\n  THE TAIL - a naked short call is unbounded")
allr = [t["ret"] for t in TR]
allr.sort()
print("    worst 5 returns: " + "  ".join("%.0f%%" % (100*x) for x in allr[:5]))
print("    1st pct %.0f%%   5th pct %.0f%%   median %.0f%%"
      % (100*allr[int(.01*len(allr))], 100*allr[int(.05*len(allr))], 100*st.median(allr)))
big = [t for t in TR if t["ret"] < -2]
print("    trades losing more than 2x the premium: %d of %d (%.1f%%)"
      % (len(big), len(TR), 100*len(big)/len(TR)))
if big:
    print("    their mean loss: %.1fx premium" % abs(st.mean(t["ret"] for t in big)))
