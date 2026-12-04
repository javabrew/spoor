"""SIZE vs PRIOR OPEN INTEREST, at two aggregations.

An order larger than the open interest that existed before it CANNOT be purely
closing: there are not enough open positions to close. At least
(size - prior OI) contracts must be new. Arithmetic, not inference.

TWO AGGREGATIONS, reported separately because they catch different structures:
  SINGLE ORDER  one order ticket > prior OI          -> one whale
  GROUP         contract's whole-day volume > prior OI -> dispersed accumulation,
                or one actor slicing

NOT a buy/write test. A newly written call is an opening trade too.

TRAPS HANDLED:
  - ORDERS, not prints: 54% of fills are fragmented, so a big order read
    print-by-print fails a test it passes as an order.
  - prior OI is OI(d), because OI lags one session (dOI = OI(d+1) - OI(d)).
  - open_interest <= 0 is MISSING DATA, not zero. Read literally, every order
    clears "size > 0" and the screen fires everywhere. Those rows are dropped.
  - unit of observation is (sym, anchor). Fire rates are per CASE.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, statistics as st
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
TAPES = ["batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv","p3_ticks.csv"]
MINPREM = 25000

def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d

# ---- daily OI and volume, keyed by contract-day -----------------------------
OI, VOL = {}, {}
for r in csv.DictReader(open(H/"oi_exact.csv")):
    k = (r["sym"], r["expiry"][:10], f(r["strike"]), r["side"], r["date"])
    oi = f(r["open_interest"], -1)
    if oi > 0: OI[k] = oi          # <=0 is MISSING, not zero
    if r["volume"]: VOL[k] = f(r["volume"])

# ---- prints -> ORDERS -------------------------------------------------------
orders = defaultdict(lambda: {"size":0.0, "prem":0.0, "prints":0})
gapof, nrows = {}, 0
for t in TAPES:
    try: rows = list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        nrows += 1
        k = (r["sym"], r["anchor"], r["date"], r["ts"], r["expiry"], f(r["strike"]), r["side"])
        o = orders[k]
        o["size"] += f(r["size"]); o["prem"] += f(r["prem"]); o["prints"] += 1
        gapof[(r["sym"], r["anchor"])] = f(r["gap"]) if r["gap"] else None

def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 else e
def dstr(d): return "%s-%s-%s" % (d[:4],d[4:6],d[6:8]) if len(d)==8 else d

print("  prints %d  ->  orders %d" % (nrows, len(orders)))
big = {k:v for k,v in orders.items() if v["prem"] >= MINPREM}
print("  orders >= $%s premium: %d" % (f"{MINPREM:,}", len(big)))

# ---- attrition --------------------------------------------------------------
att = {"no OI row":0, "OI missing (<=0)":0, "no volume row":0, "usable":0}
tests = []
for k,v in big.items():
    sym, anch, date, ts, exp, strike, side = k
    ck = (sym, iso(exp), strike, side, dstr(date))
    if ck not in OI and ck not in VOL: att["no OI row"] += 1; continue
    if ck not in OI: att["OI missing (<=0)"] += 1; continue
    if ck not in VOL: att["no volume row"] += 1; continue
    att["usable"] += 1
    tests.append(dict(case=(sym,anch), side=side, size=v["size"], prem=v["prem"],
                      prints=v["prints"], prior=OI[ck], dayvol=VOL[ck],
                      single=v["size"] > OI[ck], group=VOL[ck] > OI[ck]))
print("\n  ATTRITION on the %d large orders" % len(big))
for a,b in att.items(): print("    %-20s %5d" % (a,b))

if not tests:
    print("\n  nothing usable - stop"); raise SystemExit

# ---- case-level fires -------------------------------------------------------
cs = defaultdict(lambda: {"single":False,"group":False})
for t in tests:
    cs[t["case"]]["single"] |= t["single"]
    cs[t["case"]]["group"]  |= t["group"]
ncase = len(cs)
nsin = sum(1 for v in cs.values() if v["single"])
ngrp = sum(1 for v in cs.values() if v["group"])
both = sum(1 for v in cs.values() if v["single"] and v["group"])
only_s = sum(1 for v in cs.values() if v["single"] and not v["group"])
only_g = sum(1 for v in cs.values() if v["group"] and not v["single"])

print("\n  ORDER LEVEL  (%d usable large orders)" % len(tests))
print("    single-order: size > prior OI      %4d of %4d orders (%4.1f%%)"
      % (sum(t['single'] for t in tests), len(tests), 100*sum(t['single'] for t in tests)/len(tests)))
print("    group: contract day vol > prior OI %4d of %4d orders (%4.1f%%)"
      % (sum(t['group'] for t in tests), len(tests), 100*sum(t['group'] for t in tests)/len(tests)))

print("\n  CASE LEVEL  (unit of observation = one stock, one event; %d cases carry a large order)" % ncase)
print("    fires SINGLE-ORDER   %3d of %3d cases (%4.1f%%)" % (nsin,ncase,100*nsin/ncase))
print("    fires GROUP          %3d of %3d cases (%4.1f%%)" % (ngrp,ncase,100*ngrp/ncase))
print("    fires BOTH           %3d" % both)
print("    SINGLE only          %3d   <- a whale the group screen misses" % only_s)
print("    GROUP only           %3d   <- dispersed size the whale screen misses" % only_g)

# ---- labels ----------------------------------------------------------------
def lab(g):
    if g is None: return "?"
    if g >= 10: return "UP10"
    if g >= 3:  return "UP_SOME"
    if g > -3:  return "FLAT"
    if g > -10: return "DN_SOME"
    return "DOWN10"
L = ["UP10","UP_SOME","FLAT","DN_SOME","DOWN10"]
sealed = {(c["sym"],c["anchor"]):c for c in json.load(open(H/"BATCH1_sealed.json"))}
pool = defaultdict(int)
for k in sealed: pool[lab(f(sealed[k].get("gap"),None) if sealed[k].get("gap") is not None else None)] += 1

print("\n  LABEL BREAKDOWN of the cases that fire")
print("    %-14s%8s%10s%10s" % ("label","in 96","SINGLE","GROUP"))
for l in L:
    a = sum(1 for c,v in cs.items() if v["single"] and lab(f(sealed.get(c,{}).get("gap"),None)
            if sealed.get(c,{}).get("gap") is not None else None)==l)
    b = sum(1 for c,v in cs.items() if v["group"] and lab(f(sealed.get(c,{}).get("gap"),None)
            if sealed.get(c,{}).get("gap") is not None else None)==l)
    print("    %-14s%8d%10d%10d" % (l,pool[l],a,b))
print("\n    NOTE the 96-case pool holds %d UP10 and %d DOWN10, so neither column"
      % (pool["UP10"],pool["DOWN10"]))
print("    can measure the >=10%% labels. Read UP_SOME vs FLAT only.")

# ---- how far past prior OI -------------------------------------------------
rs = [t["size"]/t["prior"] for t in tests if t["prior"]>0]
print("\n  size / prior OI  (>1.0 = provably opening)")
print("    median %.2f   p75 %.2f   p90 %.2f   max %.2f"
      % (st.median(rs), sorted(rs)[int(.75*len(rs))], sorted(rs)[int(.90*len(rs))], max(rs)))
print("\n  TOP 10 single-order fires (expiry + spot are in the tape, shown by contract)")
print("    %-6s%-12s%-5s%9s%9s%9s%9s" % ("sym","anchor","side","size","priorOI","x","prem$"))
for t in sorted([x for x in tests if x["single"]], key=lambda x:-x["size"]/x["prior"])[:10]:
    print("    %-6s%-12s%-5s%9.0f%9.0f%9.2f%9s"
          % (t["case"][0],t["case"][1],t["side"],t["size"],t["prior"],
             t["size"]/t["prior"], f"{t['prem']:,.0f}"))
