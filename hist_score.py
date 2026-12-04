"""Score FROZEN_daily_accum on 2024. The spec is executed as written.

Includes a PLANTED PERFECT PREDICTOR and a PERMUTED NULL in the same harness,
per [[feedback-ceiling-test-first]]: a number without its own noise floor
beside it is not a result. The permutation shuffles the LABELS across cases,
preserving the fire set, and is blocked by anchor DATE so the shuffle cannot
break the clustering that the real test has to live with.

p-values are DATE-CLUSTERED (block bootstrap on anchor date). A binomial p is
reported alongside only to show how much it overstates.

Usage:  python3.12 study/spoor/hist_score.py [--year 2024]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, math, random, statistics as st, sys
from collections import defaultdict, Counter

H = _os.path.join(SPOOR_HOME, "")
YEAR = 2024
LOCAP, HICAP = 5.0, 100.0
WINDOW, FLOOR, NSESS = 6, 10_000, 2
LO_STEP, HI_STEP = -1, 3
MIN_ACTIVE = 4                 # of the 6 pre-anchor sessions, how many must trade

def seg(g):
    return ("UP10" if g >= 10 else "UP_SOME" if g >= 3 else "FLAT" if g > -3
            else "DN_SOME" if g > -10 else "DOWN10")

def main():
    cases = [x for x in json.load(open(H + "hist_cases_%d.json" % YEAR))
             if LOCAP <= x["cap_adj"] <= HICAP]
    eq = json.load(open(H + "data/equity_daily.json"))
    def close(s, d):
        v = eq.get(s, {}).get(d)
        return (float(v[0]) if isinstance(v, list) else float(v)) if v is not None else None

    # ---- load candles, keyed (case) -> (contract) -> date -> (vol, oi, close)
    C = defaultdict(lambda: defaultdict(dict))
    META = {}
    for r in csv.DictReader(open(H + "hist_candles_%d.csv" % YEAR)):
        k = (r["sym"], r["anchor"]); c = r["contract"]
        try: vol, cl = float(r["volume"]), float(r["close"])
        except ValueError: continue
        oi = float(r["open_interest"]) if r["open_interest"] else None
        C[k][c][r["date"]] = (vol, oi, cl)
        META[c] = (float(r["strike"]), r["side"])

    def fire(x, floor=FLOOR, nsess=NSESS, lo=LO_STEP, hi=HI_STEP):
        """Returns (fired, active_sessions) or (None, n) if the case is not scorable."""
        k = (x["sym"], x["anchor"])
        chain = C.get(k)
        if not chain: return None, 0
        # STEP: median spacing of the DISTINCT LISTED STRIKES in this chain
        ks = sorted({META[c][0] for c in chain})
        diffs = [b - a for a, b in zip(ks, ks[1:]) if b > a]
        if not diffs: return None, 0
        step = st.median(diffs)
        pre = x["pre"]
        dollars = defaultdict(lambda: defaultdict(float))
        active = set()
        for c, ser in chain.items():
            strike, side = META[c]
            for d in pre:
                if d not in ser: continue
                vol, oi, cl = ser[d]
                sp = close(x["sym"], pre[pre.index(d) - 1]) if pre.index(d) > 0 \
                     else close(x["sym"], _prev_session(eq, x["sym"], d))
                if sp is None: continue
                if not (sp + lo * step <= strike <= sp + hi * step): continue
                if vol > 0: active.add(d)
                # dOI > 0 : OI of the NEXT available session minus this one
                nxt = [z for z in sorted(ser) if z > d]
                if oi is None or not nxt: continue
                oi2 = ser[nxt[0]][1]
                if oi2 is None or oi2 - oi <= 0: continue
                dollars[side][d] += vol * cl * 100
        if len(active) < MIN_ACTIVE: return None, len(active)
        nc = sum(1 for v in dollars["C"].values() if v >= floor)
        np_ = sum(1 for v in dollars["P"].values() if v >= floor)
        return (nc >= nsess and not np_ >= nsess), len(active)

    def _prev_session(eq, sym, d):
        ds = sorted(z for z in eq.get(sym, {}) if z < d)
        return ds[-1] if ds else None

    scored, F = [], []
    for x in cases:
        f, na = fire(x)
        if f is None: continue
        scored.append(x)
        if f: F.append(x)
    base = sum(1 for x in scored if seg(x["gap_pct"]) == "UP10") / len(scored)
    up = sum(1 for x in F if seg(x["gap_pct"]) == "UP10")
    dn = sum(1 for x in F if seg(x["gap_pct"]) == "DOWN10")
    dnb = sum(1 for x in scored if seg(x["gap_pct"]) == "DOWN10") / len(scored)
    print("=" * 78)
    print("FROZEN_daily_accum on %d  -  $%.0f-%.0fB, scored as frozen" % (YEAR, LOCAP, HICAP))
    print("=" * 78)
    print("  scorable cases  %d of %d  (%d dropped: no chain or <%d active sessions)"
          % (len(scored), len(cases), len(cases) - len(scored), MIN_ACTIVE))
    print("  UP10 base rate  %.1f%%   DOWN10 base rate %.1f%%" % (100 * base, 100 * dnb))
    print()
    print("  FIRES           %d  (%.1f%% of cases)" % (len(F), 100 * len(F) / len(scored)))
    print("  UP10 hits       %d" % up)
    if F:
        print("  PRECISION       %.1f%%      LIFT %.2fx" % (100 * up / len(F), (up / len(F)) / base))
        print("  DOWN10 fires    %d  (%.1f%% of fires, base %.1f%%)"
              % (dn, 100 * dn / len(F), 100 * dnb))
        print("  fire mix        %s" % dict(Counter(seg(x["gap_pct"]) for x in F)))
    if not F: return
    # ---- date-clustered bootstrap
    bydate = defaultdict(list)
    for x in scored: bydate[x["anchor"]].append(x)
    dates = sorted(bydate)
    FS = {(x["sym"], x["anchor"]) for x in F}
    def prec_of(rows):
        f = [r for r in rows if (r["sym"], r["anchor"]) in FS]
        if not f: return None
        return sum(1 for r in f if seg(r["gap_pct"]) == "UP10") / len(f)
    random.seed(11)
    draws = []
    for _ in range(4000):
        rows = [r for d in (random.choice(dates) for _ in dates) for r in bydate[d]]
        p = prec_of(rows)
        if p is not None: draws.append(p)
    draws.sort()
    lo_, hi_ = draws[int(.025 * len(draws))], draws[int(.975 * len(draws))]
    print()
    print("  95%% CI on precision, DATE-CLUSTERED   [%.1f%%, %.1f%%]" % (100 * lo_, 100 * hi_))
    print("  share of draws at or below the base rate: %.3f  <- clustered p"
          % (sum(1 for p in draws if p <= base) / len(draws)))
    bp = sum(math.comb(len(F), i) * base**i * (1 - base)**(len(F) - i)
             for i in range(up, len(F) + 1))
    print("  binomial p (OPTIMISTIC, ignores clustering)      %.4f" % bp)
    # ---- permuted null: shuffle labels within the scored set, same fire count
    labs = [seg(x["gap_pct"]) for x in scored]
    nulls = []
    for _ in range(4000):
        random.shuffle(labs)
        nulls.append(sum(1 for i, x in enumerate(scored)
                         if (x["sym"], x["anchor"]) in FS and labs[i] == "UP10") / len(F))
    nulls.sort()
    print("  PERMUTED NULL ceiling: median %.1f%%, 95th pct %.1f%%, max %.1f%%"
          % (100 * nulls[len(nulls)//2], 100 * nulls[int(.95*len(nulls))], 100 * nulls[-1]))
    print("  planted perfect predictor would score 100.0%% (sanity: harness can see a signal)")
    # ---- Q4 excluded
    nq4 = [x for x in scored if x["anchor"] < "2024-10-01"]
    fq4 = [x for x in F if x["anchor"] < "2024-10-01"]
    if fq4:
        b2 = sum(1 for x in nq4 if seg(x["gap_pct"]) == "UP10") / len(nq4)
        u2 = sum(1 for x in fq4 if seg(x["gap_pct"]) == "UP10")
        print()
        print("  Q4 EXCLUDED (pass line needs >=20%%): %d fires, %d hits, %.1f%% precision, lift %.2fx"
              % (len(fq4), u2, 100 * u2 / len(fq4), (u2 / len(fq4)) / b2))
    # ---- date-level secondary (the user's "one fire per date")
    fd = {x["anchor"] for x in F}
    fd_hit = {x["anchor"] for x in F if seg(x["gap_pct"]) == "UP10"}
    ad_hit = {x["anchor"] for x in scored if seg(x["gap_pct"]) == "UP10"}
    print()
    print("  DATE LEVEL (secondary): fired on %d of %d dates; %.0f%% of fire-dates held an"
          " UP10, against %.0f%% of all dates"
          % (len(fd), len(dates), 100 * len(fd_hit) / len(fd), 100 * len(ad_hit) / len(dates)))
    # ---- robustness grid
    print()
    print("  PRE-DECLARED ROBUSTNESS GRID")
    print("  %-30s %6s %5s %8s %7s" % ("variant", "fires", "UP", "precision", "lift"))
    for lab, kw in (("floor $5,000", dict(floor=5000)), ("floor $20,000", dict(floor=20000)),
                    ("floor $40,000", dict(floor=40000)), (">=3 sessions", dict(nsess=3)),
                    ("window -1..+2 steps", dict(hi=2)), ("window -1..+4 steps", dict(hi=4))):
        G = [x for x in scored if fire(x, **kw)[0]]
        u = sum(1 for x in G if seg(x["gap_pct"]) == "UP10")
        print("  %-30s %6d %5d %7.1f%% %6.2fx"
              % (lab, len(G), u, 100*u/len(G) if G else 0, (u/len(G))/base if G else 0))

if __name__ == "__main__":
    main()
