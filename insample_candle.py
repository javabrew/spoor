"""THE DECISIVE TEST. Same 181 in-sample scheduled cases, scored two ways.

The inversion to explain:
    floor        in-sample (tape)    2024 (candle)
    $10,000          2.90x               0.64x
    $25,000          3.31x               0.74x

Two candidate causes, opposite consequences:
  A  THE MEASUREMENT. Tape dollars came from subscribed contracts only; candle
     dollars cover the whole grid. If the same cases score ~1.0x on candle
     dollars, the 2024 test measured a different quantity and never tested the
     fitted rule.
  B  THE SAMPLE. In-sample is 181 gap-selected cases on 13 anchor dates,
     effective n ~10-15; 2024 is 1,201 unselected cases on 174 dates. If the
     same cases score ~2.9x on candle dollars, the measurement is fine and the
     2.90x was a small-cluster artefact - which would also put FROZEN_accum's
     own in-sample numbers in doubt, since they rest on the same 13 dates.

Holds the sample fixed, changes only the measurement. Also reports the
candle/tape session-dollar ratio ON THE SAME CASES - the earlier 2.13x compared
2024 candles with 2026 tape and so confounded the two.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, math, statistics as st
from collections import defaultdict, Counter
H=_os.path.join(SPOOR_HOME, "")
def seg(g): return ("UP10" if g>=10 else "UP_SOME" if g>=3 else "FLAT" if g>-3
                    else "DN_SOME" if g>-10 else "DOWN10")
def binom_sf(k,n,p): return sum(math.comb(n,i)*p**i*(1-p)**(n-i) for i in range(k,n+1))
cases=json.load(open(H+"hist_cases_INSAMPLE.json"))
CASE={(x["sym"],x["anchor"]):x for x in cases}
eq=json.load(open(H+"broad_daily.json"))
def close(s,d):
    v=eq.get(s,{}).get(d)
    return (float(v[0]) if isinstance(v,list) else float(v)) if v is not None else None

# ---------- CANDLE side
C=defaultdict(lambda: defaultdict(dict)); META={}
for r in csv.DictReader(open(H+"hist_candles_INSAMPLE.csv")):
    k=(r["sym"],r["anchor"]); c=r["contract"]
    try: vol,cl=float(r["volume"]),float(r["close"])
    except ValueError: continue
    C[k][c][r["date"]]=(vol,None if not r["open_interest"] else float(r["open_interest"]),cl)
    META[c]=(float(r["strike"]),r["side"])
CAND={}
for k,x in CASE.items():
    ch=C.get(k)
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
    if len(act)>=4: CAND[k]=dol

# ---------- TAPE side, identical window/step/spot definitions
import sys; sys.path.insert(0,SPOOR_SCRATCH)
import os; cwd=os.getcwd(); os.chdir(SPOOR_SCRATCH)
ns={}; exec(open("reweight.py").read().split("allk=list(cases)")[0],ns); os.chdir(cwd)
R,f,tstep=ns["R"],ns["f"],ns["step"]
TAPE=defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
for r in R:
    k=(r["sym"],r["anchor"])
    if k not in CASE or r["is_anchor"]!="0" or (f(r["doi"]) or 0)<=0: continue
    sp,kk,s2=close(k[0],r["date"]),f(r["strike"]),tstep.get(k)
    if sp is None or not (kk and s2): continue
    ds=sorted(z for z in eq.get(k[0],{}) if z<r["date"])
    sp=float(eq[k[0]][ds[-1]]) if ds else None
    if sp is None or not (sp-s2<=kk<=sp+3*s2): continue
    TAPE[k][r["side"]][r["date"]]+=f(r["premium"]) or 0

def score(src,floor,label,keys):
    F=[k for k in keys
       if sum(1 for v in src.get(k,{}).get("C",{}).values() if v>=floor)>=2
       and not sum(1 for v in src.get(k,{}).get("P",{}).values() if v>=floor)>=2]
    base=sum(1 for k in keys if seg(CASE[k]["gap_pct"])=="UP10")/len(keys)
    u=sum(1 for k in F if seg(CASE[k]["gap_pct"])=="UP10")
    print("  %-30s %5d %4d %8.1f%% %6.2fx %7.3f"
          % (label,len(F),u,100*u/len(F) if F else 0,(u/len(F))/base if F else 0,
             binom_sf(u,len(F),base) if F else 1))
    return set(F)

keys=[k for k in CASE if k in CAND and k in TAPE]
print("  %d of 181 cases scorable BOTH ways (candle active + tape present)" % len(keys))
print("  UP10 base on those: %.1f%%" % (100*sum(1 for k in keys if seg(CASE[k]['gap_pct'])=='UP10')/len(keys)))
print()
print("  %-30s %5s %4s %9s %6s %7s" % ("measurement / floor","fires","UP","precision","lift","p"))
print("  "+"-"*72)
Ft={}; Fc={}
for fl in (10_000,25_000,50_000,100_000,200_000):
    Ft[fl]=score(TAPE,fl,"TAPE  $%s"%f"{fl:,}",keys)
print("  "+"-"*72)
for fl in (10_000,25_000,50_000,100_000,200_000):
    Fc[fl]=score(CAND,fl,"CANDLE $%s"%f"{fl:,}",keys)
print()
print("  OVERLAP at $10,000: tape %d, candle %d, both %d"
      % (len(Ft[10_000]),len(Fc[10_000]),len(Ft[10_000]&Fc[10_000])))
print()
tv=sorted(v for k in keys for v in TAPE[k]["C"].values() if v>0)
cv=sorted(v for k in keys for v in CAND[k]["C"].values() if v>0)
print("  SESSION CALL DOLLARS ON THE SAME CASES")
print("    tape   n=%4d  median $%s   p75 $%s" % (len(tv),f"{tv[len(tv)//2]:,.0f}",f"{tv[3*len(tv)//4]:,.0f}"))
print("    candle n=%4d  median $%s   p75 $%s" % (len(cv),f"{cv[len(cv)//2]:,.0f}",f"{cv[3*len(cv)//4]:,.0f}"))
print("    candle/tape median ratio on IDENTICAL cases: %.2fx" % (cv[len(cv)//2]/tv[len(tv)//2]))
