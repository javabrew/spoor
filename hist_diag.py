"""Is the 2024 null real, or did the $10,000 floor land on a different scale?

The rule fired on 20.6% of 2024 cases against 10.5% in-sample. If candle
dollars run systematically larger than the tape-derived dollars the floor was
calibrated on, the test ran a LOOSER rule than the one frozen - and a null from
a looser rule says nothing about the frozen one.

Two checks:
  1. the distribution of session call dollars, 2024 candles vs the in-sample tape
  2. the floor swept far enough to MATCH the in-sample 10.5% fire rate, and what
     precision looks like there. If precision stays flat as the floor rises, the
     scale is not the explanation.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, statistics as st
from collections import defaultdict, Counter
H=_os.path.join(SPOOR_HOME, "")
def seg(g): return ("UP10" if g>=10 else "UP_SOME" if g>=3 else "FLAT" if g>-3
                    else "DN_SOME" if g>-10 else "DOWN10")
cases=[x for x in json.load(open(H+"hist_cases_2024.json")) if 5<=x["cap_adj"]<=100]
eq=json.load(open(H+"data/equity_daily.json"))
def close(s,d):
    v=eq.get(s,{}).get(d)
    return (float(v[0]) if isinstance(v,list) else float(v)) if v is not None else None
C=defaultdict(lambda: defaultdict(dict)); META={}
for r in csv.DictReader(open(H+"hist_candles_2024.csv")):
    k=(r["sym"],r["anchor"]); c=r["contract"]
    try: vol,cl=float(r["volume"]),float(r["close"])
    except ValueError: continue
    C[k][c][r["date"]]=(vol,None if not r["open_interest"] else float(r["open_interest"]),cl)
    META[c]=(float(r["strike"]),r["side"])
# session dollars per (case, side, session)
D={}
for x in cases:
    k=(x["sym"],x["anchor"]); ch=C.get(k)
    if not ch: continue
    ks=sorted({META[c][0] for c in ch}); df=[b-a for a,b in zip(ks,ks[1:]) if b>a]
    if not df: continue
    step=st.median(df); pre=x["pre"]; dol=defaultdict(lambda: defaultdict(float)); act=set()
    for c,ser in ch.items():
        strike,side=META[c]
        for i,d in enumerate(pre):
            if d not in ser: continue
            vol,oi,cl=ser[d]
            sp=close(x["sym"],pre[i-1]) if i>0 else close(x["sym"],
                 sorted(z for z in eq.get(x["sym"],{}) if z<d)[-1])
            if sp is None or not (sp-step<=strike<=sp+3*step): continue
            if vol>0: act.add(d)
            nxt=[z for z in sorted(ser) if z>d]
            if oi is None or not nxt: continue
            o2=ser[nxt[0]][1]
            if o2 is None or o2-oi<=0: continue
            dol[side][d]+=vol*cl*100
    if len(act)>=4: D[k]=(x,dol)
print("  %d scorable cases" % len(D))
cd=sorted(v for _,dol in D.values() for v in dol["C"].values() if v>0)
print("  2024 CANDLE session call-dollar distribution (nonzero sessions, n=%d)" % len(cd))
print("     p25 $%s   median $%s   p75 $%s   p90 $%s"
      % tuple(f"{cd[int(q*len(cd))]:,.0f}" for q in (.25,.5,.75,.90)))
# in-sample comparison
import sys; sys.path.insert(0,SPOOR_SCRATCH)
import os
os.chdir(SPOOR_SCRATCH)
ns={}
exec(open("reweight.py").read().split("allk=list(cases)")[0],ns)
R=ns["R"]; f=ns["f"]; stp=ns["step"]
CS={(r["sym"],r["anchor"]):r for r in csv.DictReader(open(H+"playground_cases.csv"))}
SCH={c for c,r in CS.items() if r["scheduled"]=="yes"}
EQ=json.load(open(H+"broad_daily.json"))
def pc(s,d):
    ser=EQ.get(s)
    if not ser: return None
    ds=sorted(z for z in ser if z<d); return float(ser[ds[-1]]) if ds else None
t=defaultdict(lambda: defaultdict(float))
for r in R:
    c=(r["sym"],r["anchor"])
    if c not in SCH or r["is_anchor"]!="0" or (f(r["doi"]) or 0)<=0: continue
    sp,k,s2=pc(c[0],r["date"]),f(r["strike"]),stp.get(c)
    if sp is None or not (k and s2) or not (sp-s2<=k<=sp+3*s2): continue
    if r["side"]=="C": t[c][r["date"]]+=f(r["premium"]) or 0
tv=sorted(v for d in t.values() for v in d.values() if v>0)
print("  IN-SAMPLE TAPE session call-dollar distribution (n=%d)" % len(tv))
print("     p25 $%s   median $%s   p75 $%s   p90 $%s"
      % tuple(f"{tv[int(q*len(tv))]:,.0f}" for q in (.25,.5,.75,.90)))
print("     candle median / tape median = %.2fx" % (cd[len(cd)//2]/tv[len(tv)//2]))
print()
print("  FLOOR SWEPT UNTIL THE FIRE RATE MATCHES IN-SAMPLE (10.5%)")
print("  %-14s %6s %7s %5s %9s %6s" % ("floor","fires","fire%","UP","precision","lift"))
base=sum(1 for x,_ in D.values() if seg(x["gap_pct"])=="UP10")/len(D)
for fl in (10_000,25_000,50_000,100_000,200_000,400_000,800_000):
    F=[]
    for (x,dol) in D.values():
        nc=sum(1 for v in dol["C"].values() if v>=fl)
        np_=sum(1 for v in dol["P"].values() if v>=fl)
        if nc>=2 and not np_>=2: F.append(x)
    u=sum(1 for x in F if seg(x["gap_pct"])=="UP10")
    print("  $%-13s %6d %6.1f%% %5d %8.1f%% %5.2fx"
          % (f"{fl:,}",len(F),100*len(F)/len(D),u,100*u/len(F) if F else 0,
             (u/len(F))/base if F else 0))
