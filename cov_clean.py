"""Clean-set quote coverage: cases with >=1 resolved lean, per band.
Prints "UP10_done UP10_total all_done all_total" for a monitor to read.
"""
import csv
from collections import defaultdict
C={(r["sym"],r["anchor"]):r["segment"] for r in csv.DictReader(open("MIXED_tick_pre4_allbands.csv"))}
res=defaultdict(set)
for r in csv.DictReader(open("IB_nbbo_perorder_oct26.csv")):
    k=(r["sym"],r["anchor"])
    if k in C and r.get("lean") not in (None,""): res[C[k]].add(k)
tot=defaultdict(int)
for v in C.values(): tot[v]+=1
print("%d %d %d %d" % (len(res["UP10"]),tot["UP10"],
                       sum(len(v) for v in res.values()),len(C)))
