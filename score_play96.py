"""Score the 96-case playground. Runs the frozen candidate plus the three
measures the user asked to add, and reports LIFT beside the sample's own base
rate - precision does not transfer between samples with different base rates.

FROZEN CANDIDATE  mean clip of an outright-call campaign / that strike's own
                  median daily volume. One actor places consistently large
                  clips; a crowd places many small ones.
ALSO COMPUTED (not in the rule yet)
  EXPOSURE   dOI x delta x 100 x spot / the stock's daily dollar volume
             - how big is the new position relative to the company
  CHAINDOI   net call OI build minus net put OI build over the span
             - OI rises only when positions OPEN, so this is direction
               without needing a quote
  DV         case option premium, last 2 sessions / first 2
             - the within-case ramp, as an EVENT gate, direction-blind
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, math, statistics as st, pathlib
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)

rows = defaultdict(list)
for f in ("batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv","p3_ticks.csv","p4_ticks.csv"):
    try:
        for r in csv.DictReader(open(H/f)):
            for k in ("size","prem","strike"): r[k] = float(r[k])
            r["S"] = float(r["spot_at_trade"]) if r["spot_at_trade"] else 0.0
            r["dte"] = float(r["dte_at_anchor"] or 0)
            rows[(r["sym"], r["anchor"])].append(r)
    except FileNotFoundError: pass

OI = defaultdict(dict); VOL = defaultdict(dict)
for r in csv.DictReader(open(H/"oi_exact.csv")):
    key = (r["sym"], r["expiry"][:10], float(r["strike"]), r["side"])
    if r["open_interest"]: OI[key][r["date"]] = float(r["open_interest"])
    if r["volume"]:        VOL[key][r["date"]] = float(r["volume"])
SDV = defaultdict(dict)                      # stock dollar volume per session
for f in ("batch1_stock.csv","p1_stock.csv","p2_stock.csv","p3_stock.csv","p4_stock.csv"):
    try:
        for r in csv.DictReader(open(H/f)):
            SDV[r["sym"]][r["date"]] = SDV[r["sym"]].get(r["date"],0.0) + float(r["price"])*float(r["size"])
    except FileNotFoundError: pass
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 else e
def d2(d):  return "%s-%s-%s" % (d[:4],d[4:6],d[6:8])

def orders_of(rs):
    O = defaultdict(list)
    for r in rs: O[(r["date"],r["ts"],r["expiry"],r["strike"],r["side"])].append(r)
    orders = [dict(date=k[0],ts=k[1],expiry=k[2],strike=k[3],side=k[4],
                   size=sum(x["size"] for x in g),prem=sum(x["prem"] for x in g),
                   S=g[0]["S"]) for k,g in O.items()]
    byts = defaultdict(list)
    for o in orders: byts[(o["date"],o["ts"])].append(o)
    pkg = set()
    for _,g in byts.items():
        for i in range(len(g)):
            for j in range(i+1,len(g)):
                a,b = g[i],g[j]
                if (a["expiry"],a["strike"],a["side"])==(b["expiry"],b["strike"],b["side"]): continue
                if min(a["size"],b["size"])/max(a["size"],b["size"])>=0.9: pkg.add(id(a)); pkg.add(id(b))
    return orders, pkg

def measures(sym, anch, rs):
    orders, pkg = orders_of(rs)
    ds = sorted({o["date"] for o in orders})
    # --- FROZEN: mean clip of an outright-call campaign / strike median ------
    grp = defaultdict(list)
    for o in orders:
        if o["side"]=="C" and id(o) not in pkg:
            grp[(o["date"],o["expiry"],o["strike"])].append(o["size"])
    clip, cdesc = None, ""
    for (date,exp,strike), sz in grp.items():
        v = VOL.get((sym, iso(exp), strike, "C")) or {}
        td = d2(date); other = [x for d,x in v.items() if d!=td and x>0]
        if not other: continue
        m = (sum(sz)/len(sz))/st.median(other)
        if clip is None or m > clip:
            clip = m
            cdesc = "%s %dord mean %.0f C%.0f base %.0f" % (
                date[4:], len(sz), sum(sz)/len(sz), strike, st.median(other))
    # --- EXPOSURE: new call OI value / stock dollar volume -------------------
    expo = None
    for o in orders:
        if o["side"]!="C" or id(o) in pkg: continue
        m = OI.get((sym, iso(o["expiry"]), o["strike"], "C")) or {}
        td = d2(o["date"])
        cur = m.get(td); nxt = next((m[x] for x in sorted(m) if x>td), None)
        if cur is None or nxt is None: continue
        doi = nxt - cur
        if doi <= 0 or not o["S"]: continue
        mny = o["strike"]/o["S"]
        delta = 0.5 if mny<=1 else max(0.05, 0.5*math.exp(-6*(mny-1)))
        sdv = SDV.get(sym,{}).get(o["date"])
        if not sdv: continue
        e = (doi*delta*100*o["S"])/sdv
        if expo is None or e > expo: expo = e
    # --- CHAIN dOI: net call build minus net put build ----------------------
    cb = pb = 0.0
    for key,m in OI.items():
        if key[0]!=sym: continue
        dd = sorted(x for x in m if x <= anch)
        if len(dd)<2: continue
        d = m[dd[-1]]-m[dd[0]]
        if key[3]=="C": cb += d
        else: pb += d
    chaindoi = (cb-pb)/max(abs(cb)+abs(pb),1)
    # --- DV: event gate, direction-blind -----------------------------------
    dv = None
    if len(ds)>=4:
        e = sum(o["prem"] for o in orders if o["date"] in ds[:2])
        l = sum(o["prem"] for o in orders if o["date"] in ds[-2:])
        dv = l/e if e>0 else None
    return dict(clip=clip, cdesc=cdesc, expo=expo, chaindoi=chaindoi, dv=dv,
                norders=len(orders), prem=sum(o["prem"] for o in orders))

sealed = {(c["sym"],c["anchor"]): c for c in json.load(open(H/"PLAY148_sealed.json"))}
out = []
for k, rs in rows.items():
    m = measures(k[0], k[1], rs)
    s = sealed.get(k, {})
    g = s.get("gap", None)
    out.append(dict(sym=k[0], anchor=k[1], gap=g, flat=s.get("flat", False), **m))

n = len(out)
up10 = [c for c in out if c["gap"] is not None and c["gap"] >= 10]
base = len(up10)/n if n else 0
print("=" * 78)
print("  PLAYGROUND SCORED: %d cases collected" % n)
print("  composition: UP10 %d   DOWN10 %d   FLAT10 %d   (UP10 base rate %.1f%%)" % (
    len(up10),
    sum(1 for c in out if c["gap"] is not None and c["gap"] <= -10),
    sum(1 for c in out if c["gap"] is not None and -10 < c["gap"] < 10),
    100*base))
print("=" * 78)
for name, key, hi in (("FROZEN mean-clip / strike median","clip",True),
                      ("EXPOSURE new delta-adj call OI as % of one day of stock $volume","expo",True),
                      ("CHAIN dOI call-minus-put build","chaindoi",True),
                      ("DV case premium ramp (EVENT gate)","dv",True)):
    sc = [c for c in out if c[key] is not None and c["gap"] is not None]
    if len(sc) < 8:
        print("\n  %-40s only %d scorable - skipped" % (name, len(sc))); continue
    sc.sort(key=lambda c: -c[key] if hi else c[key])
    u  = [c for c in sc if c["gap"] >= 10]
    d  = [c for c in sc if c["gap"] <= -10]
    fl = [c for c in sc if c["flat"]]
    mid= [c for c in sc if not c["flat"] and -10 < c["gap"] < 10]
    print("\n  %s" % name)
    print("    scorable %d of %d" % (len(sc), n))
    print("    THREE-WAY MEDIANS — FLAT must score LOW for the rule to stay silent")
    for lbl, grp in (("UP10", u), ("DOWN10", d), ("FLAT", fl), ("gapped <10%", mid)):
        if grp:
            print("      %-13s n=%-4d median %8.2f    p75 %8.2f    max %8.2f" % (
                lbl, len(grp), st.median([c[key] for c in grp]),
                sorted([c[key] for c in grp])[int(.75*len(grp))],
                max(c[key] for c in grp)))
    if fl and u:
        ratio = st.median([c[key] for c in u]) / max(st.median([c[key] for c in fl]), 1e-9)
        print("      UP10 / FLAT median ratio: %.2fx   (>1 means FLAT scores lower = good)" % ratio)
    # GRADED OUTCOME, not a binary at an arbitrary 10%. The user, 2026-11-08:
    # "If 9% gap and you detected it as UP, it is strange to call it a mistake."
    # A +9% fire is nearly a win; a -11% fire is a real mistake. Report the
    # realised move distribution for fires vs the rest, plus several thresholds.
    print("    %-9s%6s%8s%9s   %-38s%9s" % (
        "coverage","fires","mean mv","vs rest","UP10 / UP_SOME / FLAT / DN_SOME / DN10","dir hit"))
    for cov in (0.10, 0.20, 0.30, 0.40):
        k2 = max(1, int(round(cov*len(sc))))
        f  = sc[:k2]; rest = sc[k2:]
        mv = [c["gap"] for c in f]; rv = [c["gap"] for c in rest]
        def lab(g):
            return ("UP10" if g>=10 else "UP_SOME" if g>=3 else "FLAT"
                    if g>-3 else "DOWN_SOME" if g>-10 else "DOWN10")
        cnt = {k:0 for k in ("UP10","UP_SOME","FLAT","DOWN_SOME","DOWN10")}
        for c in f: cnt[lab(c["gap"])] += 1
        dirhit = 100*(cnt["UP10"]+cnt["UP_SOME"])/len(f)
        print("    %-9s%6d%7.2f%%%8.2f%%   %-38s%8.0f%%" % (
            "%.0f%%" % (100*cov), len(f), st.mean(mv),
            (st.mean(mv)-st.mean(rv)) if rv else float("nan"),
            "  ".join("%d" % cnt[k] for k in ("UP10","UP_SOME","FLAT","DOWN_SOME","DOWN10")),
            dirhit))
    k2 = max(1, int(round(0.20*len(sc))))
    f = sc[:k2]
    h10 = sum(1 for c in f if c["gap"] >= 10)
    hdir = sum(1 for c in f if c["gap"] >= 3)
    # LIFT MUST USE THIS SAMPLE'S OWN BASE RATE, not the population's.
    # The playground is deliberately enriched with UP10 cases (the 18-case arm
    # added 2026-11-08), so its UP10 rate is ~17.5% by construction, not the
    # population's 11.3%. Dividing by 0.113 would turn a fire rate of 17.5% -
    # which carries ZERO information here - into a spurious 1.55x lift.
    sb10 = sum(1 for c in sc if c["gap"] >= 10)/len(sc)
    sbd  = sum(1 for c in sc if c["gap"] >= 3)/len(sc)
    print("    at 20% coverage vs THIS SAMPLE'S OWN base rates (it is enriched):")
    print("      UP10 %.0f%% of fires   sample base %.1f%%   lift %s" % (
        100*h10/len(f), 100*sb10,
        ("%.2fx" % ((h10/len(f))/sb10)) if sb10 > 0 else "n/a (no UP10 in scorable set)"))
    print("      direction-right %.0f%% of fires   sample base %.1f%%   lift %s" % (
        100*hdir/len(f), 100*sbd,
        ("%.2fx" % ((hdir/len(f))/sbd)) if sbd > 0 else "n/a"))
    print("      (population rates for reference only: UP10 11.3%, up>=3% 30.6% -")
    print("       they do NOT apply to an enriched sample and must not be the divisor)")
    if fl:
        print("    FLAT CONTAMINATION OF THE FIRES")
        for cov in (0.10, 0.20, 0.30):
            k2 = max(1, int(round(cov*len(sc))))
            nf = sum(1 for c in sc[:k2] if c["flat"])
            exp = len(fl)*k2/len(sc)
            print("      at %2.0f%% coverage: %d of %d fires are FLAT (chance would give %.1f)" % (
                100*cov, nf, k2, exp))
        print("      %d FLAT cases in the scorable sample of %d" % (len(fl), len(sc)))
print()
print("  TOP 20 BY THE FROZEN MEASURE")
print("  %-6s%-12s%8s%9s%8s%9s%8s   %s" % ("sym","anchor","gap%","clip","expo","chaindOI","dV","campaign"))
for c in sorted([c for c in out if c["clip"] is not None], key=lambda c:-c["clip"])[:20]:
    print("  %-6s%-12s%7.1f%%%8.1fx%7s%9.2f%8s   %s" % (
        c["sym"], c["anchor"], c["gap"] if c["gap"] is not None else float("nan"), c["clip"],
        ("%.3f" % c["expo"]) if c["expo"] is not None else "-", c["chaindoi"],
        ("%.1fx" % c["dv"]) if c["dv"] is not None else "-", c["cdesc"]))
uns = [c for c in out if c["clip"] is None]
if uns:
    print("\n  UNSCORABLE on the frozen measure: %d  %s" % (len(uns), sorted({c['sym'] for c in uns})))
