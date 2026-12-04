"""R16 two-gate selector, rehearsed on the 15.

GATE 1 EVENT (direction-blind, case level)
   dV        case option premium in the last 2 spans / the first 2 spans
   readable  total case premium and order count - an absolute CASE floor
GATE 2 DIRECTION (order level)
   the best outright CALL order, ranked on size-vs-case-median, cheapness,
   opening (dOI), survival, one-actor share
   plus CHAIN dOI: net call OI build vs net put OI build over the span

Thresholds are WITHIN-BATCH PERCENTILE RANKS, not invented cutoffs - that is
what rejected HAS at 4.3% against a 4.0% bar. Coverage is an explicit choice.

NOTE: the 15 contain NO FLAT cases, so gate 1 cannot be tested here. It should
fire on nearly all of them. That is the point.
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
COVER = float(sys.argv[1]) if len(sys.argv) > 1 else 0.33

rows = defaultdict(list); gap = {}
for r in csv.DictReader(open(H/"ticks_set.csv")):
    k = (r["sym"], r["anchor"]); gap[k] = float(r["gap"])
    for f in ("size","prem","strike","price"): r[f] = float(r[f])
    r["S"] = float(r["spot_at_trade"]) if r["spot_at_trade"] else 0.0
    rows[k].append(r)
OI = defaultdict(dict); VOL = defaultdict(dict)
for r in csv.DictReader(open(H/"oi15.csv")):
    key = (r["sym"], r["expiry"][:10], float(r["strike"]), r["side"])
    if r["open_interest"]: OI[key][r["date"]] = float(r["open_interest"])
    if r["volume"]: VOL[key][r["date"]] = float(r["volume"])
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 else e
def d2(d):  return "%s-%s-%s" % (d[:4],d[4:6],d[6:8])

cases = []
for k, rs in rows.items():
    sym, anch = k
    ds = sorted({r["date"] for r in rs})
    early, late = ds[:2], ds[-2:]
    pe = sum(r["prem"] for r in rs if r["date"] in early) or 1.0
    pl = sum(r["prem"] for r in rs if r["date"] in late)
    O = defaultdict(list)
    for r in rs: O[(r["date"],r["ts"],r["expiry"],r["strike"],r["side"])].append(r)
    orders=[]
    for ok,g in O.items():
        sz=sum(x["size"] for x in g)
        orders.append(dict(date=ok[0],ts=ok[1],expiry=ok[2],strike=ok[3],side=ok[4],size=sz,
            prints=len(g),venues=len({x["exch"] for x in g}),prem=sum(x["prem"] for x in g),S=g[0]["S"]))
    byts=defaultdict(list)
    for o in orders: byts[(o["date"],o["ts"])].append(o)
    pkg=set()
    for _,g in byts.items():
        for i in range(len(g)):
            for j in range(i+1,len(g)):
                a,b=g[i],g[j]
                if (a["expiry"],a["strike"],a["side"])==(b["expiry"],b["strike"],b["side"]): continue
                if min(a["size"],b["size"])/max(a["size"],b["size"])>=0.9: pkg.add(id(a)); pkg.add(id(b))
    med=st.median([o["size"] for o in orders]) or 1
    # chain dOI: net call build vs net put build over the span
    cb=pb=0.0
    for key,m in OI.items():
        if key[0]!=sym: continue
        dd=sorted(x for x in m if x <= anch)
        if len(dd)<2: continue
        d=m[dd[-1]]-m[dd[0]]
        if key[3]=="C": cb+=d
        else: pb+=d
    # best outright CALL
    best=None
    for o in sorted([o for o in orders if id(o) not in pkg and o["side"]=="C"],
                    key=lambda o:-o["size"]):
        key=(sym,iso(o["expiry"]),o["strike"],"C")
        oim,vm=OI.get(key) or {},VOL.get(key) or {}
        td=d2(o["date"]); cur=oim.get(td)
        nxt=next((oim[x] for x in sorted(oim) if x>td),None)
        opened = None if (cur is None or nxt is None) else (nxt-cur)/o["size"]
        pre=[oim[x] for x in sorted(oim) if x<=anch]
        at=next((oim[x] for x in sorted(oim) if x>=anch),None)
        surv = (at/max(pre)) if (pre and at and max(pre)>0) else None
        day=vm.get(td); share=(o["size"]/day) if day else None
        ppc=(o["prem"]/o["size"]/100) if o["size"] else 0
        cheap=(100*ppc/o["S"]) if o["S"] else 99
        if opened is not None and opened <= 0: continue     # a CLOSE disqualifies
        best=dict(o=o,xmed=o["size"]/med,cheap=cheap,opened=opened,surv=surv,share=share)
        break
    cases.append(dict(sym=sym,anch=anch,dv=pl/pe,prem=sum(o["prem"] for o in orders),
        norders=len(orders),med=med,cb=cb,pb=pb,best=best))

def rank(vals, rev=False):
    """PERCENTILE RANK, 1.0 = best. rev=True means HIGHER raw value is better.
    The first version sorted descending and returned index+1/len, so the BEST
    value got the LOWEST score while the caller selected the HIGHEST - the model
    picked the worst cases by construction. Caught because HAS, obviously the
    strongest case, ranked last."""
    srt=sorted(vals)
    out={}
    for v in set(vals):
        below=sum(1 for x in srt if x <= v)/len(srt)
        out[v]= below if rev else (1.0-below+1.0/len(srt))
    return out

# GATE 1 ranks
dvr=rank([c["dv"] for c in cases], rev=True)
pr =rank([c["prem"] for c in cases], rev=True)
for c in cases: c["g1"]=(dvr[c["dv"]]+pr[c["prem"]])/2
# GATE 2 ranks, only for cases with a surviving call candidate
cand=[c for c in cases if c["best"]]
if cand:
    xr=rank([c["best"]["xmed"] for c in cand], rev=True)
    cr=rank([c["best"]["cheap"] for c in cand])            # cheaper is better
    sr=rank([(c["best"]["share"] or 0) for c in cand], rev=True)
    dr=rank([(c["cb"]-c["pb"]) for c in cand], rev=True)
    for c in cand:
        c["g2"]=(xr[c["best"]["xmed"]]+cr[c["best"]["cheap"]]
                 +sr[c["best"]["share"] or 0]+dr[c["cb"]-c["pb"]])/4
for c in cases: c.setdefault("g2",0.0)
for c in cases: c["score"]=(c["g1"]+c["g2"])/2 if c["best"] else 0.0

n=len(cases); nfire=max(1,int(round(COVER*n)))
ranked=sorted(cases,key=lambda c:-c["score"])
fire={(c["sym"],c["anch"]) for c in ranked[:nfire] if c["score"]>0}
print("  R16 TWO-GATE, rehearsed on %d cases. coverage target %.0f%% -> %d fires" % (n,100*COVER,len(fire)))
print("  (the 15 have NO FLAT cases, so gate 1 cannot discriminate here)")
print()
print("  %-6s%-12s%7s%9s%8s%7s%8s%8s%8s   %s" % (
    "sym","anchor","dV","prem$k","orders","g1","g2","score","call","best call order"))
for c in ranked:
    b=c["best"]
    d=("%s %.0fx %s%.0f cheap %.1f%%" % (b["o"]["date"][4:],b["xmed"],b["o"]["side"],
        b["o"]["strike"],b["cheap"])) if b else "no surviving call candidate"
    print("  %-6s%-12s%7.1f%9.0f%8d%7.2f%8.2f%8.2f%8s   %s" % (
        c["sym"],c["anch"],c["dv"],c["prem"]/1000,c["norders"],c["g1"],c["g2"],c["score"],
        "UP10" if (c["sym"],c["anch"]) in fire else "-",d))
nb=sum(1 for k in gap if gap[k]>=10)
print()
print("  UP10 base rate in this sample: %d/%d = %.0f%%  (population 11.3%%)" % (nb,len(gap),100*nb/len(gap)))
if fire:
    hit=sum(1 for k in fire if gap[k]>=10)
    prec=hit/len(fire); base=nb/len(gap)
    print("  precision on fires: %d/%d = %.0f%%     LIFT = %.2fx" % (hit,len(fire),100*prec,prec/base))
    print("  implied live precision at an 11.3%% base: %.1f%%" % (100*prec/base*0.113))
    print()
    for k in sorted(fire,key=lambda k:-gap[k]):
        print("    %-6s %s  %+.1f%%  %s" % (k[0],k[1],gap[k],"HIT" if gap[k]>=10 else "miss"))
