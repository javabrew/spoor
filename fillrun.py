"""THE FILL-RUN: one actor working an order through the book.

BRZE's winner was not one print and not a block. It was ~100 fills in ONE
contract inside 8 minutes, all at 1.05-1.10, with clip sizes stepping DOWN
164 -> 154 -> 142 -> ... -> 63, interleaved with 1-lot prints. That is iceberg
execution, and it is invisible to every daily or case-level measure.

A RUN is defined here as: consecutive orders in the SAME contract, each within
GAP_S seconds of the previous, whose prices stay inside PRICE_TOL of the run's
first price. Reported per case: the biggest run, its size, span, fill count and
what share of the contract's whole-span premium it carries.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, datetime as dt, json, pathlib, statistics as st, sys
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
exec(open("dollar_winner.py").read().split("W=[]")[0])
GAP_S=float(sys.argv[1]) if len(sys.argv)>1 else 120.0
PRICE_TOL=0.15
def T(s): return dt.datetime.fromisoformat(s)
bycon=defaultdict(list)
for k,v in o.items():
    sym,anch,date,ts,exp,strike,side=k
    if side!="C" or v["otm"] is None or v["otm"]<=0: continue
    cd={x for x in v["cond"] if x}
    if cd & MULTI: continue
    bycon[(sym,anch,iso(exp),strike)].append((T(ts),v["size"],v["prem"],v["px"],v["otm"]))
runs=[]
for key,lst in bycon.items():
    lst.sort()
    i=0
    while i<len(lst):
        j=i; p0=lst[i][3]
        while j+1<len(lst) and (lst[j+1][0]-lst[j][0]).total_seconds()<=GAP_S \
              and abs(lst[j+1][3]-p0)<=PRICE_TOL*max(p0,0.01):
            j+=1
        seg=lst[i:j+1]
        if len(seg)>=5:
            span=(seg[-1][0]-seg[0][0]).total_seconds()
            runs.append(dict(key=key,n=len(seg),lots=sum(x[1] for x in seg),
                             prem=sum(x[2] for x in seg),span=span,
                             t0=seg[0][0],px=p0,otm=seg[0][4],
                             maxclip=max(x[1] for x in seg),
                             contot=sum(x[2] for x in lst)))
        i=j+1
print("  %d fill-runs (>=5 orders, <=%.0fs apart, price within %.0f%%) in %d contracts"
      % (len(runs),GAP_S,100*PRICE_TOL,len(bycon)))
print()
SN={("BRZE","2026-10-20"),("FDXF","2026-10-30"),("TXT","2026-10-29"),("OSPN","2026-10-30")}
print("  THE SNIPER CASES' BIGGEST RUNS")
print("  %-6s%-12s%-12s%7s%6s%7s%7s%8s%11s%8s%8s"
      % ("sym","anchor","session","strike","%OTM","fills","lots","span_s","premium","clip","of con"))
for case in sorted(SN):
    rs=[r for r in runs if (r["key"][0],r["key"][1])==case]
    if not rs: print("  %-6s%-12s  no run" % case); continue
    for r in sorted(rs,key=lambda z:-z["prem"])[:3]:
        print("  %-6s%-12s%-12s%7g%6s%7d%7.0f%8.0f%11s%8.0f%7.0f%%"
              % (r["key"][0],r["key"][1],r["t0"].date().isoformat(),r["key"][3],
                 "%+.0f%%"%r["otm"],r["n"],r["lots"],r["span"],
                 f"{r['prem']:,.0f}",r["maxclip"],100*r["prem"]/r["contot"]))
print()
print("  THE BIGGEST RUNS IN THE WHOLE TAPE, by premium — does the shape pick out winners?")
print("  %-6s%-12s%-12s%7s%6s%7s%7s%8s%11s%8s%8s"
      % ("sym","anchor","session","strike","%OTM","fills","lots","span_s","premium","clip","gap"))
for r in sorted(runs,key=lambda z:-z["prem"])[:24]:
    g=GAP.get((r["key"][0],r["key"][1]))
    print("  %-6s%-12s%-12s%7g%6s%7d%7.0f%8.0f%11s%8.0f%8s"
          % (r["key"][0],r["key"][1],r["t0"].date().isoformat(),r["key"][3],
             "%+.0f%%"%r["otm"],r["n"],r["lots"],r["span"],
             f"{r['prem']:,.0f}",r["maxclip"],("%+.1f%%"%g) if g is not None else "?"))
