"""POSITIVE CONTROLS. Can the machinery detect a signal that IS there?

Every null this session was written down as a finding without ever checking
that the test could find anything. A broken feature computation produces
exactly the same output as "no edge". So: plant signals of known strength and
confirm each harness recovers them.

PLANTS, in increasing difficulty:
  perfect   a feature equal to the outcome          -> AUC must be 1.000
  strong    outcome + noise, ~AUC 0.80 by design
  weak      outcome + more noise, ~AUC 0.60
  none      pure noise                              -> AUC must be ~0.500
If the harness cannot recover 'strong', every null it produced is void.
"""
import csv, math, pathlib, random, statistics as st
from collections import defaultdict
exec(open("theme_mine.py").read().split("THEMES = (")[0])
case = {}
for t in ALL:
    if t["case"] not in case or t["prem"] > case[t["case"]]["prem"]: case[t["case"]] = t
rows = [dict(v, down=(gap[v["case"]] <= -10)) for v in case.values()]
rnd = random.Random(42)
for r in rows:
    d = 1.0 if r["down"] else 0.0
    r["p_perfect"] = d
    r["p_strong"]  = d + rnd.gauss(0, 0.55)     # aiming ~0.80
    r["p_weak"]    = d + rnd.gauss(0, 1.9)      # aiming ~0.60
    r["p_none"]    = rnd.gauss(0, 1.0)
def auc(v,l):
    p=[x for x,y in zip(v,l) if y]; q=[x for x,y in zip(v,l) if not y]
    if not p or not q: return None
    return sum((1.0 if a>b else 0.5 if a==b else 0.0) for a in p for b in q)/(len(p)*len(q))
lab=[r["down"] for r in rows]
print("  %d cases, %d DOWN\n" % (len(rows), sum(lab)))
print("  CONTROL 1 - can a plain AUC find a planted signal?")
for k,want in (("p_perfect","1.000"),("p_strong","~0.80"),("p_weak","~0.60"),("p_none","~0.50")):
    print("    %-12s AUC %.3f   (designed %s)" % (k, auc([r[k] for r in rows],lab), want))

print("\n  CONTROL 2 - the CEILING harness (greedy weight search)")
print("  does it recover a plant when the plant is one of the candidates?")
REAL=["prem","clip","cnt","ask","iv","prior","otm","dte","sb"]
def fit(keys, lb):
    sg={k:0 for k in keys}; cur=0.5
    for _ in range(3):
        for k in keys:
            for s in (-1,0,1):
                t=dict(sg); t[k]=s
                a=auc([sum(t[j]*r[j] for j in keys) for r in rows],lb)
                if a and abs(a-0.5)>abs(cur-0.5): cur=a; sg=t
    return cur,sg
for plant in ("p_perfect","p_strong","p_weak","p_none"):
    keys=REAL+[plant]
    # scale the real features to the plant's range so the greedy search is fair
    a,sg=fit(keys,lab)
    picked = sg.get(plant,0)!=0
    print("    plant %-11s ceiling AUC %.3f   plant selected: %-3s  weights %s"
          % (plant,a,"yes" if picked else "NO",
             {k:v for k,v in sg.items() if v}))

print("\n  CONTROL 3 - does the permutation machinery behave?")
rnd2=random.Random(7); lb=list(lab); perm=[]
for _ in range(400):
    rnd2.shuffle(lb)
    perm.append(abs(auc([r["p_none"] for r in rows],lb)-0.5))
perm.sort()
print("    pure-noise feature on shuffled labels: median %.3f  95th %.3f"
      % (perm[200],perm[380]))
print("    (should be a small positive number, not zero and not large)")
print("\n  CONTROL 4 - is the OUTCOME itself being read correctly?")
dn=[gap[r["case"]] for r in rows if r["down"]]; up=[gap[r["case"]] for r in rows if not r["down"]]
print("    cases labelled DOWN: gap median %+.1f%%  max %+.1f%%" % (st.median(dn),max(dn)))
print("    cases labelled UP:   gap median %+.1f%%  min %+.1f%%" % (st.median(up),min(up)))
print("    (DOWN must all be <= -10, UP must all be > -10)")
bad=sum(1 for r in rows if r["down"] and gap[r["case"]]>-10)+sum(1 for r in rows if not r["down"] and gap[r["case"]]<=-10)
print("    mislabelled cases: %d" % bad)

print("\n\n  ======== CONTROL 2, REDONE ========")
print("  the first version summed RAW features, so premium (millions) drowned a")
print("  0/1 plant. ceiling.py used within-name PERCENTILES, all on [0,1].")
print("  this redoes it the way the real test ran.\n")
from collections import defaultdict as dd2
byname = dd2(list)
for r in rows: byname[r["sym"]].append(r)
PLANTS=["p_perfect","p_strong","p_weak","p_none"]
for s, ts in byname.items():
    for k in REAL+PLANTS:
        v=sorted(x[k] for x in ts); n=max(len(v)-1,1)
        for x in ts:
            lo,hi=0,len(v)
            while lo<hi:
                m=(lo+hi)//2
                if v[m]<x[k]: lo=m+1
                else: hi=m
            x["w_"+k]=lo/n
def fitw(keys, lb):
    sg={k:0 for k in keys}; cur=0.5
    for _ in range(3):
        for k in keys:
            for s_ in (-1,0,1):
                t=dict(sg); t[k]=s_
                a=auc([sum(t[j]*r["w_"+j] for j in keys) for r in rows],lb)
                if a and abs(a-0.5)>abs(cur-0.5): cur=a; sg=t
    return cur,sg
print("  %-14s%14s%10s   %s" % ("plant","ceiling AUC","selected","weights"))
for plant in PLANTS:
    a,sg=fitw(REAL+[plant],lab)
    print("  %-14s%14.3f%10s   %s"
          % (plant,a,"yes" if sg.get(plant,0) else "NO",
             {k:v for k,v in sg.items() if v}))
print("\n  and the REAL features alone, no plant (this is the 0.551 from ceiling.py)")
a,sg=fitw(REAL,lab)
print("    ceiling AUC %.3f   weights %s" % (a,{k:v for k,v in sg.items() if v}))
print("\n  VERDICT: %s" % ("harness recovers planted signal - the 0.551 null is REAL"
      if fitw(REAL+["p_strong"],lab)[0] > 0.75 or fitw(REAL+["p_strong"],lab)[0] < 0.25
      else "harness CANNOT recover a strong plant - every null it produced is VOID"))
