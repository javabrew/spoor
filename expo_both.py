"""EXPOSURE, both readings, scored side by side.

CONTRACT-LEVEL  dOI x delta x 100 x spot / stock $vol
                how much NEW POSITIONING appeared in that strike.
                dOI is a contract-DAY quantity, so this is not about one actor.

ORDER-LEVEL     the same, but dOI scaled by the order's share of that
                contract-day's volume: an 8-lot order inside a 1,200-lot day
                is credited with ~1% of the build.
                This is "one actor's new position relative to the company",
                which is what the measure was described as.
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
for f in ("batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv"):
    try:
        for r in csv.DictReader(open(H/f)):
            for k in ("size","prem","strike"): r[k] = float(r[k])
            r["S"] = float(r["spot_at_trade"]) if r["spot_at_trade"] else 0.0
            rows[(r["sym"], r["anchor"])].append(r)
    except FileNotFoundError: pass
OI = defaultdict(dict); VOL = defaultdict(dict)
for r in csv.DictReader(open(H/"oi_exact.csv")):
    k = (r["sym"], r["expiry"][:10], float(r["strike"]), r["side"])
    if r["open_interest"]: OI[k][r["date"]] = float(r["open_interest"])
    if r["volume"]:        VOL[k][r["date"]] = float(r["volume"])
SDV = defaultdict(dict)
for f in ("batch1_stock.csv","p1_stock.csv","p2_stock.csv"):
    try:
        for r in csv.DictReader(open(H/f)):
            SDV[r["sym"]][r["date"]] = SDV[r["sym"]].get(r["date"],0.0)+float(r["price"])*float(r["size"])
    except FileNotFoundError: pass
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 else e
def d2(d):  return "%s-%s-%s" % (d[:4],d[4:6],d[6:8])

sealed = {(c["sym"],c["anchor"]): c for c in json.load(open(H/"BATCH1_sealed.json"))}
out = []
for (sym,anch), rs in rows.items():
    O = defaultdict(list)
    for r in rs: O[(r["date"],r["ts"],r["expiry"],r["strike"],r["side"])].append(r)
    orders = [dict(date=k[0],ts=k[1],expiry=k[2],strike=k[3],side=k[4],
                   size=sum(x["size"] for x in g),S=g[0]["S"]) for k,g in O.items()]
    byts = defaultdict(list)
    for o in orders: byts[(o["date"],o["ts"])].append(o)
    pkg = set()
    for _,g in byts.items():
        for i in range(len(g)):
            for j in range(i+1,len(g)):
                a,b = g[i],g[j]
                if (a["expiry"],a["strike"],a["side"])==(b["expiry"],b["strike"],b["side"]): continue
                if min(a["size"],b["size"])/max(a["size"],b["size"])>=0.9: pkg.add(id(a)); pkg.add(id(b))
    bestC = bestO = None; descC = descO = ""
    for o in orders:
        if o["side"] != "C" or id(o) in pkg or not o["S"]: continue
        key = (sym, iso(o["expiry"]), o["strike"], "C")
        m = OI.get(key) or {}; v = VOL.get(key) or {}
        td = d2(o["date"])
        cur = m.get(td); nxt = next((m[x] for x in sorted(m) if x>td), None)
        if cur is None or nxt is None: continue
        doi = nxt-cur
        if doi <= 0: continue
        # VALIDITY: open interest cannot rise by more than the volume traded.
        # 13% of contract-days violate this - CBRE showed OI_BUILD +1817 on
        # volume 1. DTM topped both exposure rankings on OI_BUILD +1184 with
        # 8 lots traded. Those are data errors, not large positions.
        dayv = (VOL.get(key) or {}).get(td)
        if dayv is None or doi > dayv + 0.5: continue
        sdv = SDV.get(sym,{}).get(o["date"])
        if not sdv: continue
        mny = o["strike"]/o["S"]
        delta = 0.5 if mny<=1 else max(0.05, 0.5*math.exp(-6*(mny-1)))
        ec = (doi*delta*100*o["S"])/sdv
        day = v.get(td)
        share = min(o["size"]/day, 1.0) if day else None
        eo = (doi*share*delta*100*o["S"])/sdv if share is not None else None
        if bestC is None or ec > bestC:
            bestC = ec; descC = "%s %.0f lots C%.0f dOI%+.0f" % (o["date"][4:],o["size"],o["strike"],doi)
        if eo is not None and (bestO is None or eo > bestO):
            bestO = eo; descO = "%s %.0f lots C%.0f share %.2f" % (o["date"][4:],o["size"],o["strike"],share)
    s = sealed.get((sym,anch), {})
    out.append(dict(sym=sym,anchor=anch,gap=s.get("gap"),flat=s.get("flat",False),
                    ec=bestC,eo=bestO,dc=descC,do=descO))

def lab(g):
    return ("UP10" if g>=10 else "UP_SOME" if g>=3 else "FLAT"
            if g>-3 else "DOWN_SOME" if g>-10 else "DOWN10")
for name,key,desc in (("CONTRACT-LEVEL","ec","dc"),("ORDER-LEVEL","eo","do")):
    sc = [c for c in out if c[key] is not None and c["gap"] is not None]
    if len(sc) < 8: print("\n  %s: only %d scorable" % (name,len(sc))); continue
    sc.sort(key=lambda c:-c[key])
    fl = [c for c in sc if c["flat"]]
    print("\n  %s EXPOSURE   scorable %d" % (name,len(sc)))
    print("    medians  FLAT %.4f   gapped<10%% %.4f   max %.4f" % (
        st.median([c[key] for c in fl]) if fl else float("nan"),
        st.median([c[key] for c in sc if not c["flat"]]),
        max(c[key] for c in sc)))
    print("    %-9s%6s%9s%9s   %-30s%9s%10s" % (
        "coverage","fires","mean mv","vs rest","UP10/UP_S/FLAT/DN_S/DN10","dir hit","FLAT vs ch"))
    for cov in (0.10,0.20,0.30,0.40):
        k2 = max(1,int(round(cov*len(sc)))); f = sc[:k2]; rest = sc[k2:]
        cnt = defaultdict(int)
        for c in f: cnt[lab(c["gap"])] += 1
        dh = 100*(cnt["UP10"]+cnt["UP_SOME"])/len(f)
        nf = sum(1 for c in f if c["flat"]); exp = len(fl)*k2/len(sc)
        print("    %-9s%6d%8.2f%%%8.2f%%   %-30s%8.0f%%%6d/%.1f" % (
            "%.0f%%"%(100*cov), len(f), st.mean([c["gap"] for c in f]),
            st.mean([c["gap"] for c in f])-st.mean([c["gap"] for c in rest]) if rest else float("nan"),
            "  ".join(str(cnt[k]) for k in ("UP10","UP_SOME","FLAT","DOWN_SOME","DOWN10")),
            dh, nf, exp))
    print("    top 6:")
    for c in sc[:6]:
        print("      %-6s %s %+6.1f%% %-10s %.4f  %s" % (
            c["sym"],c["anchor"],c["gap"],lab(c["gap"]),c[key],c[desc]))
