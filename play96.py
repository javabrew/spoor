"""The 96-case playground: run the FROZEN candidate measure and report.

FROZEN CANDIDATE (from the 15-case rehearsal, mechanism stated first):
  MEAN CLIP of an outright-call campaign / that strike's own median daily volume
  One actor working a parent order places consistently large clips; a crowd
  places many small ones. On the 15: UP10 median 19.6x vs 3.5x for the rest.

Reports at every coverage level rather than one fitted threshold, and always
beside the sample's own UP10 base rate, because precision does not transfer
between samples with different base rates - only LIFT does.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, glob, json, statistics as st, sys, pathlib
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)

rows = defaultdict(list)
for f in ("batch1_ticks.csv", "p1_ticks.csv", "p2_ticks.csv"):
    try:
        for r in csv.DictReader(open(H/f)):
            for k in ("size","prem","strike"): r[k] = float(r[k])
            rows[(r["sym"], r["anchor"])].append(r)
    except FileNotFoundError:
        pass
VOL = defaultdict(dict)
for r in csv.DictReader(open(H/"oi_exact.csv")):
    if r["volume"]:
        VOL[(r["sym"], r["expiry"][:10], float(r["strike"]), r["side"])][r["date"]] = float(r["volume"])
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 else e
def d2(d):  return "%s-%s-%s" % (d[:4],d[4:6],d[6:8])

def measure(sym, anch, rs):
    O = defaultdict(list)
    for r in rs: O[(r["date"],r["ts"],r["expiry"],r["strike"],r["side"])].append(r)
    orders = [dict(date=k[0],ts=k[1],expiry=k[2],strike=k[3],side=k[4],
                   size=sum(x["size"] for x in g),prem=sum(x["prem"] for x in g))
              for k,g in O.items()]
    byts = defaultdict(list)
    for o in orders: byts[(o["date"],o["ts"])].append(o)
    pkg = set()
    for _,g in byts.items():
        for i in range(len(g)):
            for j in range(i+1,len(g)):
                a,b = g[i],g[j]
                if (a["expiry"],a["strike"],a["side"])==(b["expiry"],b["strike"],b["side"]): continue
                if min(a["size"],b["size"])/max(a["size"],b["size"])>=0.9: pkg.add(id(a)); pkg.add(id(b))
    grp = defaultdict(list)
    for o in orders:
        if o["side"]=="C" and id(o) not in pkg:
            grp[(o["date"],o["expiry"],o["strike"])].append(o["size"])
    best, desc = None, ""
    ncand = 0
    for (date,exp,strike), sz in grp.items():
        v = VOL.get((sym, iso(exp), strike, "C")) or {}
        td = d2(date); other = [x for d,x in v.items() if d!=td and x>0]
        if not other: continue
        base = st.median(other)
        ncand += 1
        m = (sum(sz)/len(sz))/base
        if best is None or m > best:
            best = m
            desc = "%s %d order(s) mean %.0f lots C%.0f base %.0f" % (
                date[4:], len(sz), sum(sz)/len(sz), strike, base)
    return best, desc, len(orders), ncand, len(grp)

sealed = {(c["sym"],c["anchor"]): c for c in json.load(open(H/"BATCH1_sealed.json"))}
out = []
for k, rs in rows.items():
    m, d, n, nc, ng = measure(k[0], k[1], rs)
    out.append(dict(sym=k[0], anchor=k[1], m=m, desc=d, norders=n,
                    ncand=nc, ngrp=ng, flat=sealed.get(k, {}).get("flat", False)))
score = [c for c in out if c["m"] is not None]
unsc  = [c for c in out if c["m"] is None]
score.sort(key=lambda c: -c["m"])
print("  PLAYGROUND: %d of 96 cases collected" % len(out))
print("  measure: mean clip of an outright-call campaign / strike's own median day")
print("  SCORABLE %d   UNSCORABLE %d (no outright-call campaign with a volume baseline)" % (
    len(score), len(unsc)))
print()
print("  %-6s%-12s%9s%7s%7s   %s" % ("sym","anchor","mean/base","orders","cand","campaign"))
for c in score[:30]:
    print("  %-6s%-12s%8.1fx%7d%7d   %s" % (c["sym"],c["anchor"],c["m"],c["norders"],c["ncand"],c["desc"] or "-"))
if len(score) > 30: print("  ... %d more scorable" % (len(score)-30))
if unsc:
    print()
    print("  UNSCORABLE - these must be reported as UNKNOWN, never as a low score:")
    for c in unsc:
        print("    %-6s %s  %d orders, %d call campaigns, 0 with a volume baseline" % (
            c["sym"], c["anchor"], c["norders"], c["ngrp"]))
