"""Compact per-case rendering for reading cases ONE BY ONE at scale.
Shows structure, not statistics: which contract-sessions took the opening call
money, how it was executed, and whether open interest confirms it.

Usage: python3.12 case_read.py SEGMENT START COUNT
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, sys
from collections import defaultdict, Counter
def f(x,d=None):
    try: return float(x)
    except Exception: return d
H=_os.path.join(SPOOR_HOME, "")
CS={(r["sym"],r["anchor"]):r for r in csv.DictReader(open(H+"playground_cases.csv"))}
mc=json.load(open(H+"mcap.json")); eq=json.load(open(H+"broad_daily.json"))
R=[r for r in csv.DictReader(open(H+"playground_orders.csv")) if r["is_anchor"]=="0"]
by=defaultdict(list)
for r in R: by[(r["sym"],r["anchor"])].append(r)
SEG=sys.argv[1] if len(sys.argv)>1 else "UP10"
ST=int(sys.argv[2]) if len(sys.argv)>2 else 0
N=int(sys.argv[3]) if len(sys.argv)>3 else 20
sel=[c for c,v in CS.items() if v["segment"]==SEG and 1e9<=mc.get(c[0],0)<=100e9]
if "--bybuild" in sys.argv:
    # rank by the LARGEST single opening-call contract-session: the cases that
    # most RESEMBLE a build, whatever the outcome. This is the contrast read -
    # a FLAT case that looks like BRZE is what tells us the shape is worthless.
    def biggest(c):
        g=defaultdict(float)
        for r in by.get(c,[]):
            if r["side"]!="C" or r["leg_class"]=="MULTI" or (f(r["doi"]) or 0)<=0: continue
            g[(r["date"],r["expiry"],r["strike"])]+=f(r["premium"],0) or 0
        return -max(g.values()) if g else 0
    sel.sort(key=biggest)
else:
    sel.sort(key=lambda c:-float(CS[c]["gap"]))
for c in sel[ST:ST+N]:
    v=CS[c]; o=by.get(c,[])
    ser=eq.get(c[0],{}); ds=sorted(d for d in ser if d<=c[1])[-8:]
    print("="*104)
    print("%-6s %s  gap %+6s%%  $%4.1fB  sched=%-3s  sealed=%s  %d orders"
          % (c[0],c[1],v["gap"],mc.get(c[0],0)/1e9,v["scheduled"][:3],v["sealed"],len(o)))
    print("  px " + " ".join("%s:%.2f"%(d[5:],float(ser[d])) for d in ds))
    # contract-sessions, OPENING CALLS only
    g=defaultdict(list)
    for r in o:
        if r["side"]!="C" or r["leg_class"]=="MULTI" or (f(r["doi"]) or 0)<=0: continue
        g[(r["date"],r["expiry"],f(r["strike"]))].append(r)
    rows=[]
    for k,rs in g.items():
        prem=sum(f(x["premium"],0) or 0 for x in rs)
        if prem<5000: continue
        px=[f(x["price"]) for x in rs if f(x["price"])]
        lots=sum(f(x["lots"],0) or 0 for x in rs)
        sp=f(rs[0]["spot_at_trade"]); sh=max((f(x["order_share_of_cday"]) or 0) for x in rs)
        ag=Counter(x["aggr"] for x in rs if x["aggr"])
        rows.append((prem,k,len(rs),lots,px,f(rs[0]["doi"]),sh,sp,ag,
                     max(int(f(x["sessions_before"],0) or 0) for x in rs)))
    rows.sort(reverse=True)
    if not rows: print("  (no opening call contract-session >= $5,000)"); continue
    print("  %-11s %-6s %-7s %5s %4s %7s %8s %7s %6s %10s %s" %
          ("date","exp","strike","OTM%","-ses","orders","lots","prem","dOI","px range","aggr"))
    for prem,k,n,lots,px,doi,sh,sp,ag,sb in rows[:6]:
        pr = ("%.2f"%px[0]) if len(set(px))==1 else "%.2f-%.2f"%(min(px),max(px))
        print("  %-11s %-6s %-7g %+4.0f%% %4d %7d %8.0f %7s %6s %10s %s"
              % (k[0],k[1][5:],k[2],100*(k[2]/sp-1) if sp else 0,sb,n,lots,
                 "$%.0fk"%(prem/1000),("%+.0f"%doi) if doi is not None else "-",pr,
                 " ".join("%s%d"%(a[0],b) for a,b in ag.most_common(3))))
