"""Apply R4 MECHANICALLY to the 15 rehearsal cases. Emit UP10 or UNKNOWN.

A rule applied by code cannot be influenced by my knowing the outcomes, which
my judgement could. Thresholds are the ones stated in RULES_v2.md and are
PROVISIONAL - not fitted here.

  a OUTRIGHT   not a package leg (pairwise size match, ANY expiry)
  b LARGE      >= 20x the case's own median order size
  c DOMINANT   >= 2x the largest opposing outright order
  d UNBOUNDED  a CALL (UP10 is the only output besides UNKNOWN)
  e CHEAP      premium per contract <= 4% of spot at the trade
  f OPENING    dOI/size > 0            (not assessed if OI missing)
  g SURVIVES   OI at anchor >= 70% of peak OI built  (same)
  h ONE ACTOR  order >= 0.50 of that contract's whole-day volume
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, statistics as st, sys, pathlib
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
TICKS, OIF = H/"ticks_set.csv", H/"oi15.csv"

LARGE, DOMINANT, CHEAP, ACTOR, SURV = 20.0, 2.0, 4.0, 0.50, 70.0

rows = defaultdict(list); gap = {}
for r in csv.DictReader(open(TICKS)):
    k = (r["sym"], r["anchor"]); gap[k] = float(r["gap"])
    r["size"] = float(r["size"]); r["prem"] = float(r["prem"])
    r["strike"] = float(r["strike"]); r["price"] = float(r["price"])
    r["S"] = float(r["spot_at_trade"]) if r["spot_at_trade"] else 0.0
    rows[k].append(r)

OI = defaultdict(dict); VOL = defaultdict(dict)
for r in csv.DictReader(open(OIF)):
    key = (r["sym"], r["expiry"][:10], float(r["strike"]), r["side"])
    if r["open_interest"]: OI[key][r["date"]] = float(r["open_interest"])
    if r["volume"]: VOL[key][r["date"]] = float(r["volume"])
def iso(e): return "%s-%s-%s" % (e[:4], e[4:6], e[6:8]) if len(e) == 8 else e
def d2(d):  return "%s-%s-%s" % (d[:4], d[4:6], d[6:8])

out = []
for k, rs in sorted(rows.items(), key=lambda x: x[0][1]):
    sym, anch = k
    O = defaultdict(list)
    for r in rs: O[(r["date"], r["ts"], r["expiry"], r["strike"], r["side"])].append(r)
    orders = []
    for ok, g in O.items():
        sz = sum(x["size"] for x in g)
        orders.append(dict(date=ok[0], ts=ok[1], expiry=ok[2], strike=ok[3], side=ok[4],
            size=sz, prints=len(g), venues=len({x["exch"] for x in g}),
            prem=sum(x["prem"] for x in g), S=g[0]["S"]))
    byts = defaultdict(list)
    for o in orders: byts[(o["date"], o["ts"])].append(o)
    pkg = set()
    for _, g in byts.items():
        for i in range(len(g)):
            for j in range(i+1, len(g)):
                a, b = g[i], g[j]
                if (a["expiry"],a["strike"],a["side"]) == (b["expiry"],b["strike"],b["side"]): continue
                if min(a["size"],b["size"])/max(a["size"],b["size"]) >= 0.9:
                    pkg.add(id(a)); pkg.add(id(b))
    med = st.median([o["size"] for o in orders]) or 1
    outright = [o for o in orders if id(o) not in pkg]
    best, why = None, []
    for o in sorted(outright, key=lambda o: -o["size"]):
        f = []
        if o["side"] != "C": f.append("d:not a call")
        if o["size"] < LARGE*med: f.append("b:%.0fx<%.0fx" % (o["size"]/med, LARGE))
        opp = max([x["size"] for x in outright if x["side"] != o["side"]] or [0])
        if opp and o["size"] < DOMINANT*opp: f.append("c:not dominant")
        ppc = (o["prem"]/o["size"]/100) if o["size"] else 0
        cheap = 100*ppc/o["S"] if o["S"] else 999
        if cheap > CHEAP: f.append("e:cost %.1f%% of spot" % cheap)
        key = (sym, iso(o["expiry"]), o["strike"], o["side"])
        oim, vm = OI.get(key) or {}, VOL.get(key) or {}
        td = d2(o["date"])
        cur = oim.get(td); nxt = next((oim[x] for x in sorted(oim) if x > td), None)
        if cur is not None and nxt is not None and (nxt-cur) <= 0: f.append("f:CLOSED")
        pre = [oim[x] for x in sorted(oim) if x <= anch]
        at = next((oim[x] for x in sorted(oim) if x >= anch), None)
        if pre and at and max(pre) > 0 and 100*at/max(pre) < SURV: f.append("g:did not survive")
        day = vm.get(td)
        if day and o["size"]/day < ACTOR: f.append("h:share %.2f" % (o["size"]/day))
        if not f: best = o; break
        why.append("%s %.0f lots %s%.0f: %s" % (o["date"][4:], o["size"], o["side"],
                                                o["strike"], "; ".join(f)))
    call = "UP10" if best else "UNKNOWN"
    out.append((sym, anch, call, best, why[:1]))

print("  R4 APPLIED MECHANICALLY TO THE 15 REHEARSAL CASES")
print("  thresholds: large %.0fx med, dominant %.0fx, cheap <=%.0f%% of spot," % (LARGE,DOMINANT,CHEAP))
print("              one-actor share >=%.2f, survival >=%.0f%%" % (ACTOR,SURV))
print()
print("  %-6s%-12s%9s   %s" % ("sym","anchor","call","the qualifying order, or why the largest outright failed"))
for sym, anch, call, best, why in out:
    if best:
        d = "%s %.0f lots %s%.0f %.0f%% of day" % (best["date"][4:], best["size"],
            best["side"], best["strike"], 0)
        print("  %-6s%-12s%9s   %s %.0f lots %s%.0f  $%.0fk  %d venue(s)" % (
            sym, anch, call, best["date"][4:], best["size"], best["side"],
            best["strike"], best["prem"]/1000, best["venues"]))
    else:
        print("  %-6s%-12s%9s   %s" % (sym, anch, call, why[0] if why else "no outright orders"))
print()
fires = [(s,a,c) for s,a,c,b,w in out if c == "UP10"]
print("  FIRES: %d of %d cases (%.0f%% coverage)" % (len(fires), len(out), 100*len(fires)/len(out)))
print()
print("  === SCORING ===")
nd = sum(1 for k in gap if gap[k] >= 10)
print("  UP10 base rate in this sample: %d of %d = %.0f%%" % (nd, len(gap), 100*nd/len(gap)))
if fires:
    hit = sum(1 for s,a,c in fires if gap[(s,a)] >= 10)
    print("  precision on fires: %d of %d = %.0f%%" % (hit, len(fires), 100*hit/len(fires)))
    print()
    for s,a,c in fires:
        g = gap[(s,a)]
        print("    %-6s %s  actual %+.1f%%  %s" % (s, a, g, "HIT" if g >= 10 else "miss"))
    print()
    miss = [(s,a) for s,a,c in [(x[0],x[1],x[2]) for x in out if x[2]=="UNKNOWN"] if gap[(s,a)] >= 10]
    print("  UP10 cases the rule stayed SILENT on: %d" % len(miss))
    for s,a in miss: print("    %-6s %s  actual %+.1f%%" % (s, a, gap[(s,a)]))
