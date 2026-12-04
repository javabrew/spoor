"""UP10 vs FLAT on the 114-case playground, every feature against its own
PERMUTED ceiling.

WHY A PERMUTED CEILING. With ~20 UP10 and ~48 FLAT, a freely chosen feature
reaches a high AUC on noise alone. The bar is never 0.5 - it is what the same
feature reaches when the LABELS ARE SHUFFLED. Past work put that ceiling at
0.56-0.65 for samples this size, and a shuffled-label search hit 2.05 SE a
quarter of the time.

LABELS. UP10 (gap >= +10) vs FLAT (|gap| < 3) only. UP_SOME and DN_SOME are
dropped so the contrast is the one the selector is built for; they are counted
in the attrition table so nothing is silently discarded.

FEATURES, all per CASE (one stock, one event - never per contract):
  max_prem     largest single ORDER premium, calls only
  max_clip     largest order size / that strike's median daily volume
  expo         delta-adj new call OI as % of one day of stock $ volume
  size_oi      largest order size / that contract's prior OI  (>1 = provably opening)
  ask_share    share of large-order premium that printed AT_ASK
               computed ONLY over orders with a REAL quote; cases with none
               are UNKNOWN, never 0

TRAPS HANDLED: open_interest<=0 is missing not zero; OI(d) is the PRIOR OI
because OI lags a session; OI_BUILD > volume traded is impossible and dropped;
a missing quote is never a number.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, math, pathlib, random, statistics as st
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
TAPES = ["batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv","p3_ticks.csv","p4_ticks.csv"]
STOCKS = ["batch1_stock.csv","p1_stock.csv","p2_stock.csv","p3_stock.csv","p4_stock.csv"]
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 else e
def d2(d):  return "%s-%s-%s" % (d[:4],d[4:6],d[6:8]) if len(d)==8 else d

sealed = {(c["sym"],c["anchor"]): c for c in json.load(open(H/"PLAY148_sealed.json"))}

# SEGMENT-FIRST. Earnings dates are known weeks ahead, so a production scanner
# never faces a mixed population - it either excludes reporters or runs them as
# a separate book. Pooling the two tests a situation that does not exist, and
# the standing rule in GLOSSARY.md is: never pool segments.
#   UNSCHEDULED  UP10 18 / matched-ctrl 33 / FLAT 45  -> testable, and the product
#   EARNINGS     UP10  2 / matched-ctrl  1 / FLAT  3  -> not testable here, and
#                prior work already has it at AUC 0.506 (vs 0.661 unscheduled)
import datetime as _dt
_cal = json.loads((H/"data/earn_cal.json").read_text())
def _segment(sym, anchor, days=4):
    e = _cal.get(sym)
    if e is None: return "UNKNOWN"
    a = _dt.date.fromisoformat(anchor); best = None
    for d, _ts in e.get("ev", []):
        try: x = _dt.date.fromisoformat(d)
        except Exception: continue
        k = abs((a-x).days)
        if best is None or k < best: best = k
    if best is None: return "UNSCHEDULED"
    return "EARNINGS" if best <= days else "UNSCHEDULED"
_px = json.loads(open(H/"broad_daily.json").read())
def _dorm(sym, a):
    q = _px.get(sym) or {}
    ds = sorted(x for x in q if q.get(x))
    if a not in ds: return None, None
    i = ds.index(a)
    if i < 7: return None, None
    w17 = max((abs(100*(q[ds[j]]/q[ds[j-1]]-1)) for j in range(max(i-17,1),i)), default=None)
    w60 = max((abs(100*(q[ds[j]]/q[ds[j-1]]-1)) for j in range(max(i-60,1),i)), default=None)
    return w17, w60
OI, VOL = {}, {}
for r in csv.DictReader(open(H/"oi_exact.csv")):
    k = (r["sym"], r["expiry"][:10], f(r["strike"]), r["side"], r["date"])
    oi = f(r["open_interest"], -1)
    if oi > 0: OI[k] = oi
    if r["volume"]: VOL[k] = f(r["volume"])
SDV = defaultdict(dict)
for fn in STOCKS:
    try:
        for r in csv.DictReader(open(H/fn)):
            SDV[r["sym"]][r["date"]] = SDV[r["sym"]].get(r["date"],0.0)+f(r["price"])*f(r["size"])
    except FileNotFoundError: pass
QA = {}
try:
    for r in csv.DictReader(open(H/"IB_nbbo_perorder_oct26.csv")):
        if r.get("quote_src") == "REAL":
            QA[(r["sym"],r["date"],r["ts"],r["expiry"],r["strike"],r["side"])] = r["aggr"]
except FileNotFoundError: pass

orders = defaultdict(lambda: {"size":0.0,"prem":0.0,"spot":0.0})
for t in TAPES:
    try: rows = list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        k=(r["sym"],r["anchor"],r["date"],r["ts"],r["expiry"],f(r["strike"]),r["side"])
        o=orders[k]; o["size"]+=f(r["size"]); o["prem"]+=f(r["prem"])
        sp=f(r.get("spot_at_trade"))
        if sp>0: o["spot"]=sp          # spot AT THE TRADE, not the session close

per = defaultdict(lambda: dict(max_prem=0.0,max_clip=None,expo=None,size_oi=None,
                               ask_p=0.0,quoted_p=0.0))
for k,v in orders.items():
    sym,anch,date,ts,exp,strike,side = k
    c = per[(sym,anch)]
    if side != "C": continue
    c["max_prem"] = max(c["max_prem"], v["prem"])
    ck_day = (sym, iso(exp), strike, "C", d2(date))
    dv = VOL.get(ck_day)
    series = [VOL[(sym,iso(exp),strike,"C",d)] for (s2,e2,k2,r2,d) in VOL
              if (s2,e2,k2,r2)==(sym,iso(exp),strike,"C") and d!=d2(date)] if dv else []
    if series:
        base = st.median([x for x in series if x>0] or [0])
        if base>0: c["max_clip"] = max(c["max_clip"] or 0, v["size"]/base)
    prior = OI.get(ck_day)
    if prior and prior>0:
        c["size_oi"] = max(c["size_oi"] or 0, v["size"]/prior)
    if v["prem"] >= 25000:
        qk=(sym,date,ts,exp,("%g"%strike),side)
        a=QA.get(qk)
        if a:
            c["quoted_p"] += v["prem"]
            if a=="AT_ASK": c["ask_p"] += v["prem"]
    # EXPOSURE
    nxt = sorted(d for (s2,e2,k2,r2,d) in OI if (s2,e2,k2,r2)==(sym,iso(exp),strike,"C") and d>d2(date))
    if prior and nxt:
        build = OI[(sym,iso(exp),strike,"C",nxt[0])] - prior
        sdv = SDV.get(sym,{}).get(date)
        if build>0 and dv and build<=dv+0.5 and sdv:
            # EXPOSURE = new delta-adj call OI valued at SPOT, over one day of
            # stock $ volume. Using `strike` here instead of spot was a bug: it
            # rescales every case by its own moneyness. Spot must also be the
            # spot AT THE TRADE - this project has got that wrong five times.
            spot = v["spot"]
            if spot > 0:
                mny = strike/spot
                delta = 0.5 if mny <= 1 else max(0.05, 0.5*math.exp(-6*(mny-1)))
                c["expo"] = max(c["expo"] or 0, 100*(build*delta*100*spot)/sdv)

def lab(g):
    g=f(g)
    if g>=10: return "UP10"
    if g>=3: return "UP_SOME"
    if g>-3: return "FLAT"
    if g>-10: return "DN_SOME"
    return "DOWN10"
rows=[]
att=defaultdict(int)
for k,_c in sealed.items():
    c=_c
    l=lab(c.get("gap"))
    att[l]+=1
    if k not in per: att["no tape yet"]+=1; continue
    if l not in ("UP10","FLAT"): continue
    d=dict(per[k]); d["case"]=k; d["up"]=(l=="UP10")
    _w17,_w60=_dorm(k[0],k[1]); d["w17"]=_w17
    d["matched"]=bool(_c.get("ctrl_matched"))
    d["seg"]=_segment(k[0],k[1])
    d["ask_share"]=(d["ask_p"]/d["quoted_p"]) if d["quoted_p"]>0 else None
    rows.append(d)
# ---------------------------------------------------------------------------
# ARM COMPARABILITY MUST BE REPORTED FIRST, NEVER BURIED.
# The UP10 arm was drawn 2026-11-08 with the DORMANCY SCREEN REMOVED; the FLAT
# controls came from BATCH1, where it was APPLIED. The UP10 arm therefore has
# ~2.2x the pre-event volatility of its own controls, and 90% of it would have
# been rejected by the screen the controls passed. Premium, clip, exposure and
# OI all scale with volatility, so ANY of them will "separate" the arms for
# reasons that have nothing to do with informed trading. Past work saw a +29pt
# effect collapse to -2pt once matched on activity.
# Until controls are redrawn without the screen (or matched on w17/w60), every
# AUC below is an UPPER BOUND contaminated by volatility, not a clean result.
_arm = {"UP10": [], "FLAT": []}
for _k, _c in sealed.items():
    _l = lab(_c.get("gap"))
    if _l not in ("UP10","FLAT"): continue
    _a, _b = _dorm(_k[0], _k[1])
    if _a is not None: _arm[_l].append((_a, _b))
print("=" * 70)
print("  ARM COMPARABILITY - READ THIS BEFORE ANY AUC BELOW")
print("=" * 70)
print("  %-8s%5s%11s%11s%14s" % ("arm","n","med w17","med w60","% fail dorm"))
for _l in ("UP10","FLAT"):
    _v = _arm[_l]
    if not _v: continue
    _f = sum(1 for a,b in _v if a>=5 or b>=8)
    print("  %-8s%5d%11.2f%11.2f%13.0f%%"
          % (_l,len(_v),st.median(a for a,b in _v),st.median(b for a,b in _v),100*_f/len(_v)))
if _arm["UP10"] and _arm["FLAT"]:
    _r = st.median(a for a,b in _arm["UP10"]) / max(st.median(a for a,b in _arm["FLAT"]), 1e-9)
    print("\n  UP10 pre-event volatility is %.2fx the controls'." % _r)
    if _r > 1.3:
        print("  *** THE ARMS ARE NOT MATCHED. Features that scale with volatility")
        print("  *** (premium, clip, exposure, OI) will separate them for reasons")
        print("  *** unrelated to informed trading. Treat every AUC as an UPPER")
        print("  *** BOUND until controls are redrawn without the dormancy screen.")
print()

print("  SEALED COMPOSITION")
for l in ("UP10","UP_SOME","FLAT","DN_SOME","DOWN10"): print("    %-10s%5d"%(l,att[l]))
print("    %-10s%5d  (not collected)"%("no tape",att["no tape yet"]))
nu=sum(1 for r in rows if r["up"])
print("\n  SCORED CONTRAST: %d UP10 vs %d FLAT  (dropped UP_SOME/DN_SOME by design)"
      % (nu, len(rows)-nu))
if nu<5 or len(rows)-nu<5:
    print("  too few in one arm - stop"); raise SystemExit

def auc(v,l):
    p=[x for x,y in zip(v,l) if y]; q=[x for x,y in zip(v,l) if not y]
    if not p or not q: return None
    return sum((1.0 if a>b else 0.5 if a==b else 0.0) for a in p for b in q)/(len(p)*len(q))
rnd=random.Random(17)
print("\n  %-12s%6s%6s%9s%22s%12s" % ("feature","nUP","nFL","AUC","permuted ceiling","p"))
for key in ("max_prem","max_clip","expo","size_oi","ask_share"):
    sub=[r for r in rows if r.get(key) is not None]
    vu=sum(1 for r in sub if r["up"]); vf=len(sub)-vu
    if vu<4 or vf<4:
        print("  %-12s%6d%6d   n/a   (too thin to score)"%(key,vu,vf)); continue
    v=[r[key] for r in sub]; l=[r["up"] for r in sub]
    a=auc(v,l)
    perm=[]
    for _ in range(2000):
        rnd.shuffle(l); x=auc(v,l)
        if x is not None: perm.append(abs(x-0.5))
    perm.sort()
    p95=perm[int(.95*len(perm))]
    pv=(sum(1 for x in perm if x>=abs(a-0.5))+1)/(len(perm)+1)
    print("  %-12s%6d%6d%9.3f   median %.3f / 95th %.3f%9.3f"
          % (key,vu,vf,a,0.5+st.median(perm),0.5+p95,pv))
# ---------------------------------------------------------------------------
# THREE COMPARISONS, reported separately because they answer DIFFERENT
# questions. Conflating them is how this project has gone wrong before.
#
#   A  vs MATCHED controls   "is there information BEYOND volatility?"
#      same pre-event vol band as each UP10 case. The existence question.
#      Hardest arm - only ~11% of the universe looks like this.
#
#   B  vs QUIET controls     the original comparison. CONFOUNDED: quiet
#      controls cap at w17 5.0% while UP10 sits at a median of 8.6%, so any
#      volatility-scaling feature wins for structural reasons.
#
#   C  vs ALL controls       closest to production, where 54% of the scannable
#      universe is quiet, 36% mid, 11% volatile. NOT a random draw though -
#      every control here was selected for |gap|<3, so it still understates
#      the false-positive rate a live scanner would see.
#
# The GAP between A and B is the size of the confound. If a feature works in B
# and not in A it is a volatility meter - which can still pay, because volatile
# names carry ~5x the UP10 base rate (1.49% vs 0.29%), but it is not
# informed-trading detection and it is priced.
def _pass(label, sub, note):
    vu=sum(1 for r in sub if r["up"]); vf=len(sub)-vu
    print("\n" + "="*70)
    print("  %s  —  %d UP10 vs %d controls" % (label,vu,vf))
    print("  %s" % note)
    print("="*70)
    if vu<4 or vf<4:
        print("  too thin to score"); return
    wu=[r["w17"] for r in sub if r["up"] and r.get("w17")]
    wf=[r["w17"] for r in sub if not r["up"] and r.get("w17")]
    if wu and wf:
        print("  pre-event vol w17: UP10 med %.2f vs controls med %.2f = %.2fx"
              % (st.median(wu), st.median(wf), st.median(wu)/max(st.median(wf),1e-9)))
    print("  %-12s%6s%6s%9s%22s%10s" % ("feature","nUP","nCT","AUC","permuted ceiling","p"))
    for key in ("max_prem","max_clip","expo","size_oi","ask_share"):
        ss=[r for r in sub if r.get(key) is not None]
        a_u=sum(1 for r in ss if r["up"]); a_f=len(ss)-a_u
        if a_u<4 or a_f<4:
            print("  %-12s%6d%6d   n/a"%(key,a_u,a_f)); continue
        v=[r[key] for r in ss]; l=[r["up"] for r in ss]
        a=auc(v,l); perm=[]
        for _ in range(2000):
            rnd.shuffle(l); x=auc(v,l)
            if x is not None: perm.append(abs(x-0.5))
        perm.sort(); p95=perm[int(.95*len(perm))]
        pv=(sum(1 for x in perm if x>=abs(a-0.5))+1)/(len(perm)+1)
        flag=" ***" if abs(a-0.5)>p95 else ""
        print("  %-12s%6d%6d%9.3f   median %.3f / 95th %.3f%8.3f%s"
              % (key,a_u,a_f,a,0.5+st.median(perm),0.5+p95,pv,flag))

for _seg in ("UNSCHEDULED","EARNINGS"):
    _r = [r for r in rows if r.get("seg") == _seg]
    _u = [r for r in _r if r["up"]]
    print("\n\n" + "#"*70)
    print("#  SEGMENT: %s   (%d UP10, %d controls)" % (_seg, len(_u), len(_r)-len(_u)))
    if _seg == "EARNINGS":
        print("#  earnings is known in advance, so it is a SEPARATE book - never")
        print("#  pooled with unscheduled. Prior work: AUC 0.506 here vs 0.661")
        print("#  on unscheduled, so this cell has already come back empty.")
    else:
        print("#  the product: a scanner would exclude names about to report")
    print("#"*70)
    if len(_u) < 5:
        print("  only %d UP10 cases in this segment - NOT TESTABLE, needs its own draw" % len(_u))
        continue
    _pass("A) vs MATCHED controls", _u+[r for r in _r if not r["up"] and r.get("matched")],
          "existence: is there information beyond volatility?")
    _pass("B) vs QUIET controls", _u+[r for r in _r if not r["up"] and not r.get("matched")],
          "CONFOUNDED on volatility - kept only to size the confound")

# ---------------------------------------------------------------------------
# MATCHED PASS. Restrict BOTH arms to the volatile band where the UP10 arm
# actually lives (w17 >= 5), so pre-event volatility can no longer be the thing
# doing the separating. This costs sample but it is the only interpretable
# contrast available without redrawing controls. Report it beside the raw pass,
# never instead of it - the gap between them IS the confound's size.
mrows=[r for r in rows if r.get("w17") is not None and r["w17"]>=5]
mu=sum(1 for r in mrows if r["up"]); mf=len(mrows)-mu
print("\n" + "="*70)
print("  MATCHED PASS - both arms restricted to w17 >= 5%% (volatile band)")
print("="*70)
print("  %d UP10 vs %d FLAT" % (mu,mf))
if mu>=4 and mf>=4:
    mw_u=st.median(r["w17"] for r in mrows if r["up"])
    mw_f=st.median(r["w17"] for r in mrows if not r["up"])
    print("  median w17 now %.2f (UP10) vs %.2f (FLAT) -> ratio %.2fx" % (mw_u,mw_f,mw_u/max(mw_f,1e-9)))
    print("\n  %-12s%6s%6s%9s%22s%12s" % ("feature","nUP","nFL","AUC","permuted ceiling","p"))
    for key in ("max_prem","max_clip","expo","size_oi","ask_share"):
        sub=[r for r in mrows if r.get(key) is not None]
        vu=sum(1 for r in sub if r["up"]); vf=len(sub)-vu
        if vu<4 or vf<4:
            print("  %-12s%6d%6d   n/a   (too thin)"%(key,vu,vf)); continue
        v=[r[key] for r in sub]; l=[r["up"] for r in sub]
        a=auc(v,l); perm=[]
        for _ in range(2000):
            rnd.shuffle(l); x=auc(v,l)
            if x is not None: perm.append(abs(x-0.5))
        perm.sort(); p95=perm[int(.95*len(perm))]
        pv=(sum(1 for x in perm if x>=abs(a-0.5))+1)/(len(perm)+1)
        print("  %-12s%6d%6d%9.3f   median %.3f / 95th %.3f%9.3f"
              % (key,vu,vf,a,0.5+st.median(perm),0.5+p95,pv))
else:
    print("  too thin to score a matched contrast - needs controls drawn WITHOUT")
    print("  the dormancy screen (draw_arm.py already omits it)")

print("\n  AUC above 0.5 means the feature is HIGHER before UP10 moves.")
print("  A feature only counts if its AUC beats the 95th-percentile permuted")
print("  ceiling in the same row - not 0.5.")
