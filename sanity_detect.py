"""SANITY RUN of the frozen DORMANT LONG CALL detector on the 2026-11-17 working
set (CLEAN_SCHED_cases.csv: 113 clean, strictly scheduled, unsealed cases across
playground_orders.csv + playground_orders_b1t2.csv). Descriptive only - the user:
"I don't care if metrics are good or bad, just show some results".
Clauses and helpers are fire_orders.py's own (imported); only the inputs change.
Prints a clause-by-clause funnel so the run can be sanity-checked."""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, math, sys
from collections import defaultdict, Counter
sys.path.insert(0, SPOOR_HOME)
from fire_orders import _nd, _key, _iv, _phi, oi_cell_ok, MIN_PREM, MIN_LOTS, MIN_TOTAL, H
csv.field_size_limit(10**9)
POOL = {(r["sym"], r["anchor"]): r for r in csv.DictReader(open(H/"CLEAN_SCHED_cases.csv"))}
BREACH = {("AXGN", "2026-10-28"), ("KNSA", "2026-10-27")}
MC = json.load(open(H/"mcap.json")); B = 1e9
Q = {}
for r in csv.DictReader(open(H/"IB_nbbo_perorder_oct26.csv")):
    Q[_key(r["sym"], r["date"], r["ts"], r["expiry"], r["strike"], r["side"])] = r.get("aggr", "")
OI, VOL = defaultdict(dict), defaultdict(dict)
for fn in ("DX_optcandle_perday_oct26.csv", "b1_oi.csv", "t2_oi.csv"):
    for r in csv.DictReader(open(H/fn)):
        k = (r["under"], _nd(r["expiry"]), "%.2f" % float(r["strike"]), r["side"]); d = _nd(r["date"])
        try:
            o = float(r.get("open_interest") or "")
            if o > 0: OI[k].setdefault(d, o)
        except Exception: pass
        try: VOL[k].setdefault(d, float(r.get("volume") or ""))
        except Exception: pass
def f(r, k):
    try: return float(r.get(k, ""))
    except Exception: return None
funnel = Counter(); by = defaultdict(list); quoted_calls = Counter()
for fn in ("playground_orders.csv", "playground_orders_b1t2.csv"):
    for r in csv.DictReader(open(H/fn)):
        c = (r["sym"], r["anchor"])
        if c not in POOL or c in BREACH: continue
        if MC.get(c[0]) is not None and MC[c[0]] >= 100*B: funnel["x cap >= $100B"] += 1; continue
        if r.get("is_anchor") == "1": continue
        funnel["0 pre-anchor orders in pool"] += 1
        if r.get("side") != "C" or r.get("leg_type") != "SINGLE": continue
        funnel["a single-leg call"] += 1
        if (f(r, "premium") or 0) < MIN_PREM: continue
        lots = f(r, "lots") or 0
        if lots < MIN_LOTS: continue
        funnel["b >= $1,000 and >= 2 lots"] += 1
        q = Q.get(_key(r["sym"], r["date"], r["ts"], r["expiry"], r["strike"], r["side"]))
        if q: quoted_calls[fn] += 1
        if q != "LONG": continue
        funnel["c quote says LONG"] += 1
        ok = (r["sym"], _nd(r["expiry"]), "%.2f" % float(r["strike"]), r["side"]); s = OI.get(ok)
        if not s: continue
        ds = sorted(s); d = _nd(r["date"])
        if d not in s: continue
        i = ds.index(d)
        if i + 1 >= len(ds) or ds[i + 1] >= r["anchor"]: continue
        pri = [s[ds[j]] for j in range(max(0, i - 5), i)]
        if len(pri) < 5: continue
        funnel["   OI series readable"] += 1
        doi = s[ds[i + 1]] - s[d]
        if oi_cell_ok(doi, VOL.get(ok, {}).get(d), s[d]) is not True: continue
        funnel["   OI consistency gate"] += 1
        if not (all(x <= 40 for x in pri) and s[d] <= 40): continue
        funnel["e dormant (OI <= 40, 5 priors + own stamp)"] += 1
        if not doi >= lots: continue
        funnel["d not closed (dOI >= own lots)"] += 1
        S_, px_ = f(r, "spot_at_trade"), f(r, "price")
        if not S_ or not px_: continue
        K_ = float(r["strike"]); T_ = max((f(r, "dte") or 30)/365.0, 1/365.0)
        iv_ = _iv(S_, K_, T_, px_)
        if iv_ is None: continue
        dl_ = _phi((math.log(S_/K_) + (0.04 + iv_*iv_/2)*T_) / (iv_*math.sqrt(T_)))
        if not (0.25 <= dl_ <= 0.65): continue
        funnel["f delta 0.25-0.65"] += 1
        by[c].append(dict(file=fn, sym=r["sym"], anchor=r["anchor"], ts=r["ts"], expiry=_nd(r["expiry"]),
                          strike=K_, spot=S_, lots=lots, premium=f(r, "premium"), doi=doi, oi=s[d], delta=dl_))
fires = {c: v for c, v in by.items() if sum(x["premium"] for x in v) >= MIN_TOTAL}
print("CLAUSE FUNNEL (orders surviving, cumulative)")
for k in sorted(funnel): print("  %-44s %8d" % (k, funnel[k]))
print("  orders with ANY IB quote, among calls passing b:", dict(quoted_calls))
seg = lambda c: POOL[c]["segment"]
base = Counter(seg(c) for c in POOL); fs = Counter(seg(c) for c in fires)
print("\nPOOL %d cases %s" % (len(POOL), dict(base)))
print("FIRES %d cases on %d anchor dates %s" % (len(fires), len({c[1] for c in fires}), dict(fs)))
for c in sorted(fires, key=lambda c: -float(POOL[c]["gap"])):
    o = fires[c][0]
    print("  %-5s anchor %s gap %+6.1f%% %-8s %-27s first fire %s  K %-7g spot %-7.2f lots %4.0f $%-7.0f dOI %+5.0f OI %3.0f  (%d firing orders)"
          % (c[0], c[1], float(POOL[c]["gap"]), seg(c), POOL[c]["orders_file"], o["ts"][:16], o["strike"], o["spot"],
             o["lots"], o["premium"], o["doi"], o["oi"], len(fires[c])))
for fn in ("playground_orders.csv", "playground_orders_b1t2.csv"):
    p = [c for c in POOL if POOL[c]["orders_file"] == fn]; fi = [c for c in fires if POOL[c]["orders_file"] == fn]
    print("  %-28s pool %3d  fires %2d  UP10 among fires %d  (UP10 in pool %d = %.0f%%)"
          % (fn, len(p), len(fi), sum(seg(c) == "UP10" for c in fi), sum(seg(c) == "UP10" for c in p),
             100*sum(seg(c) == "UP10" for c in p)/max(len(p), 1)))
