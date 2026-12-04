"""THE firing orders of the frozen config, derived - never hand-typed.

Written 2026-11-14 after a hand-typed fire table produced an impossible row (FTAI
reading dOI +3 against a lots-21 requirement, i.e. a case that could not have fired).
Every downstream script imports this instead of restating dates and strikes.

Config: per-order premium >= $1,000, lots >= 2, case total >= $1,000, single-leg call,
delta 0.25-0.65 at the trade, both OI bounds via thin_def.oi_cell_ok,
quote says LONG, dOI >= own lots with d+1 strictly pre-anchor, dormant (OI <= 40 on the 5 prior present sessions AND on the
signal day's own stamp - Amendment 29x), and the consistency gate |dOI| <= that session's volume.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, math, pathlib, sys
sys.path.insert(0, SPOOR_HOME)
# AMENDMENT 29y: thin_def exists so a filter is never enforced in two places and
# changed in one. This file was not importing it and carried only HALF the OI
# gate (the upper bound) - the lower bound from AMENDMENT 23 was missing.
from thin_def import oi_cell_ok
from collections import defaultdict

H = pathlib.Path(SPOOR_HOME)
MIN_PREM, MIN_LOTS, MIN_TOTAL = 1000.0, 2, 1000.0
# MIN_TOTAL lowered $2,500 -> $1,000 on 2026-11-15, the user: "1000 floor".
# clause b3 was an EXECUTION constraint inside a DETECTION rule. The three cases
# the old floor excluded were the three smallest positions on file and all three
# were winners: INSM +14.8% ($2,480), PNR +12.8% ($1,410), EFX +11.3% ($1,560).
# Full scheduled set: 11 fires/3 UP10/27% at $2,500 -> 14 fires/6 UP10/43% at
# $1,000, ceiling-test p=0.0060. Amendment 29c of FROZEN_dormant_long.md.
# Position sizing lives in clause g, AFTER the detector speaks.

def _nd(s):
    s = (s or "").strip()
    return "%s-%s-%s" % (s[:4], s[4:6], s[6:8]) if len(s) == 8 and s.isdigit() else s

def _key(sym, d, ts, exp, k, sd):
    try: kk = "%.2f" % float(k)
    except Exception: kk = k
    return (sym, _nd(d), ts, _nd(exp), kk, sd)

def _phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

def _bs(S, K, T, iv, r=0.04):
    if iv <= 0: return max(S - K, 0.0)
    d1 = (math.log(S / K) + (r + iv * iv / 2) * T) / (iv * math.sqrt(T))
    return S * _phi(d1) - K * math.exp(-r * T) * _phi(d1 - iv * math.sqrt(T))

def _iv(S, K, T, px):
    """IV from the order's OWN price - never the day's close."""
    if _bs(S, K, T, 5.0) < px or _bs(S, K, T, 1e-4) > px: return None
    lo, hi = 1e-4, 5.0
    for _ in range(60):
        m = (lo + hi) / 2
        if _bs(S, K, T, m) < px: lo = m
        else: hi = m
    return (lo + hi) / 2

def firing_orders(side="C"):
    Q = {}
    for r in csv.DictReader((H / "IB_nbbo_perorder_oct26.csv").open()):
        Q[_key(r["sym"], r["date"], r["ts"], r["expiry"], r["strike"], r["side"])] = r.get("aggr", "")
    OI, VOL = defaultdict(dict), defaultdict(dict)
    for r in csv.DictReader((H / "DX_optcandle_perday_oct26.csv").open()):
        k = (r["under"], _nd(r["expiry"]), "%.2f" % float(r["strike"]), r["side"]); d = _nd(r["date"])
        try:
            o = float(r.get("open_interest") or "")
            if o > 0: OI[k][d] = o
        except Exception: pass
        try: VOL[k][d] = float(r.get("volume") or "")
        except Exception: pass
    rows = list(csv.DictReader((H / "playground_orders.csv").open()))
    def f(r, k):
        try: return float(r.get(k, ""))
        except Exception: return None
    MC = json.load((H / "mcap.json").open()); B = 1e9
    gap, sealed, sched = {}, {}, {}
    for r in rows:
        c = (r["sym"], r["anchor"]); g = f(r, "gap")
        if g is not None: gap[c] = g
        sealed[c] = r.get("sealed", ""); sched[c] = r.get("scheduled", "")
    BREACH = {("AXGN", "2026-10-28"), ("KNSA", "2026-10-27")}
    # AMENDMENT 29y, 2026-11-15: TWO spec violations fixed here.
    #  1. `sealed[c] == "1"` restricted this to TEST156, the FITTING pool. The
    #     scoring scripts use all 179 scheduled cases and AMENDMENT 29k settled
    #     that the split carries almost no content, so this silently dropped
    #     HWM, MTZ and PWR and would shrink every forward sample the same way.
    #  2. `MC.get(c[0]) is not None` made a MISSING market cap a FAILURE.
    #     Section 3 forbids exactly that: "A MISSING cap is UNKNOWN, not FAIL -
    #     requiring a known cap silently excluded VRT ($80.7B, a +16.5% UP10)."
    #     Now an unknown cap PASSES and only a known cap above the band fails.
    POOL = {c for c in gap if sched[c] == "yes" and c not in BREACH
            and (MC.get(c[0]) is None or MC[c[0]] < 100 * B)}
    by = defaultdict(list)
    for r in rows:
        c = (r["sym"], r["anchor"])
        if c not in POOL or r.get("side") != side or r.get("leg_type") != "SINGLE": continue
        if (f(r, "premium") or 0) < MIN_PREM: continue
        lots = f(r, "lots") or 0
        if lots < MIN_LOTS: continue
        if Q.get(_key(r["sym"], r["date"], r["ts"], r["expiry"], r["strike"], r["side"])) != "LONG": continue
        ok = (r["sym"], _nd(r["expiry"]), "%.2f" % float(r["strike"]), r["side"]); s = OI.get(ok)
        if not s: continue
        ds = sorted(s); d = _nd(r["date"])
        if d not in s: continue
        i = ds.index(d)
        if i + 1 >= len(ds) or ds[i + 1] >= r["anchor"]: continue
        pri = [s[ds[j]] for j in range(max(0, i - 5), i)]
        if len(pri) < 5: continue
        doi = s[ds[i + 1]] - s[d]
        v = VOL.get(ok, {}).get(d)
        if oi_cell_ok(doi, v, s[d]) is not True: continue   # AMENDMENT 29y: BOTH bounds
        # AMENDMENT 29x, 2026-11-15: the dormancy window now includes the stamp
        # ON the signal day, s[d], not just the 5 before it. An OI stamped on day
        # d reports the position AFTER day d-1 traded, so s[d] already carries the
        # previous session's build and is published before our order trades.
        # Reading only pri[] let PNR fire on a strike holding 1,220 contracts
        # after a 1,214-lot build three sessions earlier - we caught the wake,
        # not the position. This fix uses strictly LESS future information.
        # Cost: 14 fires -> 11, precision 43% -> 45%, and it removes PNR +308%,
        # which was 35% of the sample's entire profit.
        if not (doi >= lots and all(x <= 40 for x in pri) and s[d] <= 40): continue
        # AMENDMENT 29y: CLAUSE f WAS MISSING FROM THIS FILE ENTIRELY. delta
        # 0.25-0.65 at the TRADE price, IV backed out of the order's own price so
        # nothing from later in the day leaks in ([[feedback-spot-at-the-time]]).
        S_, px_ = f(r, "spot_at_trade"), f(r, "price")
        if not S_ or not px_: continue
        K_ = float(r["strike"]); T_ = max((f(r, "dte") or 30) / 365.0, 1 / 365.0)
        iv_ = _iv(S_, K_, T_, px_)
        if iv_ is None: continue
        dl_ = _phi((math.log(S_ / K_) + (0.04 + iv_ * iv_ / 2) * T_) / (iv_ * math.sqrt(T_)))
        if not (0.25 <= dl_ <= 0.65): continue
        by[c].append(dict(sym=r["sym"], anchor=r["anchor"], ts=r["ts"], date=d,
                          expiry=_nd(r["expiry"]), strike=float(r["strike"]), lots=lots,
                          premium=f(r, "premium"), doi=doi, oi_prior=s[d], gap=gap[c]))
    out = []
    for c, v in by.items():
        if sum(x["premium"] for x in v) >= MIN_TOTAL:
            out += v
    return sorted(out, key=lambda x: (x["sym"], x["ts"]))

if __name__ == "__main__":
    for o in firing_orders():
        print("  %-5s %-11s %s K%-8.1f lots %4.0f prem $%-9.0f dOI %+6.0f gap %+6.1f%%"
              % (o["sym"], o["anchor"], o["ts"][:16], o["strike"], o["lots"],
                 o["premium"], o["doi"], o["gap"]))
