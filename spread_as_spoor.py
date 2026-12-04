"""TEMPORARILY ASSUME EVERY OTM CALL SPREAD IS A BULLISH SPOOR.

The user, 2026-11-10: "TEMPORARILY assume all OTM call spreads are spoors long.
Will that improve the results?"

A spread = same timestamp, same size, 1-2 strikes apart, calls. No lean, no
condition-code filter, no economic test. Fire UP if the case contains one.
Scored against R4 as it currently stands on the same cell.
"""
import csv, random
from collections import defaultdict
C={(r["sym"],r["anchor"]):r for r in csv.DictReader(open("EARN_tick_pre4_allbands.csv"))}
SKIP={("AXGN","2026-10-28"),("KNSA","2026-10-27")}
R=[r for r in csv.DictReader(open("playground_orders.csv"))
   if r["is_anchor"]=="0" and (r["sym"],r["anchor"]) in C
   and (r["sym"],r["anchor"]) not in SKIP and r["side"]=="C"]
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
G=defaultdict(set)
for r in R: G[(r["sym"],r["expiry"])].add(f(r["strike"]))
G={k:sorted(v) for k,v in G.items()}
I=defaultdict(list)
for r in R: I[(r["sym"],r["anchor"],r["ts"],r["expiry"])].append(r)
SP=defaultdict(list)
for (sym,anch,ts,exp),v in I.items():
    if len(v)<2: continue
    g=G[(sym,exp)]; idx={s:i for i,s in enumerate(g)}
    bys={f(r["strike"]):r for r in v}
    for s,r in bys.items():
        i=idx.get(s)
        if i is None: continue
        for step in (1,2):
            if i+step>=len(g): break
            r2=bys.get(g[i+step])
            if r2 is None or f(r["lots"],0)!=f(r2["lots"],0): continue
            SP[(sym,anch)].append((min(f(r["otm_at_trade"],-99) or -99,
                                       f(r2["otm_at_trade"],-99) or -99),
                                   f(r["lots"],0)))
cases=set(C)-SKIP
UP={k for k in cases if C[k]["segment"] in ("UP10","UP_SOME")}
base=len(UP)/len(cases)
L=[1 if k in UP else 0 for k in cases]
print("  EARNINGS CELL, %d cases, base UP>=+3%% = %.0f%%" % (len(cases),100*base))
print()
print("  %-40s %6s %5s %10s %7s %8s" % ("rule","fires","UP","precision","lift","perm p"))
print("  "+"-"*82)
def score(fire,lab,seed=269):
    fr=[k for k in cases if k in fire]
    if not fr: print("  %-40s %6d %5s %10s %7s %8s"%(lab,0,"-","-","-","-")); return
    h=len([k for k in fr if k in UP]); random.seed(seed)
    p=sum(1 for _ in range(8000) if sum(random.sample(L,len(fr)))>=h)/8000
    print("  %-40s %6d %5d %9.0f%% %6.2fx %8.4f" % (lab,len(fr),h,100*h/len(fr),(h/len(fr))/base,p))
# R4 as it stands, for comparison
import subprocess, os, re
env=dict(os.environ); env.update(dict(SPOOR_DOM="0.0",SPOOR_LEANGATE="1",SPOOR_OTMONLY="1"))
out=subprocess.run(["python3.12","detect.py","EARN_tick_pre4_allbands_open.json"],
                   capture_output=True,text=True,env=env).stdout
m=re.search(r"fired\s+(\d+)",out); b=re.search(r"both \(for ref\)\s+\d+\s+(\d+)",out)
if m and b:
    nf,nh=int(m.group(1)),int(b.group(1))
    print("  %-40s %6d %5d %9.0f%% %6.2fx %8s" % ("R4 as it stands (OTM-only, lean gate)",nf,nh,100*nh/nf,(nh/nf)/base,"-"))
print()
for thr,lab in ((0.0,"any OTM"),(5.0,">=5% OTM"),(10.0,">=10% OTM")):
    for lot,llab in ((1,"any size"),(5,">=5 lots"),(20,">=20 lots")):
        fire={k for k,v in SP.items() if any(o>=thr and n>=lot for o,n in v)}
        score(fire,"OTM call spread, %s, %s" % (lab,llab))
    print()
