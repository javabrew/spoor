"""THE P&L OF THE WITHIN-NAME NORMALISED SIGNATURE.

The absolute signature shifted direction too and still lost -19.2%/trade,
because the options were priced above fair for the move. So the normalised
version's +12.0 point DOWN-minus-UP shift has to clear the premium.

Rule: when a name's pre-event put premium is in the TOP QUARTILE of its own
quarters, buy the largest qualifying put at that session's close, sell at the
first post-announcement close. Every fire, no outcome selection.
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
CON = defaultdict(dict); grp = {}; gap = {}
for r in csv.DictReader(open(H / "panel_sched.csv")):
    oi = f(r["open_interest"])
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = dict(
        half=r["half"], oi=(oi if oi > 0 else None), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        side=r["side"], dte=f(r["dte"]), c=f(r["close"]))
    grp[(r["sym"], r["anchor"])] = r["grp"]; gap[(r["sym"], r["anchor"])] = f(r["gap"])
PREM = defaultdict(float); BEST = {}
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
    x1 = days[post[0]]["c"]
    for i, d in enumerate(pre):
        rr = days[d]
        if rr["v"] <= 0 or rr["c"] <= 0 or rr["dte"] <= 1 or rr["cnt"] <= 0: continue
        tt = rr["a"] + rr["b"]
        if tt <= 0 or rr["a"]/tt < 0.65: continue
        nx = [x for x in sorted(days) if x > d]
        if not nx or days[nx[0]]["oi"] is None or rr["oi"] is None: continue
        if days[nx[0]]["oi"] - rr["oi"] <= 0: continue
        if not (1 <= len(pre)-1-i <= 15): continue
        p = rr["v"]*rr["c"]*100
        key = (sym, anch)
        PREM[key] += p
        if key not in BEST or p > BEST[key][2]:
            BEST[key] = (rr["c"], (x1 if x1 else 0.0), p)
byname = defaultdict(list)
for c in grp: byname[c[0]].append(c)
TR = []
for s, cs in byname.items():
    if len(cs) < 6: continue
    prem = {c: PREM.get(c, 0.0) for c in cs}
    v = sorted(prem.values()); cut = v[min(int(0.75*len(v)), len(v)-1)]
    for c in cs:
        if prem[c] >= cut and prem[c] > 0 and c in BEST:
            e, x, _p = BEST[c]
            if e > 0: TR.append(dict(grp=grp[c], ret=(x-e)/e, gap=gap[c]))
print(f"  {len(TR)} trades (top-quartile-for-the-name fires with a priceable put)\n")
print("  %-18s%8s%11s%11s%11s" % ("group", "trades", "mean ret", "median", "% winners"))
pdn, pup, pqt = 0.125, 0.128, 0.746
fr = {}
for g, p in (("EARN_GAP_DOWN", pdn), ("EARN_GAP_UP", pup), ("EARN_QUIET", pqt)):
    s = [t["ret"] for t in TR if t["grp"] == g]
    if not s: continue
    fr[g] = (p, s)
    print("  %-18s%8d%10.0f%%%10.0f%%%10.0f%%"
          % (g, len(s), 100*st.mean(s), 100*st.median(s),
             100*sum(1 for x in s if x > 0)/len(s)))
tot = sum(p for p, _ in fr.values())
print("\n  population-weighted mean return per trade")
for hc, l in ((0.0,"before costs"),(0.05,"5% round-trip spread"),
              (0.10,"10%"),(0.20,"20%")):
    m = sum(p*st.mean([x-hc for x in r]) for p, r in fr.values())/tot
    print("    %-26s%+7.1f%%" % (l, 100*m))
print("\n  for comparison, the ABSOLUTE >=$20k signature was -19.2%% before costs")

print("\n\n  ======== DIRECTION WITHOUT MAGNITUDE: SHORT THE STOCK ========")
print("  a long put needs both. shorting the shares needs only direction -")
print("  no premium, no decay. the whole return is the announcement move.\n")
allg = defaultdict(list)
for s, cs in byname.items():
    if len(cs) < 6: continue
    prem = {c: PREM.get(c, 0.0) for c in cs}
    v = sorted(prem.values()); cut = v[min(int(0.75*len(v)), len(v)-1)]
    for c in cs:
        allg["fired" if (prem[c] >= cut and prem[c] > 0) else "not"].append(gap[c])
import statistics as st2
print("  %-10s%9s%12s%12s%12s%11s" % ("", "cases", "mean gap", "median", "% negative", "worst"))
for k in ("fired", "not"):
    g = allg[k]
    print("  %-10s%9d%+11.2f%%%+11.2f%%%11.0f%%%+10.0f%%"
          % (k, len(g), st2.mean(g), st2.median(g),
             100*sum(1 for x in g if x < 0)/len(g), min(g)))
import random
rnd2 = random.Random(41)
a, b = allg["fired"], allg["not"]
d = st2.mean(a) - st2.mean(b)
bs = sorted(st2.mean([a[rnd2.randrange(len(a))] for _ in a]) -
            st2.mean([b[rnd2.randrange(len(b))] for _ in b]) for _ in range(4000))
print("\n  mean announcement move, fired MINUS not fired = %+.2f%%   95%% CI [%+.2f, %+.2f]"
      % (d, bs[100], bs[3899]))
print("  -> shorting the shares into the print when the signature fires earns")
print("     %+.2f%% per event before costs, over one session." % st2.mean(a))
print("     (the unconditional earnings move in this panel is %+.2f%%)" % st2.mean(a+b))
print("\n  VERDICT: %s" % ("the shift is NEGATIVE and excludes zero - a delta-one short has an edge"
      if bs[3899] < 0 else "the shift includes zero - no delta-one edge either"))

print("\n  RISK OF THE SHORT - the 54%/50% hit rate says the mean is tail-driven")
a, b = allg["fired"], allg["not"]
sa = sorted(a)
print("    distribution of the announcement move when FIRED (a short earns the negative)")
for q, l in ((0.01,"1st pct"),(0.05,"5th"),(0.25,"25th"),(0.50,"median"),
             (0.75,"75th"),(0.95,"95th"),(0.99,"99th")):
    print("      %-10s%+8.1f%%" % (l, sa[int(q*(len(sa)-1))]))
sd = st2.stdev(a)
print("    mean %+.2f%%   stdev %.2f%%   mean/stdev %.3f" % (st2.mean(a), sd, -st2.mean(a)/sd))
print("    per-event edge / per-event risk is the Sharpe of ONE trade;")
print("    across n independent events the Sharpe scales by sqrt(n).")
import math
for n in (100, 400, 800):
    print("      %d events/yr -> annual Sharpe ~ %.2f" % (n, (-st2.mean(a)/sd)*math.sqrt(n)))
up = [x for x in a if x > 0]
print("\n    the SHORT's losses (up gaps while fired): %d of %d" % (len(up), len(a)))
print("      mean loss %+.1f%%   worst %+.1f%%   over +20%%: %d   over +30%%: %d"
      % (st2.mean(up), max(up), sum(1 for x in up if x > 20), sum(1 for x in up if x > 30)))
print("\n    TRIMMED: drop the best and worst 1%% of outcomes")
tr = sa[int(.01*len(sa)):int(.99*len(sa))]
print("      trimmed mean %+.2f%%  (untrimmed %+.2f%%)" % (st2.mean(tr), st2.mean(a)))
trb = sorted(b)[int(.01*len(b)):int(.99*len(b))]
print("      trimmed not-fired %+.2f%%  -> trimmed difference %+.2f%%"
      % (st2.mean(trb), st2.mean(tr)-st2.mean(trb)))
