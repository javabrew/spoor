"""CENSUS OF COMPLEX STRUCTURES IN THE TICK TAPE. Description, not a test.

The user, 2026-11-10: "Can we go to the tick data we collected and assert more
definitively".

Clause a discards 31.4% of the tape as "package legs" without ever asking WHAT
the packages are. This classifies every size-matched same-instant pair using
the exchange's complex flag plus dOI, which separates a NEW position from a
ROLL and from an EXIT - the distinction that just refuted "only a market maker
sells a far-OTM call vertical" (4 of 9 were rolls or exits).

No significance test. Counts and composition only.
"""
import csv
from collections import defaultdict, Counter
C={(r["sym"],r["anchor"]):r for r in csv.DictReader(open("MIXED_tick_pre4_allbands.csv"))}
R=[r for r in csv.DictReader(open("playground_orders.csv"))
   if r["is_anchor"]=="0" and (r["sym"],r["anchor"]) in C]
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
MULTI=set("fgijohp")
I=defaultdict(list)
for r in R: I[(r["sym"],r["anchor"],r["ts"])].append(r)
def oi_state(lo,hi):
    dl,dh=f(lo["doi"]),f(hi["doi"])
    if dl is None or dh is None: return "dOI unknown"
    if dl>0 and dh>0: return "NEW (both opened)"
    if dl<0 and dh<0: return "EXIT (both closed)"
    if dl<0 and dh>0: return "ROLL OUT (lower closed, upper opened)"
    if dl>0 and dh<0: return "ROLL IN (upper closed, lower opened)"
    return "flat"
kinds=Counter(); states=Counter(); sized=Counter(); cases=defaultdict(set)
for key,v in I.items():
    if len(v)<2: continue
    for i in range(len(v)):
        for j in range(i+1,len(v)):
            a,b=v[i],v[j]
            sa,sb=f(a["lots"],0),f(b["lots"],0)
            if sa<=0 or sb<=0 or abs(sa-sb)/max(sa,sb)>0.05: continue
            cd=({c for c in a["cond"].split(",") if c}|{c for c in b["cond"].split(",") if c})
            flagged = bool(cd & MULTI)
            if a["side"]==b["side"]:
                if a["expiry"]!=b["expiry"]: kind="CALENDAR" if a["strike"]==b["strike"] else "DIAGONAL"
                elif a["strike"]!=b["strike"]: kind="VERTICAL %s" % a["side"]
                else: kind="same contract"
            else:
                kind=("STRADDLE" if a["strike"]==b["strike"] else "STRANGLE") if a["expiry"]==b["expiry"] else "cross-expiry C/P"
            tag=kind+("" if flagged else "  (NOT exchange-flagged)")
            kinds[tag]+=1
            cases[tag].add((a["sym"],a["anchor"]))
            if kind.startswith("VERTICAL C"):
                lo,hi=(a,b) if f(a["strike"])<f(b["strike"]) else (b,a)
                states[oi_state(lo,hi)]+=1
                o=min(f(a["otm_at_trade"],-99) or -99, f(b["otm_at_trade"],-99) or -99)
                band = "both ITM" if o<0 else ("both 0-5% OTM" if o<5 else ("both 5-15%" if o<15 else "both >=15%"))
                sized[band]+=1
print("  SIZE-MATCHED SAME-INSTANT PAIRS, by structure  (%d cases of tape)" % len(C))
print("  %-44s %7s %7s" % ("structure","pairs","cases"))
print("  "+"-"*62)
for k,n in kinds.most_common():
    print("  %-44s %7d %7d" % (k,n,len(cases[k])))
print()
print("  CALL VERTICALS — what the open interest says they were")
tot=sum(states.values())
for k,n in states.most_common():
    print("    %-40s %5d  (%3.0f%%)" % (k,n,100*n/tot if tot else 0))
print()
print("  CALL VERTICALS — where they sit")
for k,n in sized.most_common():
    print("    %-40s %5d" % (k,n))
