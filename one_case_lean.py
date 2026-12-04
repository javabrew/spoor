"""ONE UP10 case, ONE suspected OTM call strike, every trade signed against the
quote that prevailed at it.

The user, 2026-11-08: "Take a single UP10 and analyze a OTM call strike for
closeness to the ask ... Select the strike that we suspect ... Use codes also,
exclude covered calls."

THE SUSPECTED STRIKE is chosen without reference to the outcome: among OTM
calls whose open interest ROSE, take the one carrying the largest single
outright order.

COVERED CALLS AND OTHER TIED STRUCTURE ARE EXCLUDED BY THE EXCHANGE FLAG, not
by inference. A covered call is an option+stock package and prints with code
'o' (electronic cross) or 'p' (block tied-hedge on the floor). Those, plus the
option-only complex codes f, g, i, j, h, are dropped.

lean = (price - mid) / (ask - mid):  +1 at the ask, -1 at the bid, 0 at mid.

Usage: python3.12 one_case_lean.py [SYM] [ANCHOR]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, datetime as _dt, json, pathlib, statistics as st, sys
from collections import defaultdict
from ib_insync import IB, Option

H = pathlib.Path(SPOOR_HOME)
CX = {"f", "g", "i", "j", "o", "h", "p"}      # multi-leg / tied-hedge / covered
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4], e[4:6], e[6:8]) if len(e) == 8 else e
def d2(d):  return "%s-%s-%s" % (d[:4], d[4:6], d[6:8]) if len(d) == 8 else d

TAPEFILES = ["ticks_set.csv","batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv",
             "p3_ticks.csv","p4_ticks.csv"]
OIFILES   = ["oi_exact.csv","oi15.csv"]
sealed = {}
for _f in ("PLAY148_sealed.json","PLAY148_sealed.json"):
    try:
        for c in json.load(open(H/_f)): sealed[(c["sym"], c["anchor"])] = c
    except Exception: pass
SYM = sys.argv[1] if len(sys.argv) > 1 else None
ANC = sys.argv[2] if len(sys.argv) > 2 else None

OI = defaultdict(dict); VOL = defaultdict(dict)
for _of in OIFILES:
    try: rdr = list(csv.DictReader(open(H/_of)))
    except FileNotFoundError: continue
    for r in rdr:
        ex = r.get("expiry","")
        k = (r["sym"], ex[:10] if "-" in ex else iso(ex), f(r["strike"]), r["side"])
        oi = f(r.get("open_interest"), -1)
        d = r.get("date","")
        d = d if "-" in d else d2(d)
        if oi > 0: OI[k][d] = oi
        if r.get("volume"): VOL[k][d] = f(r["volume"])

tape = defaultdict(list)
for t in TAPEFILES:
    try:
        for r in csv.DictReader(open(H/t)):
            tape[(r["sym"], r["anchor"])].append(r)
            if (r["sym"], r["anchor"]) not in sealed:
                sealed[(r["sym"], r["anchor"])] = {"gap": r.get("gap")}
    except FileNotFoundError: pass

if SYM is None:
    cands = [(k, f(c.get("gap"))) for k, c in sealed.items()
             if f(c.get("gap")) >= 10 and k in tape]
    cands.sort(key=lambda t: -t[1])
    SYM, ANC = cands[0][0]
case = (SYM, ANC)
gap = f(sealed.get(case, {}).get("gap"))
rs = tape.get(case, [])
print("  CASE  %s  anchor %s  gap %+.1f%%   %d prints in the tape"
      % (SYM, ANC, gap, len(rs)))

# --- pick the suspected strike: OTM call, OI rose, largest outright order ---
orders = defaultdict(lambda: {"prem":0.0,"size":0.0,"cond":set(),"px":0.0,"spot":0.0,"otm":None})
for r in rs:
    if r["side"] != "C": continue
    k = (r["date"], r["ts"], r["expiry"], f(r["strike"]))
    d = orders[k]
    d["prem"] += f(r["prem"]); d["size"] += f(r["size"])
    d["cond"].add(r["cond"]); d["px"] = f(r["price"])
    sp = f(r.get("spot_at_trade"))
    if sp > 0:
        d["spot"] = sp
        d["otm"] = 100*(f(r["strike"])/sp - 1)

best = None
for k, v in orders.items():
    date, ts, exp, strike = k
    if v["cond"] & CX: continue                  # covered / tied / multi-leg
    if v["otm"] is None or v["otm"] <= 0: continue   # OTM only
    ser = OI.get((SYM, iso(exp), strike, "C"), {}); dd = d2(date)
    prior = ser.get(dd); later = sorted(x for x in ser if x > dd)
    if prior is None or not later or ser[later[0]] - prior <= 0: continue  # opening
    if best is None or v["size"] > best[1]["size"]: best = (k, v)
if best is None:
    raise SystemExit("  no outright opening OTM call order in this case")
(bd, bts, bexp, bstrike), bv = best
print("  SUSPECTED STRIKE  %s %g call, spot %.2f at the trade = %.1f%% OTM"
      % (bexp, bstrike, bv["spot"], bv["otm"]))
print("  chosen as: largest OUTRIGHT OPENING order among OTM calls - no outcome used")
print("  that order: %.0f lots, $%s, codes %s"
      % (bv["size"], f"{bv['prem']:,.0f}", sorted(bv["cond"]) or ["''"]))

# --- every print in that strike, excluding covered/tied/multi-leg ---
prints = [r for r in rs if r["side"] == "C" and f(r["strike"]) == bstrike
          and r["expiry"] == bexp]
keep = [r for r in prints if r["cond"] not in CX]
drop = len(prints) - len(keep)
print("\n  %d prints in that strike; %d dropped as covered/tied/multi-leg; %d kept"
      % (len(prints), drop, len(keep)))
byinst = defaultdict(list)
for r in keep: byinst[(r["date"], r["ts"])].append(r)
print("  grouped into %d orders" % len(byinst))

ib = IB()
for i in range(1, 10):
    try:
        ib.connect("127.0.0.1", 7497, clientId=260+i, readonly=True, timeout=40); break
    except Exception: ib.sleep(12)
else: raise SystemExit("  could not connect to IB")
q = ib.qualifyContracts(Option(SYM, bexp, float(bstrike), "C", "SMART",
                               currency="USD", multiplier="100"))
if not q: raise SystemExit("  contract will not qualify")
c = q[0]

rows = []
for (date, ts), g in sorted(byinst.items()):
    sz = sum(f(x["size"]) for x in g); pm = sum(f(x["prem"]) for x in g)
    px = f(g[0]["price"])
    try:
        end = _dt.datetime.fromisoformat(ts).astimezone(_dt.timezone.utc).strftime("%Y%m%d-%H:%M:%S")
        ba = ib.reqHistoricalTicks(c, "", end, 10, "BID_ASK", useRth=True) or []
        ba = [x for x in ba if x.time.isoformat() <= ts]
        if not ba: continue
        t = ba[-1]; b, a = t.priceBid, t.priceAsk
        if not (b and a and a > b): continue
        mid = (a+b)/2.0; half = (a-b)/2.0
        rows.append(dict(date=date, ts=ts, size=sz, prem=pm, px=px, bid=b, ask=a,
                         lean=(px-mid)/half, cond=",".join(sorted({x["cond"] for x in g}))))
    except Exception:
        continue
ib.disconnect()

if not rows:
    raise SystemExit("  no quotes returned for this strike")
print("\n  EVERY ORDER IN THE SUSPECTED STRIKE, SIGNED")
print("  %-10s%-10s%8s%11s%8s%8s%8s%8s  %s"
      % ("date","time","lots","premium","bid","px","ask","lean","codes"))
for r in sorted(rows, key=lambda x: (x["date"], x["ts"])):
    print("  %-10s%-10s%8.0f%11s%8.2f%8.2f%8.2f%8.2f  %s"
          % (r["date"], r["ts"][11:19], r["size"], f"{r['prem']:,.0f}",
             r["bid"], r["px"], r["ask"], r["lean"], r["cond"] or "''"))
L = [r["lean"] for r in rows]
W = sum(r["size"] for r in rows)
wl = sum(r["lean"]*r["size"] for r in rows)/W if W else 0
print("\n  orders signed            %d" % len(L))
print("  mean lean                %+.3f" % st.mean(L))
print("  median lean              %+.3f" % st.median(L))
print("  SIZE-WEIGHTED lean       %+.3f   <- the one that matters" % wl)
print("  at or near the ask (>=0.9)  %d of %d" % (sum(1 for x in L if x >= 0.9), len(L)))
print("  above the midpoint (>0)     %d of %d" % (sum(1 for x in L if x > 0), len(L)))
print("\n  +1 means the aggressor LIFTED THE OFFER - went long the call.")
print("  -1 means the aggressor HIT THE BID - went short it, i.e. wrote it.")
