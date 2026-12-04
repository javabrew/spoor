"""RE-SCORE WITH THE STATED SIGNED SPLIT, replacing clause c.

Amendment 29p. Clause c (aggr == LONG from a reconstructed NBBO) can sign only
48 of 257 qualifying orders: 137 were never quoted and 72 printed INSIDE the
spread, where position-in-spread is a measured direction null (29o). The daily
candle's bid_volume / ask_volume is the STATED aggressor split and covers all
257.

PRE-REGISTERED BEFORE THE DATA LANDED - these choices are declared here so they
cannot be fitted afterwards:

  c'. SIGNED DAY   On the order's contract-day:
                     ask_volume > bid_volume          (the day was net BOUGHT)
                   AND our qualifying orders are >= SHARE of that day's volume,
                   so the split is attributable to us. SHARE is reported at
                   0.50 and 0.70 - 0.50 because it is the bare majority and
                   0.70 because it was the figure quoted in 29p. BOTH are
                   reported; neither is selected after the fact.

  Everything else frozen: single-leg call, $1,000/order, >=2 lots, dOI >= own
  lots with d+1 before the anchor, dormancy <=40 on 5 prior stamps, the
  two-sided OI gate, delta 0.25-0.65 at the trade, case total >= $1,000.

  THE DENOMINATOR is the full risk set. Unlike clause c this requires no quote,
  so there is no coverage selection to condition on - that is the whole point.

  CEILING TEST on the declared grid, 2,000 within-risk-set label shuffles.

  THE QUESTION THIS ANSWERS: do the four crash cases clause c excluded -
  COIN -10.7%, FTNT -20.2%, FORM -11.9%, FFIV -20.6% - FIRE once they can be
  signed? If they do, the DOWN10-zero property was epistemic and the rule is
  materially worse than today's figures. If they do not, it was substantive.

Usage: python3.12 rescore_signed.py [candle_file]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, math, pathlib, random, statistics as st, sys
from collections import defaultdict, Counter
sys.path.insert(0, SPOOR_HOME)
from thin_def import oi_cell_ok

H = pathlib.Path(SPOOR_HOME)
CAND = H / (sys.argv[1] if len(sys.argv) > 1 else "DX_optcandle_perday_oct26.refetch.csv")
BREACHED = {("KNSA", "2026-10-27"), ("AXGN", "2026-10-28")}
SHARES = (0.50, 0.70)
CRASH = {"COIN", "FTNT", "FORM", "FFIV"}

def nd(s):
    s = (s or "").strip()
    return "%s-%s-%s" % (s[:4], s[4:6], s[6:8]) if len(s) == 8 and s.isdigit() else s

def f(d, k):
    try: return float(d[k])
    except Exception: return None

def Phi(x): return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

def bs(S, K, T, iv, r=0.04):
    if iv <= 0: return max(S - K, 0.0)
    d1 = (math.log(S / K) + (r + iv * iv / 2) * T) / (iv * math.sqrt(T))
    return S * Phi(d1) - K * math.exp(-r * T) * Phi(d1 - iv * math.sqrt(T))

def ivp(S, K, T, px):
    if bs(S, K, T, 5.0) < px or bs(S, K, T, 1e-4) > px: return None
    lo, hi = 1e-4, 5.0
    for _ in range(60):
        m = (lo + hi) / 2
        if bs(S, K, T, m) < px: lo = m
        else: hi = m
    return (lo + hi) / 2

OI, VOL, BV, AV = (defaultdict(dict) for _ in range(4))
have_split = 0; rows_pos = 0
for r in csv.DictReader(CAND.open()):
    if r["side"] != "C": continue
    k = (r["under"], nd(r["expiry"]), "%.2f" % float(r["strike"])); d = nd(r["date"])
    try:
        o = float(r.get("open_interest") or "")
        if o > 0: OI[k][d] = o
    except Exception: pass
    v = f(r, "volume")
    if v is not None: VOL[k][d] = v
    bv, av = f(r, "bid_volume"), f(r, "ask_volume")
    if v and v > 0:
        rows_pos += 1
        if bv is not None and av is not None:
            BV[k][d] = bv; AV[k][d] = av; have_split += 1
print("  %s" % CAND.name)
print("  call rows with volume>0: %d ; with a stated split: %d (%.0f%%)\n"
      % (rows_pos, have_split, 100 * have_split / rows_pos if rows_pos else 0))

cases = {}
for r in csv.DictReader((H / "playground_cases.csv").open()):
    if r["scheduled"] != "yes" or (r["sym"], r["anchor"]) in BREACHED: continue
    try: g = float(r["gap"])
    except Exception: continue
    cases[(r["sym"], r["anchor"])] = (r["segment"], g)

# one pass: every order passing a,b1,b2,d,e,f,gate -> keyed by contract-day
risk = set(); cell = defaultdict(lambda: {"lots": 0.0, "prem": 0.0, "case": None, "n": 0})
for r in csv.DictReader((H / "playground_orders.csv").open()):
    ck = (r["sym"], r["anchor"])
    if ck not in cases: continue
    if r.get("side") != "C" or r.get("leg_type") != "SINGLE": continue
    k = (r["sym"], nd(r["expiry"]), "%.2f" % float(r["strike"])); s = OI.get(k)
    if not s: continue
    ds = sorted(s); d = nd(r["date"])
    if d not in s: continue
    i = ds.index(d)
    if i + 1 >= len(ds) or ds[i + 1] >= r["anchor"]: continue
    doi = s[ds[i + 1]] - s[d]
    if oi_cell_ok(doi, VOL.get(k, {}).get(d), s[d]) is not True: continue
    pri = [s[ds[j]] for j in range(max(0, i - 5), i)]
    if len(pri) < 5: continue
    risk.add(ck)
    if max(pri) > 40: continue
    lots = f(r, "lots") or 0.0; prem = f(r, "premium") or 0.0
    if prem < 1000 or lots < 2 or doi < lots: continue
    S = f(r, "spot_at_trade"); px = f(r, "price"); K = float(r["strike"])
    T = max((f(r, "dte") or 30) / 365.0, 1 / 365.0)
    if not S or not px: continue
    iv = ivp(S, K, T, px)
    if not iv: continue
    dl = Phi((math.log(S / K) + (0.04 + iv * iv / 2) * T) / (iv * math.sqrt(T)))
    if not (0.25 <= dl <= 0.65): continue
    e = cell[(k, d)]; e["lots"] += lots; e["prem"] += prem; e["case"] = ck; e["n"] += 1

N = len(risk); K2 = sum(1 for c in risk if cases[c][0] == "UP10")
print("  risk set %d cases, %d UP10 = %.1f%% base rate" % (N, K2, 100 * K2 / N))
print("  %d contract-days carry a qualifying order\n" % len(cell))

def fires(share):
    tot = defaultdict(float); why = defaultdict(list)
    for (k, d), e in cell.items():
        v = VOL.get(k, {}).get(d); bv = BV.get(k, {}).get(d); av = AV.get(k, {}).get(d)
        if not v or v <= 0 or bv is None or av is None:
            why[e["case"]].append((k[2], d, "no split")); continue
        sh = min(e["lots"] / v, 1.0)
        if sh < share:
            why[e["case"]].append((k[2], d, "share %.0f%%" % (100 * sh))); continue
        if av <= bv:
            why[e["case"]].append((k[2], d, "net SOLD %.0f/%.0f" % (av, bv))); continue
        tot[e["case"]] += e["prem"]
        why[e["case"]].append((k[2], d, "BOUGHT %.0f/%.0f sh %.0f%%" % (av, bv, 100 * sh)))
    return {c for c, p in tot.items() if p >= 1000}, why

def hyp(n, k):
    if n == 0: return 1.0
    return sum(math.comb(K2, i) * math.comb(N - K2, n - i)
               for i in range(k, min(K2, n) + 1)) / math.comb(N, n)

BANDS = ["UP10", "UP_SOME", "FLAT", "DN_SOME", "DOWN10"]
res = {}
print("  %-26s %6s %6s %6s %6s %6s %7s %7s %8s"
      % ("clause c' (share floor)", "fires", "UP10", "UP_S", "FLAT", "DN_S", "DOWN10", "lift", "p"))
for share in SHARES:
    F, why = fires(share); res[share] = (F, why)
    c = Counter(cases[x][0] for x in F); n = len(F); k = c["UP10"]
    print("  %-26s %6d %6d %6d %6d %6d %7d %7s %8.4f"
          % ("ask>bid AND share >= %.0f%%" % (100 * share), n, k, c["UP_SOME"],
             c["FLAT"], c["DN_SOME"], c["DOWN10"],
             "%.2fx" % ((k / n) / (K2 / N)) if n else "-", hyp(n, k)))
print()
for share in SHARES:
    F, why = res[share]
    print("  FIRES at share >= %.0f%% (%d):" % (100 * share, len(F)))
    for x in sorted(F, key=lambda y: -cases[y][1]):
        print("    %-5s %s %-8s %+6.1f%%" % (x[0], x[1], cases[x][0], cases[x][1]))
    print()
print("  THE FOUR CRASH CASES - do they fire now?")
for share in SHARES:
    F, why = res[share]
    print("    share floor %.0f%%:" % (100 * share))
    for sym in sorted(CRASH):
        hits = [c for c in cases if c[0] == sym]
        for c in hits:
            fired = c in F
            print("      %-5s %s  %-8s %+6.1f%%  -> %s"
                  % (sym, c[1], cases[c][0], cases[c][1], "FIRES" if fired else "no"))
            for strike, d, reason in sorted(why.get(c, []))[:6]:
                print("          K%-8s %s  %s" % (strike, d, reason))
print()
print("  CEILING TEST, %d-cell declared grid, 2,000 within-risk-set shuffles" % len(SHARES))
rk = sorted(risk)
fs = {s: res[s][0] for s in SHARES}
def best(labset):
    b = 0.0
    for s in SHARES:
        fr = fs[s]
        if len(fr) < 8: continue
        b = max(b, sum(1 for c in fr if c in labset) / len(fr))
    return b
real = {c for c in rk if cases[c][0] == "UP10"}
rb = best(real)
random.seed(13)
draws = sorted(best(set(random.sample(rk, K2))) for _ in range(2000))
def q(p): return draws[int(p * (len(draws) - 1))]
print("    observed best-of-grid %.0f%%" % (100 * rb))
print("    shuffled: median %.0f%%  p90 %.0f%%  p95 %.0f%%  max %.0f%%   P(>=obs) = %.4f"
      % (100 * q(.5), 100 * q(.9), 100 * q(.95), 100 * max(draws),
         sum(1 for x in draws if x >= rb - 1e-12) / 2000.0))
