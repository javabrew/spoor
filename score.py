"""Score a config and report FALSE POSITIVES explicitly, split by what they were.

The user, 2026-11-10: "You are not reporting false positives?"

Right - fires and UP leave them implicit, and they are not equivalent. A FLAT
fire loses part of the premium; a DOWN fire loses nearly all of it (ENPH 0.04x
against DHR 0.64x). So the breakdown and the realised cost both go in.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, os, re, subprocess, sys
from collections import defaultdict
H=SPOOR_HOME
POOL=os.environ.get("SPOOR_POOL","EARN_tick_pre4_allbands_open.json")
CELL=POOL.split("_")[0]+"_tick_pre4_allbands.csv"
# BASE RATE MUST COME FROM THE POOL ACTUALLY SCORED. CELL holds all 63 earnings
# cases including the 10 SEALED ones, which detect.py never sees; using it put
# 22/63 = 35% in the denominator instead of the pool's own 19/53 = 36%, and
# overstated every lift by 2.6%.
import json
_POOLKEYS={(c["sym"],c["anchor"]) for c in json.load(open(H+"/"+POOL))}
C={(r["sym"],r["anchor"]):r for r in csv.DictReader(open(H+"/"+CELL))
   if (r["sym"],r["anchor"]) in _POOLKEYS}
R=[r for r in csv.DictReader(open(H+"/playground_orders.csv")) if r["is_anchor"]=="0"]
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s"%(e[:4],e[4:6],e[6:8])
def run(label,**over):
    env=dict(os.environ)
    env.update(dict(SPOOR_DOM="0.0",SPOOR_LEANGATE="1",SPOOR_OTMONLY="1"))
    env.update({k:str(v) for k,v in over.items()})
    out=subprocess.run([sys.executable,"detect.py",POOL],cwd=H,env=env,
                       capture_output=True,text=True).stdout
    fires=[]
    for ln in out.splitlines():
        m=re.match(r"\s+([A-Z\.]+)\s+(\d{4}-\d{2}-\d{2})\s+([\-\+\d\.]+)%\s+(\S+)\s+(.*)$",ln)
        if m and m.group(4) in ("UP10","UP_SOME","FLAT","DN_SOME","DOWN10"):
            fires.append((m.group(1),m.group(2),m.group(4),float(m.group(3)),m.group(5)))
    n=len(fires)
    if not n:
        print("  %-30s  no fires" % label); return
    cnt=defaultdict(int)
    for _,_,b,_,_ in fires: cnt[b]+=1
    up=cnt["UP10"]+cnt["UP_SOME"]
    fp=n-up
    # realised payoff of the named order, per fire
    mult=[]
    for sym,anch,band,gap,why in fires:
        mt=re.search(r"([A-Z\.]+) (\d{8}) ([\d\.]+)C (\d{8})\s+(\d+) lots", why)
        if not mt: continue
        _s,date,k,exp,lots=mt.groups()
        rr=[r for r in R if r["sym"]==sym and r["anchor"]==anch and r["date"]==iso(date)
            and f(r["strike"])==float(k) and r["expiry"]==iso(exp) and r["side"]=="C"
            and abs(f(r["lots"],0)-float(lots))<0.5]
        if rr and f(rr[0]["multiple"]) is not None: mult.append((band,f(rr[0]["multiple"])))
    import statistics as st
    tot=st.mean([m for _,m in mult]) if mult else None
    base=sum(1 for v in C.values() if v["segment"] in ("UP10","UP_SOME"))/len(C)
    print("  %-30s %3d fires | UP %2d (%2d/%2d) | FALSE %2d = FLAT %2d, DN_SOME %d, DOWN10 %d | prec %3.0f%% lift %.2fx | mean payoff %s"
          % (label,n,up,cnt["UP10"],cnt["UP_SOME"],fp,cnt["FLAT"],cnt["DN_SOME"],cnt["DOWN10"],
             100*up/n,(up/n)/base,("%.2fx"%tot) if tot else "-"))
if __name__=="__main__":
    print("  pool: %s   base rate %.0f%%" % (POOL,100*sum(1 for v in C.values() if v["segment"] in ("UP10","UP_SOME"))/len(C)))
    print()
    run("R4 as it was",SPOOR_LARGE=20,SPOOR_SHARE=0.30,SPOOR_SURV=0.70,SPOOR_COVER=0.50)
    run("size clauses all off",SPOOR_LARGE=0,SPOOR_SHARE=0.0,SPOOR_SURV=0.0,SPOOR_COVER=0.0)
    run("+ OTM floor 10%",SPOOR_LARGE=0,SPOOR_SHARE=0.0,SPOOR_SURV=0.0,SPOOR_COVER=0.0,SPOOR_OTMMIN=10)
    run("+ cheap<=$0.20",SPOOR_LARGE=0,SPOOR_SHARE=0.0,SPOOR_SURV=0.0,SPOOR_COVER=0.0,SPOOR_CHEAPPX=0.20)
    run("+ both",SPOOR_LARGE=0,SPOOR_SHARE=0.0,SPOOR_SURV=0.0,SPOOR_COVER=0.0,SPOOR_OTMMIN=10,SPOOR_CHEAPPX=0.20)
