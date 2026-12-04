"""Can PRE-ANCHOR tick features separate cases where the position was closed
into the gap from cases where it was left standing?

LABEL (hindsight, allowed): open interest on the suspect contract fell >=15%
within 6 days of the anchor. 14 of 143.
FEATURES (no hindsight): everything computable from the tape BEFORE the anchor.

Harness carries a PLANTED POSITIVE (the label itself, lightly noised) and a
PLANTED NULL (random). A run whose plant fails is void.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, glob, collections, random, math
import statistics as st

H=_os.path.join(SPOOR_HOME, "")
P=[p for p in json.load(open(H+"suspects_labelled.json")) if p["label"]]

# ---- raw prints, keyed by (sym, anchor) ----
T=collections.defaultdict(list)
for fn in glob.glob(H+"*_ticks_clean.csv"):
    for r in csv.DictReader(open(fn)):
        T[(r["sym"],r["anchor"])].append(r)
print("  tape loaded: %d cases, %d prints"%(len(T),sum(len(v) for v in T.values())))

def secs(ts):
    try:
        h=int(ts[11:13]); m=int(ts[14:16]); s=int(ts[17:19]); return h*3600+m*60+s
    except Exception: return None

def feats(p):
    prints=T.get((p["sym"],p["anchor"]),[])
    if not prints: return None
    # the suspect contract's own prints, pre-anchor only
    k=[r for r in prints if r["side"]=="C"
       and abs(float(r["strike"])-p["strike"])<1e-6
       and r["expiry"]==p["expiry"].replace("-","")
       and r["date"]<p["anchor"].replace("-","")]
    allpre=[r for r in prints if r["date"]<p["anchor"].replace("-","")]
    if not k or not allpre: return None
    sizes=[float(r["size"]) for r in k]
    tss=[secs(r["ts"]) for r in k if secs(r["ts"]) is not None]
    exch=collections.Counter(r["exch"] for r in k)
    cond=collections.Counter((r["cond"] or "blank") for r in k)
    # the single busiest second for this contract = the "order"
    bysec=collections.Counter()
    for r in k:
        s=secs(r["ts"])
        if s is not None: bysec[(r["date"],s)]+=float(r["size"])
    peak=max(bysec.values()) if bysec else 0
    peakkey=max(bysec,key=bysec.get) if bysec else None
    peakprints=[r for r in k if peakkey and r["date"]==peakkey[0] and secs(r["ts"])==peakkey[1]]
    szc=collections.Counter(sizes)
    return dict(
        n_prints=len(k),
        n_exch=len(exch),
        exch_conc=max(exch.values())/len(k),
        med_size=st.median(sizes),
        max_size=max(sizes),
        size_cv=(st.pstdev(sizes)/st.mean(sizes)) if len(sizes)>1 and st.mean(sizes) else 0.0,
        repeat_clip=max(szc.values()),
        repeat_frac=max(szc.values())/len(sizes),
        span_sec=(max(tss)-min(tss)) if len(tss)>1 else 0,
        tod_first=(min(tss)-13*3600-30*60)/60.0 if tss else 0,
        tod_peak=((peakkey[1]-13*3600-30*60)/60.0) if peakkey else 0,
        peak_lots=peak,
        peak_venues=len({r["exch"] for r in peakprints}),
        peak_share=peak/sum(sizes) if sum(sizes) else 0,
        blank_frac=cond.get("blank",0)/len(k),
        contract_share=sum(float(r["prem"]) for r in k)/max(1.0,sum(float(r["prem"]) for r in allpre)),
        n_strikes=len({(r["strike"],r["expiry"]) for r in allpre}),
        case_prints=len(allpre),
        sess_spread=len({r["date"] for r in k}),
    )

rows=[]
for p in P:
    f=feats(p)
    if not f: continue
    f.update(sym=p["sym"],anchor=p["anchor"],label=1 if p["label"]=="CLOSED" else 0,
             prem=p["prem"],lots=p["lots"],otm=p["otm"],dte=p["dte"],T=p["T"],
             ven=p["ven"],sweep=1 if p["is_sweep"] in ("True","1") else 0,
             lean=float(p["lean"]) if p["lean"] not in ("",None) else None,
             share=p["share"],orphan=p["orphan"],scheduled=p["scheduled"])
    rows.append(f)
print("  cases with usable tape features: %d (CLOSED %d)"%(len(rows),sum(r["label"] for r in rows)))
json.dump(rows,open(H+"sep_rows.json","w"))

def auc(vals,labs):
    pair=sorted(zip(vals,labs))
    pos=sum(labs); neg=len(labs)-pos
    if pos==0 or neg==0: return 0.5
    r=0; i=0; rank=1; tot=0.0
    # average ranks for ties
    vals_sorted=[v for v,_ in pair]
    ranks={}
    i=0
    while i<len(pair):
        j=i
        while j+1<len(pair) and pair[j+1][0]==pair[i][0]: j+=1
        avg=(i+j)/2.0+1
        for q in range(i,j+1): ranks[q]=avg
        i=j+1
    s=sum(ranks[q] for q,(v,l) in enumerate(pair) if l==1)
    return (s-pos*(pos+1)/2.0)/(pos*neg)

NUM=[k for k in rows[0] if isinstance(rows[0][k],(int,float)) and k not in ("label",)]
random.seed(7)
# plants
for r in rows:
    r["_PLANT_POS"]=r["label"]+random.gauss(0,0.45)
    r["_PLANT_NULL"]=random.random()
NUM+=["_PLANT_POS","_PLANT_NULL"]
labs=[r["label"] for r in rows]
res=[]
for k in NUM:
    v=[r[k] if r[k] is not None else 0.0 for r in rows]
    a=auc(v,labs); res.append((abs(a-0.5),a,k))
res.sort(reverse=True)
print("\n  %-18s %6s"%("feature","AUC"))
for d,a,k in res: print("  %-18s %6.3f%s"%(k,a," <-- PLANT" if k.startswith("_PLANT") else ""))
# max-stat permutation over the real features only
real=[k for k in NUM if not k.startswith("_PLANT")]
obs=max(abs(auc([r[k] if r[k] is not None else 0.0 for r in rows],labs)-0.5) for k in real)
cnt=0; NP=2000
for _ in range(NP):
    sh=labs[:]; random.shuffle(sh)
    m=max(abs(auc([r[k] if r[k] is not None else 0.0 for r in rows],sh)-0.5) for k in real)
    if m>=obs: cnt+=1
print("\n  best real |AUC-0.5| = %.3f over %d features"%(obs,len(real)))
print("  max-stat permutation p = %.4f  (%d of %d shuffles beat it)"%((cnt+1)/(NP+1),cnt,NP))
