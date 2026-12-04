"""DATA AUDIT — find bad rows and incomplete cases BEFORE any more analysis.

The user, 2026-11-09: "Clean the data first, throw away bad data"

Known defect classes from this project's own history, each checked here:
  DUPLICATES    collectors open the tape with "a" (append) and have been
                restarted 15+ times by the watchdog; a case interrupted and
                re-collected appends a second copy
  PARTIAL CASES the watchdog kills an in-flight case. pN_chain.csv records the
                contracts a case was SUPPOSED to cover, so a case whose tape
                covers fewer contracts than its chain is incomplete - and every
                per-case measure (biggest order, share of case premium, orphan
                test) is then computed on a truncated chain
  OI ZEROS      open_interest <= 0 is MISSING, not zero (oi-zeros-are-missing);
                22% of rows historically
  IMPOSSIBLE    price <= 0, size <= 0, spot <= 0, |otm| absurd
  ANCHOR LEAK   rows on or after the anchor session
  SPAN GAPS     a case with very few printing sessions cannot support a
                late-vs-early comparison
Reports only. Nothing is deleted without the counts being seen first.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, statistics as st
from collections import Counter, defaultdict
H=pathlib.Path(SPOOR_HOME)
TAPES=["ticks_set.csv","batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv","p3_ticks.csv","p4_ticks.csv"]
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
print("  === 1. DUPLICATE PRINTS ===")
tot=0; seen=Counter(); perfile={}
for t in TAPES:
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    k=0
    for r in rows:
        key=(r["sym"],r["anchor"],r["ts"],r["expiry"],r["strike"],r["side"],
             r["price"],r["size"],r.get("exch",""),r.get("cond",""))
        seen[key]+=1; tot+=1; k+=1
    perfile[t]=k
dups=sum(v-1 for v in seen.values() if v>1)
print("    %d prints across %d files" % (tot,len(perfile)))
for t,k in perfile.items(): print("      %-20s %7d" % (t,k))
print("    EXACT duplicate prints: %d (%.1f%%)  distinct keys %d"
      % (dups,100*dups/tot if tot else 0,len(seen)))
worst=[(v,k) for k,v in seen.items() if v>2]
print("    keys appearing >2x: %d" % len(worst))
if worst:
    worst.sort(reverse=True)
    for v,k in worst[:4]: print("      x%d  %s %s %s %s%s" % (v,k[0],k[1],k[3],k[4],k[5]))
print()
print("  === 2. PARTIAL CASES (tape covers fewer contracts than the chain) ===")
chain=defaultdict(set)
for n in (1,2,3,4):
    try:
        for r in csv.DictReader(open(H/("p%d_chain.csv"%n))):
            chain[(r["sym"],r["anchor"])].add((r.get("expiry",""),r.get("strike","")))
    except FileNotFoundError: pass
try:
    for r in csv.DictReader(open(H/"batch1_chain.csv")):
        chain[(r["sym"],r["anchor"])].add((r.get("expiry",""),r.get("strike","")))
except FileNotFoundError: pass
tapecon=defaultdict(set)
for t in TAPES:
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows: tapecon[(r["sym"],r["anchor"])].add((r["expiry"],r["strike"]))
print("    cases with a chain record: %d" % len(chain))
part=[]
for c,ch in chain.items():
    tp=tapecon.get(c,set())
    if not ch: continue
    cov=len(tp&ch)/len(ch)
    if cov<0.5: part.append((cov,len(tp&ch),len(ch),c))
part.sort()
print("    cases where the tape covers <50%% of the chain: %d" % len(part))
for cov,a,b,c in part[:10]:
    print("      %-6s %s  %d of %d contracts (%.0f%%)" % (c[0],c[1],a,b,100*cov))
print()
print("  === 3. IMPOSSIBLE VALUES ===")
bad=Counter(); n=0
for t in TAPES:
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        n+=1
        if (f(r["price"]) or 0)<=0: bad["price<=0"]+=1
        if (f(r["size"]) or 0)<=0: bad["size<=0"]+=1
        sp=f(r.get("spot_at_trade"))
        if sp is None or sp<=0: bad["spot missing/<=0"]+=1
        o=f(r.get("otm_at_trade"))
        if o is None: bad["otm missing"]+=1
        elif abs(o)>95: bad["|otm|>95%"]+=1
        if iso(r["date"])>=r["anchor"]: bad["ANCHOR LEAK (date>=anchor)"]+=1
        if (f(r.get("prem")) or 0)<=0: bad["prem<=0"]+=1
for k,v in bad.most_common():
    print("    %-30s %7d  (%.2f%%)" % (k,v,100*v/n))
if not bad: print("    none")
print()
print("  === 4. OPEN INTEREST ===")
for g in ("oi_exact.csv","oi15.csv"):
    try: rows=list(csv.DictReader(open(H/g)))
    except FileNotFoundError: continue
    z=sum(1 for r in rows if (f(r.get("open_interest")) or 0)<=0)
    nc=sum(1 for r in rows if (f(r.get("close")) or 0)<=0)
    nv=sum(1 for r in rows if (f(r.get("volume")) or -1)<0)
    print("    %-16s %6d rows   OI<=0 %5d (%4.1f%%)   close<=0 %5d   volume missing %5d"
          % (g,len(rows),z,100*z/len(rows),nc,nv))
print()
print("  === 5. SPAN COVERAGE PER CASE ===")
sess=defaultdict(set)
for t in TAPES:
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        if iso(r["date"])<r["anchor"]: sess[(r["sym"],r["anchor"])].add(iso(r["date"]))
c=Counter(len(v) for v in sess.values())
print("    pre-anchor printing sessions per case:")
for k in sorted(c): print("      %d sessions: %3d cases%s" % (k,c[k]," <- too few for late/early" if k<4 else ""))
thin=[x for x,v in sess.items() if len(v)<4]
print("    cases with <4 sessions: %d" % len(thin))
