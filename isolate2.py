"""H21 + H25 rebuilt on DEEP daily open interest.

The first version read OI from playground_orders.csv, which only records a
contract-day when one of OUR captured orders traded it - median 4 sessions per
contract, and ZERO prior sessions in 4 of 29 fires, where the "dormant" volume
clause passed vacuously.

DX_optcandle_perday_play.json has every session the contract existed: 749 contracts, 13,111
contract-days, median 17 sessions each, OI present on 93%. 4.2x more HISTORY - depth, not density. The value is in seeing
far enough BACK to say 'open interest sat at 16 for three weeks', which is a
statement about depth. Density would be intraday resolution, which we did not
buy and do not need here.

CHANGES FROM v1, all enabled by the deeper history:
  - the volume clause is DROPPED. It was nearly redundant with the OI clause,
    vacuous without prior sessions, and dependent on tape coverage rather than
    on a published figure. "Not traded" is a statement about attention;
    "nobody held it" is a statement about position, and the second is what we
    want - a contract can trade 867 lots and END LOWER on open interest if
    every print is a close, which is what LUNR did.
  - UNHELD is now tested over a real window: >= MIN_PRIOR consecutive sessions
    all showing OI <= UNHELD, so a one-session dip cannot qualify.
  - dOI is computed from the OI series itself, OI(d+1) - OI(d), not from the
    playground's per-order field.
  - HOLDS is checked at d+2 as agreed: d+1 says it opened, d+2 says it stuck.

H25 (nothing else in the chain offsets it) still reads the PUT side from the
playground, because only calls were pulled dense. That clause is therefore
weaker than the rest and is flagged in the output.

Usage: python3.12 isolate2.py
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

UNHELD    = 40     # contracts outstanding
MIN_PRIOR = 5      # consecutive prior sessions that must all be <= UNHELD
MIN_DOI   = 50     # a position, not a tick
HOLD      = 0.80   # OI at d+2 vs OI at d+1
MAXCONV   = 1.00   # ARITHMETIC, not a tuned threshold: open interest cannot
                   # rise by more than that session's VOLUME. A dOI above the
                   # day's volume is an OI/volume source mismatch, not a build
                   # ([[oi-lag-and-missing-data]] records the same on RTX -
                   # dOI 4,503 on 1 lot - with 94% of such rows at volume <= 5).
                   # Measured here: 4 of 23 fires were impossible, including
                   # DTM C130 at 148x, DLR C190 at 117x and VSAT C60 at 96x.
OFFSET    = 0.50   # H25: no other contract closing by this share, same session

CS = {(r["sym"], r["anchor"]): r for r in csv.DictReader(open(H + "playground_cases.csv"))}
mc = json.load(open(H + "mcap.json"))
INS = {c for c in CS if 1e9 <= mc.get(c[0], 0) <= 100e9}
D = json.load(open(H + "DX_optcandle_perday_play.json"))

# pre-anchor session list per case, from the equity series
eq = json.load(open(H + "broad_daily.json"))
PRE = {}
for c in INS:
    ser = eq.get(c[0], {})
    ds = sorted(x for x in ser if x < c[1])
    PRE[c] = set(ds[-10:])

# playground put dOI, for the H25 offset clause
putdoi = defaultdict(dict)
for r in csv.DictReader(open(H + "playground_orders.csv")):
    if r["is_anchor"] != "0" or r["side"] != "P": continue
    c = (r["sym"], r["anchor"])
    if c not in INS: continue
    d = f(r["doi"])
    if d is not None:
        putdoi[c].setdefault(r["date"], []).append(d)

def under(sym):
    body = sym[1:]; i = 0
    while i < len(body) and not body[i].isdigit(): i += 1
    return body[:i]

fires = []
for contract, ser in D.items():
    u = under(contract)
    oi = {d: v[1] for d, v in ser.items() if v[1] is not None}
    vols = {d: v[0] for d, v in ser.items()}
    ds = sorted(oi)
    for c in (x for x in INS if x[0] == u):
        for i, d in enumerate(ds):
            if d not in PRE[c]: continue
            if i + 2 >= len(ds) or i < MIN_PRIOR: continue
            doi = oi[ds[i+1]] - oi[d]
            if doi < MIN_DOI: continue
            vol = vols.get(d)
            if vol is None or doi > MAXCONV * vol: continue   # arithmetic floor
            prior = [oi[x] for x in ds[i-MIN_PRIOR:i+1]]
            if max(prior) > UNHELD: continue              # persistently unheld
            if oi[ds[i+2]] < HOLD * oi[ds[i+1]]: continue  # it stuck
            off = False
            for pd, vs in putdoi.get(c, {}).items():
                if pd == d and any(v < -OFFSET * doi for v in vs): off = True
            if off: continue
            fires.append((c, contract, d, oi[d], doi, oi[ds[i+1]], oi[ds[i+2]], len(prior)))

print("H21 + H25 ON DENSE OI")
print("  UNHELD: open interest <= %d for %d consecutive prior sessions" % (UNHELD, MIN_PRIOR))
print("  BUILD:  dOI = OI(d+1) - OI(d) >= %d" % MIN_DOI)
print("  STUCK:  OI(d+2) >= %.0f%% of OI(d+1)" % (100*HOLD))
print("  H25:    no put closing by >= %.0f%% of the build same session"
      " (playground, weaker)\n" % (100*OFFSET))
cases = {x[0] for x in fires}
bc = Counter(CS[c]["segment"] for c in INS)
sc = Counter(CS[c]["segment"] for c in cases)
base = bc["UP10"]/len(INS)
print("  %d fires across %d of %d cases\n" % (len(fires), len(cases), len(INS)))
print("  %-10s %7s %8s %10s %11s %7s" % ("outcome","cases","of all","base","fired","lift"))
for s in ("UP10","UP_SOME","FLAT","DN_SOME","DOWN10"):
    b = bc[s]/len(INS); r_ = sc[s]/len(cases) if cases else 0
    print("  %-10s %7d %8d %9.1f%% %10.1f%% %6.2fx" % (s,sc[s],bc[s],100*b,100*r_,r_/b if b else 0))
up = sc["UP10"]+sc["UP_SOME"]; dn = sc["DOWN10"]+sc["DN_SOME"]
ub = (bc["UP10"]+bc["UP_SOME"])/len(INS); db = (bc["DOWN10"]+bc["DN_SOME"])/len(INS)
print("\n  up-outcomes  %d of %d = %.1f%%  vs %.1f%% base  (%.2fx)"
      % (up,len(cases),100*up/len(cases),100*ub,(up/len(cases))/ub))
print("  down-outcomes %d of %d = %.1f%%  vs %.1f%% base  (%.2fx)"
      % (dn,len(cases),100*dn/len(cases),100*db,(dn/len(cases))/db))
print("\n  THE FIRES")
print("  %-6s %-11s %-9s %-11s %-20s %7s %7s %8s %8s" %
      ("sym","anchor","outcome","build day","contract","OI(d)","dOI","OI d+1","OI d+2"))
for c, con, d, o0, doi, o1, o2, np_ in sorted(fires, key=lambda x: (CS[x[0]]["segment"], x[0][0])):
    print("  %-6s %-11s %-9s %-11s %-20s %7.0f %+7.0f %8.0f %8.0f"
          % (c[0], c[1], CS[c]["segment"], d, con, o0, doi, o1, o2))
