"""WHAT WENT WRONG, case by case. The fakes we fired and the UPs we missed.

The user, 2026-11-10: "see the rules results and assess what we have done
'wrong' to miss UPs and fire fakes".

Order level. No aggregates.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import sys, importlib.util, csv, re
from collections import defaultdict
sys.argv=["detect.py","EARN_tick_pre4_allbands_open.json"]
spec=importlib.util.spec_from_file_location("d",_os.path.join(SPOOR_HOME, "detect.py"))
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
C={(r["sym"],r["anchor"]):r for r in csv.DictReader(open("EARN_tick_pre4_allbands.csv"))}
REH={(r["sym"],r["anchor"]) for r in csv.DictReader(open("ticks_set_clean.csv"))}
R=[r for r in csv.DictReader(open("playground_orders.csv")) if r["is_anchor"]=="0"]
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s"%(e[:4],e[4:6],e[6:8])
fired={tuple(c["case"]) for c in m.fires}
CHAIN=["a","b","c","d","f","g","h","i","j","R5"]
def depth(a):
    for i,cl in enumerate(CHAIN):
        if a.startswith(cl+" "): return i
    return -1
print("  THE FAKES — %d fires that were not UP" % len([c for c in m.fires if c["truth"] not in ("UP10","UP_SOME")]))
print("  %-6s %-11s %-8s %7s | %-11s %7s %6s %7s %6s %-7s %7s" % (
  "sym","anchor","truth","gap","date","strike","OTM%","lots","lean","cond","payoff"))
print("  "+"-"*104)
for c in sorted(m.fires,key=lambda x:-f(x["gap"],0)):
    if c["truth"] in ("UP10","UP_SOME"): continue
    sym,anch=c["case"]
    mt=re.search(r"([A-Z\.]+) (\d{8}) ([\d\.]+)C (\d{8})\s+(\d+) lots", c["why"])
    if not mt: continue
    _s,date,k,exp,lots=mt.groups()
    rr=[r for r in R if r["sym"]==sym and r["anchor"]==anch and r["date"]==iso(date)
        and f(r["strike"])==float(k) and r["expiry"]==iso(exp) and r["side"]=="C"
        and abs(f(r["lots"],0)-float(lots))<0.5]
    if not rr: continue
    r=rr[0]; mu=f(r["multiple"])
    print("  %-6s %-11s %-8s %7.1f | %-11s %7s %6.1f %7s %6s %-7s %7s" % (
      sym,anch,c["truth"],f(c["gap"]),r["date"],r["strike"].rstrip("0").rstrip("."),
      f(r["otm_at_trade"],0),"%.0f"%f(r["lots"],0),(r["lean"] or "-"),
      (r["cond"] or "blank"),("%.2fx"%mu) if mu is not None else "-"))
print()
print("  THE MISSES — UP cases that did not fire, and the clause that stopped them")
print("  %-6s %-11s %-8s %7s  %-46s %6s" % ("sym","anchor","band","gap","furthest clause reached","killed"))
print("  "+"-"*94)
rows=[]
for k,r in C.items():
    if r["segment"] not in ("UP10","UP_SOME") or k in fired: continue
    att=m.PERCASE.get(k,{})
    if not att: rows.append((r,"(no orders in tape / not in pool)",0)); continue
    best=max(att.items(),key=lambda x:(depth(x[0]),x[1]))
    rows.append((r,best[0],best[1]))
for r,cl,n in sorted(rows,key=lambda t:-f(t[0]["gap"],0)):
    print("  %-6s %-11s %-8s %7s  %-46s %6d" % (
      r["sym"],r["anchor"],r["segment"],r["gap"],cl[:46],n))
from collections import Counter
print()
print("  what is costing the most UP cases:")
for cl,n in Counter(c for _,c,_ in rows).most_common():
    print("    %-50s %2d of %d" % (cl[:50],n,len(rows)))
