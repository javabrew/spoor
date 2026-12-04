"""TWO SELECTORS ORTHOGONAL TO SIZE. Ceiling test with a permuted baseline.

Size preferentially selects institutional protection, which is the contrarian
component - so every size-based filter anti-selects for what we want. These two
are deliberately independent of how big the trade is:

  URGENCY    what fraction of the case's put-buy volume printed at EXACTLY
             100% ask, and how concentrated in time it was. An informed buyer
             who knows the date lifts everything now; a hedging programme works
             the order patiently across bars.

  REACH      strike distance expressed in IMPLIED MOVES, not dollars or percent:
             (spot - strike) / (spot * iv * sqrt(dte/365))
             An informed buyer knows the size of the coming move and buys inside
             it. A hedger buys a fixed percentage out of the money regardless.

Both are scale-free. Neither rises with trade size.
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
px = json.loads((H / "broad_daily.json").read_text())
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
def ed(s):
    import datetime as dt
    return dt.date.fromisoformat(s) if "-" in s else dt.date(2000+int(s[:2]),int(s[2:4]),int(s[4:6]))

R = defaultdict(list); gap = {}
for r in csv.DictReader(open(H / "panel_parts.csv")):
    if r["date"] >= r["anchor"] or r["side"] != "P": continue
    k = (r["sym"], r["anchor"]); gap[k] = f(r["gap"]); R[k].append(r)
rows = []
for k, rs in R.items():
    sym = k[0]; sp = px.get(sym) or {}
    buys = []
    for x in rs:
        v=f(x["volume"]); a=f(x["ask_volume"]); b=f(x["bid_volume"]); c=f(x["close"])
        if v<=0 or c<=0 or a+b<=0: continue
        ask=a/(a+b)
        if ask<0.75: continue
        S=sp.get(x["date"])
        iv=f(x["iv"])
        try: dte=max((ed(x["expiry"])-ed(x["date"])).days,1)
        except Exception: dte=None
        reach=None
        if S and iv>0.03 and dte:
            im=S*iv*math.sqrt(dte/365.0)
            if im>0: reach=(S-f(x["strike"]))/im
        buys.append(dict(v=v,prem=v*c*100,ask=ask,ts=x["ts"],reach=reach))
    if len(buys)<10: continue
    tot=sum(x["v"] for x in buys)
    pure=sum(x["v"] for x in buys if x["ask"]>=0.999)/tot
    nts=len({x["ts"] for x in buys})
    topts=defaultdict(float)
    for x in buys: topts[x["ts"]]+=x["v"]
    burst=max(topts.values())/tot
    rr=[x["reach"] for x in buys if x["reach"] is not None]
    wr=[x["reach"] for x in buys if x["reach"] is not None]
    wts=[x["prem"] for x in buys if x["reach"] is not None]
    reach_w=(sum(a*b for a,b in zip(wr,wts))/sum(wts)) if wts and sum(wts)>0 else None
    rows.append(dict(case=k, down=(gap[k]<=-10),
        pure=pure, burst=burst, nts=nts,
        reach=st.median(rr) if rr else None,
        reach_w=reach_w,
        reach_min=min(rr) if rr else None))
rows=[r for r in rows if r["reach"] is not None and r["reach_w"] is not None]
K=["pure","burst","nts","reach","reach_w","reach_min"]
nd=sum(r["down"] for r in rows)
print("  %d cases with >=10 put-buy bars and usable IV   %d DOWN / %d UP\n"
      % (len(rows),nd,len(rows)-nd))
def auc(v,l):
    p=[x for x,y in zip(v,l) if y]; q=[x for x,y in zip(v,l) if not y]
    if not p or not q: return None
    return sum((1.0 if a>b else 0.5 if a==b else 0.0) for a in p for b in q)/(len(p)*len(q))
lab=[r["down"] for r in rows]
print("  SINGLE FEATURE AUC (in-sample)")
for k in K:
    v=[r[k] for r in rows]
    print("    %-12s%8.3f   median DOWN %8.2f   median UP %8.2f"
          % (k,auc(v,lab),
             st.median([r[k] for r in rows if r["down"]]),
             st.median([r[k] for r in rows if not r["down"]])))
def fit(lb):
    sg={k:0 for k in K}; cur=0.5
    for _ in range(3):
        for k in K:
            for s in (-1,0,1):
                t=dict(sg); t[k]=s
                a=auc([sum(t[j]*r[j] for j in K) for r in rows],lb)
                if a and abs(a-0.5)>abs(cur-0.5): cur=a; sg=t
    return cur,sg
real,sgn=fit(lab)
rnd=random.Random(11); perm=[]
lb=list(lab)
for _ in range(400):
    rnd.shuffle(lb); perm.append(abs(fit(lb)[0]-0.5))
perm.sort()
print("\n  CEILING fitted freely          AUC %.3f  (|AUC-0.5| %.3f)  weights %s"
      % (real,abs(real-0.5),{k:v for k,v in sgn.items() if v}))
print("  PERMUTED, same freedom         median %.3f  90th %.3f  95th %.3f"
      % (0.5+perm[200],0.5+perm[360],0.5+perm[380]))
print("  p = %.3f" % ((sum(1 for x in perm if x>=abs(real-0.5))+1)/(len(perm)+1)))

print("\n\n  ======== CROSS-VALIDATION (no time split available on this panel) ========")
print("  the panel is Aug-Oct 2026 only, so a sealed time holdout is impossible.")
print("  5-fold CV: fit the weights on 4 folds, score the 5th, never on itself.\n")
rnd2=random.Random(99)
idx=list(range(len(rows))); rnd2.shuffle(idx)
folds=[idx[i::5] for i in range(5)]
def fit_on(sub, lb):
    sg={k:0 for k in K}; cur=0.5
    for _ in range(3):
        for k in K:
            for s in (-1,0,1):
                t=dict(sg); t[k]=s
                a=auc([sum(t[j]*rows[i][j] for j in K) for i in sub],[lb[i] for i in sub])
                if a and abs(a-0.5)>abs(cur-0.5): cur=a; sg=t
    return sg
def cv(lb):
    sc=[]; ls=[]
    for fo in folds:
        tr=[i for i in idx if i not in fo]
        sg=fit_on(tr,lb)
        for i in fo:
            sc.append(sum(sg[j]*rows[i][j] for j in K)); ls.append(lb[i])
    return auc(sc,ls)
real_cv=cv(lab)
pc=[]
lb=list(lab)
for _ in range(200):
    rnd2.shuffle(lb); pc.append(abs(cv(lb)-0.5))
pc.sort()
print("  OUT-OF-FOLD AUC            %.3f" % real_cv)
print("  permuted out-of-fold       median %.3f   90th %.3f   95th %.3f"
      % (0.5+pc[100],0.5+pc[180],0.5+pc[190]))
print("  p = %.3f" % ((sum(1 for x in pc if x>=abs(real_cv-0.5))+1)/(len(pc)+1)))
print("\n  and REACH ALONE, no fitting at all (no weights to overfit)")
ra=auc([r["reach_w"] for r in rows],lab)
bs=[]
for _ in range(3000):
    s=[rows[rnd2.randrange(len(rows))] for _ in rows]
    a=auc([r["reach_w"] for r in s],[r["down"] for r in s])
    if a: bs.append(a)
bs.sort()
print("    reach_w AUC %.3f   95%% CI [%.3f, %.3f]" % (ra,bs[75],bs[2924]))

print("\n\n  ======== IS reach_w REAL, OR THE BEST OF SIX? ========")
rnd3=random.Random(2026)
obs=max(abs(auc([r[k] for r in rows],lab)-0.5) for k in K)
bestk=max(K,key=lambda k: abs(auc([r[k] for r in rows],lab)-0.5))
lb=list(lab); perm=[]
for _ in range(4000):
    rnd3.shuffle(lb)
    perm.append(max(abs(auc([r[k] for r in rows],lb)-0.5) for k in K))
perm.sort()
print("  best single feature: %s   |AUC-0.5| = %.3f  (AUC %.3f)"
      % (bestk,obs,auc([r[bestk] for r in rows],lab)))
print("  SHUFFLED, best of the same six:")
print("    median %.3f   90th %.3f   95th %.3f   99th %.3f"
      % (perm[2000],perm[3600],perm[3800],perm[3960]))
print("  max-statistic p = %.4f" % ((sum(1 for x in perm if x>=obs)+1)/(len(perm)+1)))
print("\n  WHAT IT SAYS, in plain terms")
dn=[r["reach_w"] for r in rows if r["down"]]; up=[r["reach_w"] for r in rows if not r["down"]]
print("    premium-weighted strike distance, in IMPLIED MOVES from spot")
print("      before a DOWN gap   median %.2f   25th %.2f   75th %.2f" % (st.median(dn),sorted(dn)[len(dn)//4],sorted(dn)[3*len(dn)//4]))
print("      before an UP gap    median %.2f   25th %.2f   75th %.2f" % (st.median(up),sorted(up)[len(up)//4],sorted(up)[3*len(up)//4]))
print("\n    as a one-sided rule, by threshold")
print("    %-22s%10s%10s%10s" % ("reach_w below","DOWN","UP","P(down)"))
for t in (0.0,0.10,0.20,0.30,0.40):
    d=sum(1 for r in rows if r["down"] and r["reach_w"]<t)
    u=sum(1 for r in rows if not r["down"] and r["reach_w"]<t)
    if d+u<6: continue
    print("    %-22s%10d%10d%9.0f%%" % ("%.2f"%t,d,u,100*d/(d+u)))
print("    %-22s%10d%10d%9.0f%%" % ("(all cases)",len(dn),len(up),100*len(dn)/len(rows)))
