"""A COHESIVE DOWN DETECTOR — built on the one thing that separates a bearish
BET from protective BUYING.

The user, 2026-11-12: *"If you could build a cohesive DOWN fires realizing that
PUTS overall do not have a direction that would be great. We need that for
fires but also for filtering UP."*

THE PROBLEM. Puts carry no direction on their own. Measured across 14 DOWN10
cases, EIGHT have no opening put build at all - TTMI -27.5%, LKQ -22.5%,
FTNT -20.2%, ILMN -18.6%, TWLO, COIN, OII, ZWS, FTRE - several with over a
thousand orders in the case. Whatever precedes a crash, it is not somebody
accumulating puts. And the put wing is dominated by PROTECTIVE buying
([[wing-asymmetry]]), so "somebody bought puts" is usually insurance.

THE DISCRIMINATOR: DISTANCE. A hedge is bought where it defends the stock,
5-10% out. A strike 15-25% below spot does not defend anything - the payoff
only arrives in a disaster and the premium per unit of protection is terrible.
You would sell the stock instead. So a FAR-OTM put build is not insurance; it
is a position on a crash.

In the data that is exactly how the one real case separates:
    ENPH  P25 at -23% OTM, 1,446 lots, dOI +1,247, five sessions early,
          alongside a 784-lot LONG-tagged CALL build. Two camps. Bears won.
    everything else in the DOWN10 set sits in hedge range:
          RBLX -8% to +1%, FORM -3% to -9%, CHRW 0% to -12%, FFIV -1% to -13%

SIZE IS MEASURED IN CONTRACTS, NOT DOLLARS. A far-OTM put is cheap - ENPH's
1,446 lots cost about $58,000. A dollar floor would discard the whole
population by construction.

Isolation clauses are H21 and H25 as used on the call side.

Usage: python3.12 downfire.py [OTM_FLOOR]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, sys
from collections import defaultdict, Counter

H = _os.path.join(SPOOR_HOME, "")
def f(x, d=None):
    try: return float(x)
    except (TypeError, ValueError): return d

OTM = float(sys.argv[1]) if len(sys.argv) > 1 else 0.15   # beyond hedge range
MIN_DOI = 100          # contracts, not dollars
DORM_OI = 300          # a far-OTM line carries little OI even when alive
DORM_VOL = 100

CS = {(r["sym"], r["anchor"]): r for r in csv.DictReader(open(H + "playground_cases.csv"))}
mc = json.load(open(H + "mcap.json"))
INS = {c for c in CS if 1e9 <= mc.get(c[0], 0) <= 100e9}
R = [r for r in csv.DictReader(open(H + "playground_orders.csv")) if r["is_anchor"] == "0"]

CD = {}
for r in R:
    c = (r["sym"], r["anchor"])
    if c not in INS or r["side"] != "P": continue
    sp, k = f(r["spot_at_trade"]), f(r["strike"])
    if not sp or not k: continue
    if k / sp - 1 > -OTM: continue                      # must be FAR below spot
    key = ((c, r["expiry"], k), r["date"])
    cur = CD.setdefault(key, {"vol": f(r["contract_day_vol"]), "oi": f(r["oi_prior"]),
                              "doi": f(r["doi"]), "lots": 0.0, "prem": 0.0,
                              "sp": sp, "sb": int(f(r["sessions_before"], 0) or 0)})
    cur["lots"] += f(r["lots"], 0) or 0
    cur["prem"] += f(r["premium"], 0) or 0

bycon = defaultdict(dict)
for (k, d), v in CD.items(): bycon[k][d] = v

fires = []
for k, ser in bycon.items():
    case = k[0]; ds = sorted(ser)
    for i, d in enumerate(ds):
        v = ser[d]
        if v["doi"] is None or v["doi"] < MIN_DOI: continue
        if v["oi"] is None or v["oi"] > DORM_OI: continue
        prior = [ser[x]["vol"] for x in ds[:i] if ser[x]["vol"] is not None]
        if prior and sorted(prior)[len(prior)//2] > DORM_VOL: continue
        fires.append((case, k, d, v))

print("DOWN FIRES — far-OTM put positions, beyond hedge range")
print("  strike at least %.0f%% below spot · dOI >= %d contracts" % (100*OTM, MIN_DOI))
print("  dormant line: prior OI <= %d, median prior volume <= %d\n" % (DORM_OI, DORM_VOL))
cases = {x[0] for x in fires}
print("  %d fires across %d of %d cases\n" % (len(fires), len(cases), len(INS)))
bc = Counter(CS[c]["segment"] for c in INS)
sc = Counter(CS[c]["segment"] for c in cases)
print("  %-10s %7s %8s %10s %11s %7s" % ("outcome", "cases", "of all", "base rate", "fired rate", "lift"))
for s in ("UP10", "UP_SOME", "FLAT", "DN_SOME", "DOWN10"):
    b = bc[s]/len(INS); r_ = sc[s]/len(cases) if cases else 0
    print("  %-10s %7d %8d %9.1f%% %10.1f%% %6.2fx" % (s, sc[s], bc[s], 100*b, 100*r_, r_/b if b else 0))
print()
print("  THE FIRES")
print("  %-6s %-11s %-9s %-11s %-6s %-7s %6s %4s %7s %8s %9s" %
      ("sym", "anchor", "outcome", "date", "exp", "strike", "OTM%", "-ses", "lots", "dOI", "premium"))
for case, k, d, v in sorted(fires, key=lambda x: (CS[x[0]]["segment"], x[0][0])):
    print("  %-6s %-11s %-9s %-11s %-6s %-7g %+5.0f%% %4d %7.0f %8.0f %9s"
          % (case[0], case[1], CS[case]["segment"], d, k[1][5:], k[2],
             100*(k[2]/v["sp"]-1), v["sb"], v["lots"], v["doi"], "$%.0f" % v["prem"]))
