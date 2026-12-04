"""The same lean measurement across every UP10 case in the 15-case rehearsal set.

For each case: pick the suspected OTM call strike (largest OUTRIGHT OPENING
order among OTM calls, chosen without reference to the outcome), then sign
every order >= $5k premium in that strike against the quote prevailing at it.

The user, 2026-11-08: "We do care relatively large only, the rest is noise.
Informed will not bother buying only 2K of calls to make 8K. But >5K may be
real informed."  So the $5k floor is the economic filter, not a convenience.

Crosses ('c') and price-improvement auctions ('a') are reported SEPARATELY:
neither has an aggressor. A cross is pre-arranged between two customers; an
auction is a customer order exposed to responders. Lifting an offer is a
different act and only the remaining codes represent it.

lean = (price - mid) / (ask - mid):  +1 at the ask, -1 at the bid.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, datetime as _dt, pathlib, statistics as st, sys
from collections import defaultdict
from ib_insync import IB, Option

H = pathlib.Path(SPOOR_HOME)
CX = {"f","g","i","j","o","h","p"}          # multi-leg / tied / covered
NOAGG = {"c","a"}                            # no aggressor exists
MINPREM = float(sys.argv[1]) if len(sys.argv) > 1 else 5000.0
# arg2: which arm. "UP10" (default) uses the 15-case rehearsal tapes.
# "FLAT" uses the collected SCHEDULED cases from TEST328 - same segment
# (earnings), which R18 requires: a control drawn from the other segment
# would make the comparison meaningless.
ARM = sys.argv[2] if len(sys.argv) > 2 else "UP10"

def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 else e
def d2(d):  return "%s-%s-%s" % (d[:4],d[4:6],d[6:8]) if len(d)==8 else d

OI = defaultdict(dict)
for of in ("oi15.csv","oi_exact.csv"):
    try: rdr = list(csv.DictReader(open(H/of)))
    except FileNotFoundError: continue
    for r in rdr:
        ex = r.get("expiry","")
        k = (r["sym"], ex[:10] if "-" in ex else iso(ex), f(r["strike"]), r["side"])
        oi = f(r.get("open_interest"), -1)
        d = r.get("date","")
        if oi > 0: OI[k][d if "-" in d else d2(d)] = oi

tape = defaultdict(list); gapof = {}
if ARM == "UP10":
    SRC = ["ticks_set.csv"]
    for r in csv.DictReader(open(H/"ticks_set.csv")):
        tape[(r["sym"], r["anchor"])].append(r)
        gapof[(r["sym"], r["anchor"])] = f(r.get("gap"))
    cases = sorted([k for k, g in gapof.items() if g >= 10], key=lambda k: -gapof[k])
else:
    import json as _j
    T = {(c["sym"], c["anchor"]): f(c.get("gap")) for c in _j.load(open(H/"TEST328_sealed.json"))}
    for t in ("p1_ticks.csv","p2_ticks.csv","p3_ticks.csv","p4_ticks.csv"):
        try:
            for r in csv.DictReader(open(H/t)):
                k = (r["sym"], r["anchor"])
                if k in T:
                    tape[k].append(r); gapof[k] = T[k]
        except FileNotFoundError: pass
    cases = sorted([k for k, g in gapof.items() if -3 < g < 3],
                   key=lambda k: -len(tape[k]))
print("  ARM=%s  %d cases: %s"
      % (ARM, len(cases), ", ".join("%s %+.1f%%" % (k[0], gapof[k]) for k in cases[:12])), flush=True)

ib = IB()
for i in range(1, 12):
    try:
        ib.connect("127.0.0.1", 7497, clientId=280+i, readonly=True, timeout=40); break
    except Exception: ib.sleep(10)
else: raise SystemExit("  could not connect")

summary = []
for case in cases:
    SYM, ANC = case
    rs = tape[case]
    orders = defaultdict(lambda: {"prem":0.0,"size":0.0,"cond":set(),"px":0.0,"spot":0.0,"otm":None})
    for r in rs:
        if r["side"] != "C": continue
        k = (r["date"], r["ts"], r["expiry"], f(r["strike"]))
        d = orders[k]
        d["prem"] += f(r["prem"]); d["size"] += f(r["size"])
        d["cond"].add(r["cond"]); d["px"] = f(r["price"])
        sp = f(r.get("spot_at_trade"))
        if sp > 0:
            d["spot"] = sp; d["otm"] = 100*(f(r["strike"])/sp - 1)
    # EVERY OTM CALL STRIKE, not one "suspected" strike. Restricting to the
    # strike carrying the largest order threw away most of the evidence (GPN:
    # 1 order kept of 17) and the choice of strike was itself arbitrary.
    want = {}
    for k, v in orders.items():
        date, ts, exp, strike = k
        if v["cond"] & CX: continue                      # multi-leg / tied / covered
        if v["otm"] is None or v["otm"] <= 0: continue   # OTM calls only
        if v["prem"] < MINPREM: continue                 # the economic floor
        ser = OI.get((SYM, iso(exp), strike, "C"), {}); dd = d2(date)
        prior = ser.get(dd); later = sorted(x for x in ser if x > dd)
        if prior is None or not later or ser[later[0]] - prior <= 0: continue  # opening
        want[k] = v
    if not want:
        print("\n  %-6s %+.1f%%  no outright opening OTM call order >= $%s"
              % (SYM, gapof[case], f"{MINPREM:,.0f}"), flush=True)
        continue
    nst = len({(k[2], k[3]) for k in want})
    print("\n  %-6s %+.1f%%   %d orders >= $%s across %d OTM call strikes"
          % (SYM, gapof[case], len(want), f"{MINPREM:,.0f}", nst), flush=True)
    qcache = {}
    def qual(exp, strike):
        if (exp, strike) not in qcache:
            try:
                z = ib.qualifyContracts(Option(SYM, exp, float(strike), "C", "SMART",
                                               currency="USD", multiplier="100"))
                qcache[(exp, strike)] = z[0] if z else None
            except Exception:
                qcache[(exp, strike)] = None
        return qcache[(exp, strike)]
    got = []
    for k, v in sorted(want.items()):
        date, ts, exp, strike = k
        c = qual(exp, strike)
        if c is None: continue
        try:
            end = _dt.datetime.fromisoformat(ts).astimezone(_dt.timezone.utc).strftime("%Y%m%d-%H:%M:%S")
            ba = ib.reqHistoricalTicks(c, "", end, 10, "BID_ASK", useRth=True) or []
            ba = [x for x in ba if x.time.isoformat() <= ts]
            if not ba: continue
            t = ba[-1]; b, a = t.priceBid, t.priceAsk
            if not (b and a and a > b): continue
            mid = (a+b)/2.0; half = (a-b)/2.0
            got.append(dict(size=v["size"], prem=v["prem"], lean=(v["px"]-mid)/half,
                            cond=v["cond"], px=v["px"], bid=b, ask=a,
                            strike=strike, otm=v["otm"]))
        except Exception: continue
    if not got:
        print("    no quotes returned", flush=True); continue
    agg = [r for r in got if not (r["cond"] & NOAGG)]
    noa = [r for r in got if r["cond"] & NOAGG]
    for r in sorted(got, key=lambda x: -x["prem"]):
        tag = "cross/auction" if (r["cond"] & NOAGG) else ("BOUGHT" if r["lean"] > 0 else ("at mid" if r["lean"]==0 else "SOLD"))
        print("    %6.0f lots  $%-9s %6g C %4.1f%%OTM  %5.2f/%5.2f/%5.2f  lean %+5.2f  %-5s %s"
              % (r["size"], f"{r['prem']:,.0f}", r["strike"], r["otm"], r["bid"], r["px"],
                 r["ask"], r["lean"], ",".join(sorted(r["cond"])) or "''", tag), flush=True)
    if agg:
        m = st.mean([r["lean"] for r in agg]); ab = sum(1 for r in agg if r["lean"] > 0)
        print("    TRUE AGGRESSOR: %d orders, mean lean %+.2f, above mid %d of %d"
              % (len(agg), m, ab, len(agg)), flush=True)
        summary.append((SYM, gapof[case], len(agg), m, ab, len(noa)))
    else:
        print("    TRUE AGGRESSOR: none (all crosses/auctions)", flush=True)
        summary.append((SYM, gapof[case], 0, None, 0, len(noa)))
ib.disconnect()

print("\n\n  SUMMARY — %s arm, suspected OTM call strike, orders >= $%s"
      % (ARM, f"{MINPREM:,.0f}"))
print("  %-7s%9s%10s%12s%14s%12s" % ("sym","gap","n aggr","mean lean","above mid","cross/auct"))
for s, g, n, m, ab, nc in summary:
    print("  %-7s%+8.1f%%%10d%12s%11s%12d"
          % (s, g, n, ("%+.2f" % m) if m is not None else "-", ("%d/%d" % (ab,n)) if n else "-", nc))
vals = [m for _, _, n, m, _, _ in summary if m is not None]
if vals:
    print("\n  across cases: mean of the per-case means %+.3f  (n=%d cases)"
          % (st.mean(vals), len(vals)))
    print("  cases leaning positive: %d of %d" % (sum(1 for v in vals if v > 0), len(vals)))
print("\n  a control arm is still required: if FLAT cases also lean positive,")
print("  this measures how calls trade, not what anyone knew.")
