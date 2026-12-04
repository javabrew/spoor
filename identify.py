"""STAGE 1 - IDENTIFY THE SPOOR. Full hindsight permitted. No filter yet.

The user, 2026-11-03: "We need to first research this collected pull
independently to see if we can identify the spoor with whatever posterior data
we use. Only then we can establish a filter."

So hindsight is the TOOL here, not the contamination. The question is narrow and
it is a go/no-go: on 1,157 scheduled events that gapped >=10%, can we find
positions we are CERTAIN were informed? If not - with every post-event fact
available - there is nothing to build a filter for.

Nothing in this file may be deployed. A filter is stage 2, uses only
pre-anchor features, and must be tested on cases not used to find the shape.

CERTAINTY TESTS (all post-event, all allowed at this stage)
  BUILT     open interest rises by >= MINB contracts before the anchor
  EXITED    >= 60% of that build is closed within EXITN sessions after it
  PAID      SIDE-AWARE. A long position paid if the contract finished in the
            money; a WRITTEN position paid if it finished OUT of the money and
            expired worthless. Treating ITM as "paid" regardless of side counts
            losing writers as informed - it labelled 7 written puts with a mean
            gap of -30% as informed trades, which are catastrophic losses.
  ONE ACTOR average clip size (volume / count) during the build is >= CLIP
            contracts - a 500-lot build in 4 prints is one actor, the same
            build in 180 prints is a crowd. This is the measure every earlier
            test lacked; the build-share version was inert at 86%.
  SIDE      ask share of the build's volume: >=0.60 BOUGHT, <=0.40 WRITTEN

Reports the DESCRIPTION of what is found - counts, how many cases contain one,
bought vs written, and whether the wing agrees with the gap. One row per
(case, contract); case counts are always given alongside.

Usage:  python3.12 study/spoor/identify.py [panel.csv]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, statistics as st, sys
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
PANEL = H / (sys.argv[1] if len(sys.argv) > 1 else "panel_sched.csv")
MINB, EXITN, CLIP = 100, 3, 10.0

def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d

CON = defaultdict(dict); meta = {}; spot_post = {}
for r in csv.DictReader(open(PANEL)):
    k = (r["sym"], r["anchor"], r["contract"])
    meta[(r["sym"], r["anchor"])] = (r["grp"], f(r["gap"]))
    CON[k][r["date"]] = dict(
        half=r["half"], oi=f(r["open_interest"]), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        c=f(r["close"]), K=f(r["strike"]), side=r["side"], spot=f(r["spot"]),
        exp=r["expiry"], dte=f(r["dte"]))
    if r["half"] == "POST":
        key = (r["sym"], r["anchor"])
        d = r["date"]
        if key not in spot_post or d < spot_post[key][0]:
            spot_post[key] = (d, f(r["spot"]))

POS = []
for k, days in CON.items():
    sym, anch, con = k
    pre = sorted(d for d in days if days[d]["half"] == "PRE")
    post = sorted(d for d in days if days[d]["half"] == "POST")
    if len(pre) < 3 or not post: continue
    oi = [days[d]["oi"] for d in pre]
    start, peak = oi[0], max(oi); pi = oi.index(peak); build = peak - start
    if build < MINB: continue
    rise = [i for i in range(1, len(oi)) if oi[i] > oi[i - 1]]
    bs = pre[max((rise[0] - 1) if rise else 0, 0):pi + 1]
    vol = sum(days[d]["v"] for d in bs); cnt = sum(days[d]["cnt"] for d in bs)
    clip = vol / cnt if cnt > 0 else None
    a = sum(days[d]["a"] for d in bs); b = sum(days[d]["b"] for d in bs)
    ask = a / (a + b) if a + b > 0 else None
    poi = [days[d]["oi"] for d in post]
    exit_i = next((i + 1 for i, o in enumerate(poi) if peak - o >= 0.60 * build), None)
    e0 = days[pre[pi]]
    sp = spot_post.get((sym, anch), (None, None))[1]
    itm = (sp is not None and sp > 0 and
           ((e0["side"] == "P" and sp < e0["K"]) or (e0["side"] == "C" and sp > e0["K"])))
    bought = ask is not None and ask >= 0.60
    written = ask is not None and ask <= 0.40
    # SIDE-AWARE: long pays on ITM, writer pays on OTM
    paid = (itm if bought else ((not itm) if written else None))
    grp, gap = meta[(sym, anch)]
    POS.append(dict(case=(sym, anch), side=e0["side"], gap=gap, down=gap < 0,
        build=build, clip=clip, ask=ask, exit_i=exit_i, paid=paid,
        dte=e0["dte"], otm=(e0["K"] < e0["spot"]) if e0["side"] == "P" else (e0["K"] > e0["spot"]),
        itm=itm,
        BUILT=True, EXITED=(exit_i is not None and exit_i <= EXITN),
        PAID=bool(paid), ONEACTOR=(clip is not None and clip >= CLIP),
        BOUGHT=bought, WRITTEN=written))

ncase = len({p["case"] for p in POS})
allc = len(meta)
print(f"  panel {PANEL.name}: {allc} cases, {len(CON):,} contracts")
print(f"  positions with an OI build >= {MINB}: {len(POS):,} in {ncase} cases\n")
print("  CERTAINTY TESTS - how many positions pass each")
print("  %-40s%9s%9s%9s" % ("test", "positions", "cases", "% of pos"))
for lbl, key in (("BUILT   (OI rose >= %d)" % MINB, "BUILT"),
                 ("EXITED  (>=60%% closed within %d sess)" % EXITN, "EXITED"),
                 ("PAID    (side-aware: long ITM / writer OTM)", "PAID"),
                 ("ONEACTOR(avg clip >= %.0f contracts)" % CLIP, "ONEACTOR"),
                 ("BOUGHT  (ask share >= 0.60)", "BOUGHT"),
                 ("WRITTEN (ask share <= 0.40)", "WRITTEN")):
    g = [p for p in POS if p[key]]
    print("  %-40s%9d%9d%8.0f%%" % (lbl, len(g), len({p['case'] for p in g}),
                                    100 * len(g) / max(len(POS), 1)))

print("\n  COMBINATIONS - the identification ladder")
def show(lbl, pred):
    g = [p for p in POS if pred(p)]
    cs = {p["case"] for p in g}
    if not g:
        print("  %-44s%6d" % (lbl, 0)); return g
    wing_ok = sum(1 for p in g if (p["side"] == "P") == p["down"])
    # BASELINE: what the WING MIX alone predicts, given the pool's up/down split
    npp = sum(1 for p in g if p["side"] == "P") / len(g)
    pd_ = sum(1 for p in g if p["down"]) / len(g)
    chance = npp * pd_ + (1 - npp) * (1 - pd_)
    print("  %-40s%6d pos %5d cases   wing agrees %3.0f%%  (wing-mix chance %3.0f%%, edge %+.0f)"
          % (lbl, len(g), len(cs), 100 * wing_ok / len(g), 100 * chance,
             100 * (wing_ok / len(g) - chance)))
    return g
show("BUILT + EXITED", lambda p: p["EXITED"])
show("BUILT + EXITED + PAID", lambda p: p["EXITED"] and p["PAID"])
show("... + ONE ACTOR", lambda p: p["EXITED"] and p["PAID"] and p["ONEACTOR"])
show("... + OTM", lambda p: p["EXITED"] and p["PAID"] and p["ONEACTOR"] and p["otm"])
core = show("... + SIGNED (bought or written)",
            lambda p: p["EXITED"] and p["PAID"] and p["ONEACTOR"] and p["otm"]
            and (p["BOUGHT"] or p["WRITTEN"]))

if core:
    print("\n  THE IDENTIFIED SET - what does it look like?")
    print("  %d positions in %d of %d cases (%.0f%%)"
          % (len(core), len({p['case'] for p in core}), allc,
             100 * len({p['case'] for p in core}) / max(allc, 1)))
    print("\n  %-18s%9s%9s%9s%9s" % ("cell", "n", "cases", "%DOWN", "gap mean"))
    base = sum(1 for c in meta if meta[c][1] < 0) / max(allc, 1)
    for wing in ("P", "C"):
        for lbl2, key2 in (("BOUGHT", "BOUGHT"), ("WRITTEN", "WRITTEN")):
            g = [p for p in core if p["side"] == wing and p[key2]]
            if not g: continue
            d = sum(1 for p in g if p["down"])
            print("  %-18s%9d%9d%8.0f%%%+9.1f%%"
                  % ("%s %s" % ("put" if wing == "P" else "call", lbl2), len(g),
                     len({p['case'] for p in g}), 100 * d / len(g),
                     st.mean(p["gap"] for p in g)))
    print("  %-18s%9s%9s%8.0f%%" % ("POOL BASE RATE", "", allc, 100 * base))
    print("\n  shape of the identified positions")
    for fld, lbl3 in (("build", "OI build (contracts)"), ("clip", "avg clip size"),
                      ("ask", "ask share"), ("dte", "days to expiry at entry")):
        v = [p[fld] for p in core if p[fld] is not None]
        if v: print("    %-26s median %.1f   10th %.1f   90th %.1f"
                    % (lbl3, st.median(v), sorted(v)[int(.1*len(v))], sorted(v)[int(.9*len(v))]))

print("\n  === THE NON-TAUTOLOGICAL LADDER (no PAID anywhere) ===")
print("  PAID forces the wing to agree with the gap, so any cell containing it")
print("  is circular. These rows select on BEHAVIOUR only.")
print("  ONE OBSERVATION PER CASE: among a case's identified positions the one")
print("  with the LARGEST OI build is the trace, and it alone casts the vote.")
print()

def predict(p):
    """the premise: bought puts / written calls -> DOWN; written puts / bought calls -> UP"""
    if p["side"] == "P":
        return True if p["BOUGHT"] else (False if p["WRITTEN"] else None)
    return False if p["BOUGHT"] else (True if p["WRITTEN"] else None)

print("  %-38s%7s%8s%9s%11s%9s" % ("selection","cases","hit","majority","edge","unanim"))
for lbl, pred in (
        ("EXITED", lambda p: p["EXITED"]),
        ("EXITED + ONE ACTOR", lambda p: p["EXITED"] and p["ONEACTOR"]),
        ("EXITED + ONE ACTOR + OTM", lambda p: p["EXITED"] and p["ONEACTOR"] and p["otm"]),
        ("ONE ACTOR + OTM (no exit)", lambda p: p["ONEACTOR"] and p["otm"]),
        ("ONE ACTOR only", lambda p: p["ONEACTOR"])):
    bycase = {}
    for q in POS:
        if not pred(q) or predict(q) is None:
            continue
        c = q["case"]
        if c not in bycase or q["build"] > bycase[c]["build"]:
            bycase[c] = q
    if len(bycase) < 10:
        print("  %-38s%7d   too few" % (lbl, len(bycase))); continue
    rows = list(bycase.values())
    ok = sum(1 for q in rows if predict(q) == q["down"])
    nd = sum(1 for q in rows if q["down"])
    maj = max(nd, len(rows) - nd) / len(rows)
    # unanimity: cases where every qualifying position votes the same way
    votes = {}
    for q in POS:
        if not pred(q) or predict(q) is None: continue
        votes.setdefault(q["case"], set()).add(predict(q))
    un = [c for c, v in votes.items() if len(v) == 1]
    uok = sum(1 for c in un if list(votes[c])[0] == dict((q["case"], q["down"]) for q in POS)[c])
    print("  %-38s%7d%7.0f%%%9.0f%%%+10.0f pt%6d/%.0f%%"
          % (lbl, len(rows), 100*ok/len(rows), 100*maj,
             100*(ok/len(rows)-maj), len(un), 100*uok/max(len(un),1)))

print("\n  BOUGHT vs WRITTEN among behaviourally-identified positions")
g=[q for q in POS if q["EXITED"] and q["ONEACTOR"]]
nb=sum(1 for q in g if q["BOUGHT"]); nw=sum(1 for q in g if q["WRITTEN"])
print("  of %d exited one-actor positions: %d BOUGHT, %d WRITTEN, %d mid-market"
      % (len(g), nb, nw, len(g)-nb-nw))
cs={q["case"] for q in g}
print("  in %d cases; pool base rate %.0f%% DOWN"
      % (len(cs), 100*sum(1 for c in meta if meta[c][1]<0)/max(len(meta),1)))
