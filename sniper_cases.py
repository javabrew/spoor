"""THE FOUR SNIPER CASES, read trade by trade in the winning contract.

Snipers = largest multiple with real volume, with the pre-anchor drift near zero
so the EVENT paid rather than a trend the trader was already riding:
  BRZE 2026-10-20 +51.7%   FDXF 2026-10-30 +14.7%
  TXT  2026-10-29 +11.7%   OSPN 2026-10-30 +27.1%

n=4. This is a CASE STUDY, not a sample. Nothing here is a statistic; the point
is to see what the entry looked like so a feature can be proposed and then
tested on cases these four did not generate.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, statistics as st
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
exec(open("dollar_winner.py").read().split("W=[]")[0])
CASES={("BRZE","2026-10-20"):(2026,32.5,"2026-11-20"),
       ("FDXF","2026-10-30"):(2026,120.0,"2026-11-20"),
       ("TXT","2026-10-29"):(2026,77.5,"2026-11-20"),
       ("OSPN","2026-10-30"):(2026,20.0,"2026-11-20")}
SPOT=defaultdict(dict)
for t in TAPES:
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        sp=f(r.get("spot_at_trade"))
        if sp>0: SPOT[(r["sym"],r["anchor"])][iso(r["date"])]=sp
for case,(_,K,EXP) in CASES.items():
    sym,anch=case; g=GAP.get(case)
    rs=[(k,v) for k,v in o.items() if (k[0],k[1])==case]
    if not rs: print("  %s: no tape\n" % sym); continue
    sp=SPOT.get(case,{})
    print("="*106)
    print("%s  anchor %s  gap %+.1f%%   winning contract %s %g C" % (sym,anch,g,EXP,K))
    print("  spot: " + "  ".join("%s %.2f"%(d[5:],sp[d]) for d in sorted(sp)))
    tot=sum(v["prem"] for _,v in rs)
    print("  whole case: %d orders, $%s" % (len(rs),f"{tot:,.0f}"))
    # the winning contract, every order in time order
    win=[(k,v) for k,v in rs if k[6]=="C" and abs(k[5]-K)<1e-9 and iso(k[4])==EXP]
    print("\n  EVERY ORDER IN THE WINNING CONTRACT (%d)" % len(win))
    print("  %-11s%-6s%7s%6s%8s%11s%7s%7s%7s"
          % ("session","time","lots","%OTM","price","premium","code","lean","shr%"))
    byd=defaultdict(float)
    for k,v in win: byd[iso(k[2])]+=v["prem"]
    for k,v in sorted(win,key=lambda t:(t[0][2],t[0][3])):
        cd=",".join(sorted(x for x in v["cond"] if x)) or "''"
        ln=LEAN.get((sym,k[2],k[3],k[4],"%g"%k[5],"C"))
        print("  %-11s%-6s%7.0f%6s%8.2f%11s%7s%7s%7.0f%%"
              % (iso(k[2]),k[3][11:16],v["size"],
                 "%+.0f%%"%v["otm"] if v["otm"] is not None else "?",
                 v["px"],f"{v['prem']:,.0f}",cd,
                 ("%+.2f"%ln) if ln is not None else "",
                 100*v["prem"]/byd[iso(k[2])]))
    print("\n  SESSION PATH IN THAT CONTRACT, against the whole case")
    allsess=defaultdict(float)
    for k,v in rs: allsess[iso(k[2])]+=v["prem"]
    print("    %-11s%14s%16s%9s" % ("session","contract $","whole case $","share"))
    for d in sorted(allsess):
        print("    %-11s%14s%16s%8.0f%%"
              % (d,f"{byd.get(d,0):,.0f}",f"{allsess[d]:,.0f}",
                 100*byd.get(d,0)/allsess[d] if allsess[d] else 0))
    print()
