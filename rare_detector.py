"""A RARE, STRICT DETECTOR — not a feature ranked across the population.

The user, 2026-11-08: "And we are back averaging again... Subtle sppors that's
what we need" / "It should not be very easy to detect spoors. that's what I
mean"

Both corrections land on the same error. A population-wide AUC asks "does this
number differ on average between arms", which DILUTES a handful of real
signatures across hundreds of ordinary cases. If spoors are rare, the instrument
must be rare too: a conjunction that fires on a small minority of cases, scored
on PRECISION of its fires, with the arm baseline printed beside it.

This is the structural requirement every past candidate failed. The frozen combo
had a leg firing on 83% of cases and could not discriminate
(frozen-combo-failed). The escalating-volume trace fired on 9% and was the only
thing that ever looked real (escalating-volume-trace).

THE CONJUNCTION, per CONTRACT (never a case average), on PRE rows:
  a  the contract holds a real share of the case's own OI build
  b  the build is CONCENTRATED in it, not spread across the chain
  c  the ask share ON ITS BUILD SESSIONS is extreme - someone paid up
  d  its clip size is large for that contract's own history
A case fires if ANY ONE contract satisfies all four. No averaging anywhere.

ARMS: the balanced high-IV UP vs DOWN pair (updown_gate.py - every observable's
CI straddles zero). Thresholds set on TRAIN for a ~10% FIRE RATE, calibrated on
COVERAGE ONLY, which is label-free. Then the 2026 holdout is scored.

HOLDOUT USE: this is the THIRD thing scored on the 2026 holdout today
(direction 0.497, concentration 0.481). Multiplicity is therefore real and the
holdout is no longer clean; stated rather than hidden.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, math, pathlib, random, statistics as st, sys
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
SP=pathlib.Path(SPOOR_SCRATCH)
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
CON=defaultdict(lambda: defaultdict(lambda: {"oi":{},"ask":defaultdict(float),
                                             "bid":defaultdict(float),"cnt":[],
                                             "prem":0.0,"money":[]}))
META={}
rd=csv.DictReader(open(H/"panel_sched.csv")); n=0
for r in rd:
    n+=1
    if r.get("half")!="PRE": continue
    if r["grp"] not in ("EARN_GAP_UP","EARN_GAP_DOWN"): continue
    k=(r["sym"],r["anchor"]); META[k]=(r["grp"],f(r["gap"]))
    d=CON[k][(r["contract"],r["side"])]
    dt_=r["date"]
    oi=f(r.get("open_interest"))
    if oi and oi>0: d["oi"][dt_]=oi
    d["ask"][dt_]+=f(r.get("ask_volume"),0.0) or 0.0
    d["bid"][dt_]+=f(r.get("bid_volume"),0.0) or 0.0
    ct=f(r.get("count"),0.0) or 0.0
    if ct>0: d["cnt"].append(ct)
    vol=f(r.get("volume"),0.0) or 0.0; cl=f(r.get("close"),0.0) or 0.0
    d["prem"]+=vol*cl*100.0
    m=f(r.get("moneyness"))
    if m is not None: d["money"].append(m)
print("  %d rows; %d gap cases" % (n,len(CON)), flush=True)
IVG={}
for r in json.load(open(SP/"updown_cases.json")): IVG[(r["sym"],r["anchor"])]=r["iv"]
thr=sorted(IVG.values())[len(IVG)//2]
CASES=[k for k in CON if IVG.get(k) is not None and IVG[k]>=thr]
print("  %d cases behind the high-IV gate" % len(CASES), flush=True)

def contract_builds(k):
    out=[]
    for ck,d in CON[k].items():
        if len(d["oi"])<2: continue
        ds=sorted(d["oi"])
        b=d["oi"][ds[-1]]-d["oi"][ds[0]]
        if b<=0: continue
        # ask share ON THE SESSIONS WHERE OI ROSE
        rose=[]
        for i in range(1,len(ds)):
            if d["oi"][ds[i]]>d["oi"][ds[i-1]]: rose.append(ds[i-1])
        a=sum(d["ask"][x] for x in rose); bd=sum(d["bid"][x] for x in rose)
        ash=a/(a+bd) if (a+bd)>0 else None
        clip=max(d["cnt"]) if d["cnt"] else 0.0
        base=st.median(d["cnt"]) if len(d["cnt"])>=3 else None
        out.append(dict(ck=ck,build=b,ash=ash,clip=clip,
                        clipx=(clip/base) if base and base>0 else None,
                        prem=d["prem"],
                        money=st.median(d["money"]) if d["money"] else None))
    return out
PRE={k:contract_builds(k) for k in CASES}

def fires(k,SHARE,ASH,CLIPX):
    cs=PRE[k]
    tot=sum(c["build"] for c in cs)
    if tot<=0: return None
    for c in cs:
        if c["build"]/tot < SHARE: continue          # b CONCENTRATED
        if c["ash"] is None or c["ash"] < ASH: continue   # c PAID UP
        if c["clipx"] is None or c["clipx"] < CLIPX: continue  # d BIG CLIP for itself
        return c
    return None
TR=[k for k in CASES if k[1][:4]<"2026"]; HO=[k for k in CASES if k[1][:4]>="2026"]
def base(S): 
    u=sum(1 for k in S if META[k][0]=="EARN_GAP_UP"); return u,len(S)
bu,bn=base(TR); hu,hn=base(HO)
print("  TRAIN %d cases, %d UP (%.0f%% baseline)   HOLDOUT %d cases, %d UP (%.0f%%)"
      % (bn,bu,100*bu/bn,hn,hu,100*hu/hn), flush=True)
print()
print("  CALIBRATING ON COVERAGE ONLY (label-free): aiming for a ~10%% fire rate")
print("  %-28s%8s%10s%12s%12s" % ("thresholds","fires","fire rate","UP of fires","TRAIN base"))
grid=[]
for SHARE in (0.30,0.50,0.70):
    for ASH in (0.55,0.60,0.65):
        for CLIPX in (2.0,3.0,5.0):
            fs=[k for k in TR if fires(k,SHARE,ASH,CLIPX)]
            if not fs: continue
            u=sum(1 for k in fs if META[k][0]=="EARN_GAP_UP")
            grid.append((SHARE,ASH,CLIPX,len(fs),u))
            print("  share>=%.2f ask>=%.2f clip>=%.1fx%8d%9.0f%%%11.0f%%%11.0f%%"
                  % (SHARE,ASH,CLIPX,len(fs),100*len(fs)/bn,100*u/len(fs),100*bu/bn))
# choose the setting whose FIRE RATE is closest to 10%, never by precision
if grid:
    pick=min(grid,key=lambda g:abs(g[3]/bn-0.10))
    SHARE,ASH,CLIPX,nf,nu=pick
    print()
    print("  CHOSEN BY COVERAGE (|fire rate - 10%%| minimised, outcome not consulted):")
    print("    share>=%.2f  ask>=%.2f  clip>=%.1fx   -> %d fires (%.0f%%) on TRAIN"
          % (SHARE,ASH,CLIPX,nf,100*nf/bn))
    print("    TRAIN precision %.0f%% vs baseline %.0f%%" % (100*nu/nf,100*bu/bn))
    hf=[k for k in HO if fires(k,SHARE,ASH,CLIPX)]
    print()
    print("  SCORING THE 2026 HOLDOUT")
    if not hf: print("    no fires on the holdout")
    else:
        hup=sum(1 for k in hf if META[k][0]=="EARN_GAP_UP")
        print("    fires %d of %d (%.0f%%)   precision %.0f%%   baseline %.0f%%   lift %.2fx"
              % (len(hf),hn,100*len(hf)/hn,100*hup/len(hf),100*hu/hn,(hup/len(hf))/(hu/hn)))
        rnd=random.Random(77); z=[]
        labs=[1 if META[k][0]=="EARN_GAP_UP" else 0 for k in HO]
        for _ in range(20000):
            s=rnd.sample(labs,len(hf)); z.append(sum(s)/len(s))
        z.sort()
        p=(sum(1 for x in z if x>=hup/len(hf))+1)/(len(z)+1)
        print("    random %d-case draws from the holdout: median %.0f%%  95th %.0f%%  -> p = %.3f"
              % (len(hf),100*st.median(z),100*z[int(.95*len(z))],p))
        print("\n    THE FIRING CASES:")
        for k in sorted(hf,key=lambda k:-abs(META[k][1] or 0)):
            c=fires(k,SHARE,ASH,CLIPX)
            print("      %-6s %s  gap %+7.1f%%  %-22s build %6.0f  ask %.2f  clip %.0fx  mny %.2f"
                  % (k[0],k[1],META[k][1],c["ck"][0][:22],c["build"],c["ash"],
                     c["clipx"] or 0,c["money"] or 0))
