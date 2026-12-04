"""Average position within the bid-ask for the suspected orders, UP10 vs FLAT.

The user, 2026-11-08: "Take a few that went up, and calculate the average
within BID-ASK on suspected trades. If it is closer to 1 we may know something."

lean = (price - mid) / (ask - mid):  +1 at the ask (aggressor went LONG),
-1 at the bid (aggressor went SHORT), 0 at the midpoint.

A control arm is mandatory. If UP10 orders lean +0.6 and FLAT orders also lean
+0.6, the measure says nothing - calls simply trade near the offer. Only the
DIFFERENCE counts.

Suspected order = outright (not exchange-flagged multi-leg), call, opening
(OI rose in that contract), >= $25k premium. Top N per case by premium.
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
TOPN = int(sys.argv[1]) if len(sys.argv) > 1 else 2
CX = {"f", "g", "i", "j", "o", "h", "p"}

def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4], e[4:6], e[6:8]) if len(e) == 8 else e
def d2(d):  return "%s-%s-%s" % (d[:4], d[4:6], d[6:8]) if len(d) == 8 else d

sealed = {(c["sym"], c["anchor"]): c for c in json.load(open(H/"PLAY148_sealed.json"))}
OI = defaultdict(dict)
for r in csv.DictReader(open(H/"oi_exact.csv")):
    oi = f(r["open_interest"], -1)
    if oi > 0:
        OI[(r["sym"], r["expiry"][:10], f(r["strike"]), r["side"])][r["date"]] = oi

orders = defaultdict(lambda: {"prem": 0.0, "size": 0.0, "cond": set(), "px": 0.0})
for t in ("batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv","p3_ticks.csv","p4_ticks.csv"):
    try: rows = list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        if r["side"] != "C": continue
        k = (r["sym"], r["anchor"], r["date"], r["ts"], r["expiry"], r["strike"])
        d = orders[k]
        d["prem"] += f(r["prem"]); d["size"] += f(r["size"])
        d["cond"].add(r["cond"]); d["px"] = f(r["price"])

bycase = defaultdict(list)
for k, v in orders.items():
    sym, anch, date, ts, exp, strike = k
    if v["prem"] < 25000 or (v["cond"] & CX): continue
    ser = OI.get((sym, iso(exp), f(strike), "C"), {})
    dd = d2(date)
    prior = ser.get(dd)
    later = sorted(x for x in ser if x > dd)
    if prior is None or not later or ser[later[0]] - prior <= 0: continue   # must be OPENING
    bycase[(sym, anch)].append(dict(k=k, **v))

def arm(c):
    g = f(c.get("gap"))
    return "UP10" if g >= 10 else ("FLAT" if -3 < g < 3 else None)

work = []
for case, lst in bycase.items():
    a = arm(sealed.get(case, {}))
    if a is None: continue
    for v in sorted(lst, key=lambda x: -x["prem"])[:TOPN]:
        work.append((a, case, v))
nu = sum(1 for a, _, _ in work if a == "UP10")
print("  %d suspected orders: %d from UP10 cases, %d from FLAT" % (len(work), nu, len(work)-nu), flush=True)

ib = IB()
for i in range(1, 10):
    try:
        ib.connect("127.0.0.1", 7497, clientId=240+i, readonly=True, timeout=40); break
    except Exception:
        ib.sleep(15)
else:
    raise SystemExit("  could not connect to IB")

cache = {}
def contract(sym, exp, strike):
    key = (sym, exp, strike)
    if key not in cache:
        try:
            q = ib.qualifyContracts(Option(sym, exp, float(strike), "C", "SMART",
                                           currency="USD", multiplier="100"))
            cache[key] = q[0] if q else None
        except Exception:
            cache[key] = None
    return cache[key]

res = defaultdict(list)
rows_out = []
for i, (a, case, v) in enumerate(work, 1):
    sym, anch, date, ts, exp, strike = v["k"]
    c = contract(sym, exp, strike)
    if c is None: continue
    try:
        end = _dt.datetime.fromisoformat(ts).astimezone(_dt.timezone.utc).strftime("%Y%m%d-%H:%M:%S")
        ba = ib.reqHistoricalTicks(c, "", end, 10, "BID_ASK", useRth=True) or []
        ba = [x for x in ba if x.time.isoformat() <= ts]
        if not ba: continue
        q = ba[-1]; b, k = q.priceBid, q.priceAsk
        if not (b and k and k > b): continue
        mid = (k + b) / 2.0; half = (k - b) / 2.0
        lean = (v["px"] - mid) / half
        res[a].append(lean)
        rows_out.append((a, sym, anch, v["size"], v["prem"], b, v["px"], k, lean))
    except Exception:
        continue
    if i % 20 == 0: print("    %d/%d" % (i, len(work)), flush=True)
ib.disconnect()

print("\n  LEAN WITHIN THE BID-ASK  (+1 = aggressor went LONG at the ask)")
print("  %-8s%7s%10s%10s%10s%12s" % ("arm", "n", "mean", "median", "share>0", "share>=0.9"))
for a in ("UP10", "FLAT"):
    v = res[a]
    if not v: continue
    print("  %-8s%7d%10.3f%10.3f%9.0f%%%11.0f%%"
          % (a, len(v), st.mean(v), st.median(v),
             100*sum(1 for x in v if x > 0)/len(v),
             100*sum(1 for x in v if x >= 0.9)/len(v)))
if res["UP10"] and res["FLAT"]:
    d = st.mean(res["UP10"]) - st.mean(res["FLAT"])
    print("\n  UP10 minus FLAT: %+.3f" % d)
    import random
    rnd = random.Random(3); allv = res["UP10"] + res["FLAT"]; n = len(res["UP10"]); perm = []
    for _ in range(4000):
        rnd.shuffle(allv)
        perm.append(abs(st.mean(allv[:n]) - st.mean(allv[n:])))
    perm.sort()
    pv = (sum(1 for x in perm if x >= abs(d)) + 1) / (len(perm) + 1)
    print("  permuted |difference|: median %.3f / 95th %.3f   p = %.4f"
          % (st.median(perm), perm[int(.95*len(perm))], pv))
print("\n  the biggest UP10 orders:")
print("  %-6s%-12s%8s%12s%8s%8s%8s%8s" % ("sym","anchor","lots","premium","bid","px","ask","lean"))
for a, sym, anch, sz, pm, b, px, k, ln in sorted([r for r in rows_out if r[0]=="UP10"], key=lambda r:-r[4])[:12]:
    print("  %-6s%-12s%8.0f%12s%8.2f%8.2f%8.2f%8.2f" % (sym, anch, sz, f"{pm:,.0f}", b, px, k, ln))
