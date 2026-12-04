"""H21 + H25 — THE ISOLATED POSITION.

Not a magnitude detector. Every magnitude measure tried on 2026-11-12 was
satisfied by FLAT cases at equal or greater size. This one describes the
ABSENCE AROUND the event.

  H21  isolated in TIME     the contract was asleep before, and goes back to
                            sleep after, with open interest holding at the new
                            level rather than leaking away.
  H25  isolated in the CHAIN  nothing else in the name offsets it that session.
                            No roll, no spread leg, no adjustment.

The inference chain, which needs NEITHER the condition code (46% blank) nor the
aggressor (7.9% resolved):

    the contract was dormant          no position existed
    open interest appears             somebody opened
    nothing else in the chain moved   it is not a leg of anything  -> OUTRIGHT
    nobody wakes a dead strike to
      sell it                         the initiator is the BUYER   -> LONG CALL
    open interest holds               it is a position, not a roll

LOAD-BEARING ASSUMPTION, stated: "nobody wakes a dead strike to sell it" is a
behavioural claim, not a measurement. An overwriter rolling OUT could land in a
dormant line selling to open - which is exactly what the H25 clause catches,
since the roll leaves an offsetting close behind it.

Usage: python3.12 isolate.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, sys
from collections import defaultdict
from collections import Counter

H = _os.path.join(SPOOR_HOME, "")
def f(x, d=None):
    try: return float(x)
    except (TypeError, ValueError): return d

CS = {(r["sym"], r["anchor"]): r for r in csv.DictReader(open(H + "playground_cases.csv"))}
mc = json.load(open(H + "mcap.json"))
INS = {c for c in CS if 1e9 <= mc.get(c[0], 0) <= 100e9}
R = [r for r in csv.DictReader(open(H + "playground_orders.csv")) if r["is_anchor"] == "0"]

# per (case, contract, date): the contract-day facts
CD = {}
for r in R:
    c = (r["sym"], r["anchor"])
    if c not in INS: continue
    k = (c, r["expiry"], f(r["strike"]), r["side"])
    d = r["date"]
    cur = CD.setdefault((k, d), {"vol": f(r["contract_day_vol"]), "oi": f(r["oi_prior"]),
                                 "doi": f(r["doi"]), "prem": 0.0})
    cur["prem"] += f(r["premium"], 0) or 0

bycon = defaultdict(dict)
for (k, d), v in CD.items(): bycon[k][d] = v

DORM_OI   = 40     # contracts outstanding before the build
DORM_VOL  = 25     # median prior daily volume
MIN_DOI   = 50     # a position, not a tick
QUIET_AFT = 0.25   # later volume must be under this share of the build day
HOLD      = 0.80   # OI must stay at this share of its post-build level
OFFSET    = 0.50   # H25: no other contract closing by this share of the build

fires = []
for k, ser in bycon.items():
    case = k[0]
    ds = sorted(ser)
    for i, d in enumerate(ds):
        v = ser[d]
        if v["doi"] is None or v["doi"] < MIN_DOI: continue
        if v["oi"] is None or v["oi"] > DORM_OI: continue
        prior = [ser[x]["vol"] for x in ds[:i] if ser[x]["vol"] is not None]
        if prior and sorted(prior)[len(prior)//2] > DORM_VOL: continue
        bv = v["vol"] or 0
        if bv <= 0: continue
        # H21 after: later sessions quiet
        later = [ser[x]["vol"] or 0 for x in ds[i+1:]]
        if later and max(later) > QUIET_AFT * bv: continue
        # H21 hold: OI does not leak
        post = [ser[x]["oi"] for x in ds[i+1:] if ser[x]["oi"] is not None]
        newoi = v["oi"] + v["doi"]
        if post and min(post) < HOLD * newoi: continue
        # H25: nothing else in the chain offsets it that session
        off = False
        for k2, s2 in bycon.items():
            if k2[0] != case or k2 == k: continue
            w = s2.get(d)
            if w and w["doi"] is not None and w["doi"] < -OFFSET * v["doi"]:
                off = True; break
        if off: continue
        fires.append((case, k, d, v, bv, newoi))

print("H21 + H25 — THE ISOLATED POSITION")
print("  dormant: prior OI <= %d and median prior daily volume <= %d" % (DORM_OI, DORM_VOL))
print("  a position: dOI >= %d" % MIN_DOI)
print("  silence after: later volume <= %.0f%% of the build day" % (100*QUIET_AFT))
print("  OI holds: >= %.0f%% of its post-build level" % (100*HOLD))
print("  H25: no other contract in the name closes by >= %.0f%% of the build that session\n" % (100*OFFSET))

cal = [x for x in fires if x[1][3] == "C"]
put = [x for x in fires if x[1][3] == "P"]
print("  %d fires on CALLS across %d cases   (%d fires on puts, not used)" %
      (len(cal), len({x[0] for x in cal}), len(put)))
seg = Counter(CS[x[0]]["segment"] for x in cal)
cases = {x[0] for x in cal}
segc = Counter(CS[c]["segment"] for c in cases)
basec = Counter(CS[c]["segment"] for c in INS)
print()
print("  %-10s %8s %8s %9s %9s %8s" % ("outcome", "cases", "of all", "base rate", "fired rate", "lift"))
for s in ("UP10", "UP_SOME", "FLAT", "DN_SOME", "DOWN10"):
    b = basec[s] / len(INS)
    r_ = segc[s] / len(cases) if cases else 0
    print("  %-10s %8d %8d %8.1f%% %9.1f%% %7.2fx"
          % (s, segc[s], basec[s], 100*b, 100*r_, r_/b if b else 0))
print("  %-10s %8d %8d" % ("TOTAL", len(cases), len(INS)))
print()
print("  THE FIRES")
print("  %-6s %-11s %-8s %-11s %-6s %-7s %6s %7s %8s %9s" %
      ("sym", "anchor", "outcome", "build day", "exp", "strike", "OTM%", "dOI", "prior OI", "premium"))
for case, k, d, v, bv, newoi in sorted(cal, key=lambda x: (CS[x[0]]["segment"], x[0][0])):
    sp = None
    for r in R:
        if (r["sym"], r["anchor"]) == case and r["date"] == d and f(r["strike"]) == k[2]:
            sp = f(r["spot_at_trade"]); break
    print("  %-6s %-11s %-8s %-11s %-6s %-7g %+5.1f%% %7.0f %8.0f %9s"
          % (case[0], case[1], CS[case]["segment"], d, k[1][5:], k[2],
             100*(k[2]/sp-1) if sp else 0, v["doi"], v["oi"], "$%.0f" % v["prem"]))
