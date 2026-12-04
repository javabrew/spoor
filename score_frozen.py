"""Score FROZEN_isolated_position.md on sched_daily_12sess_2023-2025.csv. ONCE.

Written BEFORE the pull finished, deliberately: the scorer cannot be tuned to
data it has not seen. Every threshold here is copied from the frozen spec and
must not be edited after the first real run.

  python3.12 score_frozen.py --selftest   verify each clause on planted cases
  python3.12 score_frozen.py              the real scoring
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, random, sys
from collections import defaultdict, Counter

H = _os.path.join(SPOOR_HOME, "")

# ---- FROZEN THRESHOLDS - DO NOT EDIT ------------------------------------
UNHELD, MIN_PRIOR, MIN_DOI, HOLD, MAXCONV, OFFSET = 40, 5, 50, 0.80, 1.00, 0.50
BIG = 10.0          # |gap| >= 10% is a "big mover"
# THE CLAUSE WINDOW IS STILL 10 SESSIONS. Run 2 pulls 30 sessions of OI
# HISTORY so the dormancy clause can be STATED, but the build day must still
# fall in the 10 sessions before the anchor. The wider window feeds the five
# dormant priors; it does not widen the rule. Cases carry both: "pre" (30,
# the data window) and "fire_window" (10, frozen).
NBOOT = 20000

def seg(g):
    return ("UP10" if g >= 10 else "UP_SOME" if g >= 3 else "FLAT" if g > -3
            else "DN_SOME" if g > -10 else "DOWN10")

def fnum(x, d=None):
    try:
        v = float(x)
        return v
    except (TypeError, ValueError):
        return d

def load_corpus(path):
    """-> {(sym,anchor): {side: {contract: {date: (volume, oi, expiry)}}}}"""
    C = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))
    with open(path) as fh:
        for r in csv.DictReader(fh):
            oi = fnum(r["open_interest"])
            vol = fnum(r["volume"])
            # open_interest <= 0 is MISSING, not zero  [[oi-zeros-are-missing]]
            if oi is not None and oi <= 0: oi = None
            C[(r["sym"], r["anchor"])][r["side"]][r["contract"]][r["date"]] = (
                vol, oi, r["expiry"], fnum(r.get("close")),
                fnum(r.get("imp_volatility")), fnum(r.get("strike")))
    return C

def put_doi_on(puts, d):
    """dOI for every put contract measured ACROSS session d, from that
    contract's own present-OI session list."""
    out = []
    for con, ser in puts.items():
        ds = sorted(x for x in ser if ser[x][1] is not None)
        if d not in ds: continue
        i = ds.index(d)
        if i + 1 >= len(ds): continue
        out.append(ser[ds[i+1]][1] - ser[ds[i]][1])
    return out

def evaluate(case, sides, pre, anchor):
    """Returns (fires, expressible). A case is EXPRESSIBLE if at least one call
    contract carries enough present-OI history to state the dormancy clause and
    a candidate build day whose d+2 confirmation is still pre-anchor. A case
    that is not expressible is UNSCORABLE - never a clean non-fire."""
    calls, puts = sides.get("C", {}), sides.get("P", {})
    fires, expressible = [], False
    for con, ser in calls.items():
        oi = {d: v[1] for d, v in ser.items() if v[1] is not None}
        vols = {d: v[0] for d, v in ser.items()}
        ds = sorted(oi)
        for i, d in enumerate(ds):
            if d not in pre: continue                     # build inside window
            if i < MIN_PRIOR or i + 2 >= len(ds): continue
            if ds[i+2] >= anchor: continue  # SEC 2: d+2 must be PRE-anchor
            expressible = True
            doi = oi[ds[i+1]] - oi[d]
            if doi < MIN_DOI: continue                             # BUILD
            vol = vols.get(d)
            if vol is None or doi > MAXCONV * vol: continue        # MAXCONV
            if max(oi[x] for x in ds[i-MIN_PRIOR:i+1]) > UNHELD: continue  # UNHELD
            if oi[ds[i+2]] < HOLD * oi[ds[i+1]]: continue          # STUCK
            exp = ser[d][2]
            sameexp = {c: s for c, s in puts.items()
                       if any(v[2] == exp for v in s.values())}
            if any(pv <= -OFFSET * doi for pv in put_doi_on(sameexp, d)):
                continue                                           # H25
            fires.append((con, d, oi[d], doi, oi[ds[i+1]], oi[ds[i+2]]))
    return fires, expressible

MIN_ARM = 8   # below this the bootstrap is degenerate - see the note below

def boot_diff(units, num, den, nboot=NBOOT):
    """DEGENERACY GUARD, added 2026-11-13 after this function returned
    [+41.2,+61.8] on TWO observations. Two compounding defects:
      1. with n=2 both pointing the same way there is NO variation to
         resample, so every surviving draw reads the same value;
      2. draws whose fired arm is empty were SKIPPED, which conditions the
         interval on those 2 cases being drawn - selection on inclusion.
    A noise simulation with the same shape reproduced [+42.2,+63.9], so the
    interval carried no information at all. Returns None below MIN_ARM.
    """
    """Date-clustered bootstrap of (num/den over fired) - (num/den over all).
    units: list of (date, in_num_fired, in_den_fired, in_num_all, in_den_all)"""
    nfired = sum(1 for u in units if u[2])
    if nfired < MIN_ARM: return (None, None)
    bydate = defaultdict(list)
    for u in units: bydate[u[0]].append(u)
    keys = list(bydate)
    out, skipped = [], 0
    for _ in range(nboot):
        s = [x for k in (random.choice(keys) for _ in keys) for x in bydate[k]]
        a_n = sum(x[1] for x in s); a_d = sum(x[2] for x in s)
        b_n = sum(x[3] for x in s); b_d = sum(x[4] for x in s)
        if a_d == 0 or b_d == 0: skipped += 1; continue
        out.append(100*(a_n/a_d - b_n/b_d))
    out.sort()
    # more than a tenth of draws discarded means the interval is conditional
    # on the fired cases being present, not a sampling distribution
    if not out or skipped > 0.10*nboot: return (None, None)
    return (out[int(0.025*len(out))], out[int(0.975*len(out))])

EQ = None
def close_at(sym, d):
    global EQ
    if EQ is None: EQ = json.load(open(H+"data/equity_daily.json"))
    v = EQ.get(sym, {}).get(d)
    if v is None: return None
    return float(v[0]) if isinstance(v, list) else float(v)

def atm_leg(sides, sym, t1, exitd):
    """ATM straddle priced from REAL closes. Returns (cost, value, strike) or
    None if any of the four closes is missing. S1's admissibility gate counts
    these Nones per arm."""
    spot = close_at(sym, t1)
    if spot is None: return None
    best, bk = None, None
    for con, ser in sides.get("C", {}).items():
        r = ser.get(t1)
        if r is None or r[5] is None: continue
        d_ = abs(r[5] - spot)
        if best is None or d_ < best: best, bk = d_, r[5]
    if bk is None: return None
    def leg(side):
        for con, ser in sides.get(side, {}).items():
            a, b = ser.get(t1), ser.get(exitd)
            if a is None or b is None: continue
            if a[5] is None or abs(a[5] - bk) > 1e-6: continue
            if a[3] is None or b[3] is None: continue
            return a[3], b[3]
        return None
    c, pu = leg("C"), leg("P")
    if c is None or pu is None: return None
    cost, val = c[0] + pu[0], c[1] + pu[1]
    if cost <= 0: return None
    return cost, val, bk

def implied_at(sides, sym, t1):
    """median IV of calls within 10% of spot AT T-1, scaled to the expiry.
    [[feedback-spot-at-the-time]] - spot at the observation, not at the anchor."""
    from datetime import date as _d
    spot = close_at(sym, t1)
    if spot is None: return None
    ivs, exp = [], None
    for con, ser in sides.get("C", {}).items():
        r = ser.get(t1)
        if r is None or r[4] is None or r[5] is None or r[4] <= 0: continue
        if abs(r[5]/spot - 1) > 0.10: continue
        ivs.append(r[4]); exp = r[2]
    if not ivs or not exp: return None
    try:
        dte = (_d.fromisoformat(exp) - _d.fromisoformat(t1)).days
    except Exception: return None
    if dte <= 0: return None
    ivs.sort()
    return ivs[len(ivs)//2] * (dte/365.0)**0.5

def boot_med_diff(units, nboot=NBOOT):
    """date-clustered bootstrap of median(A) - median(B); units=(date,val,isA)"""
    from statistics import median
    bydate = defaultdict(list)
    for u in units: bydate[u[0]].append(u)
    keys = list(bydate); out = []
    for _ in range(nboot):
        s_ = [x for k in (random.choice(keys) for _ in keys) for x in bydate[k]]
        A = [x[1] for x in s_ if x[2]]; B = [x[1] for x in s_ if not x[2]]
        if len(A) < 2 or len(B) < 2: continue
        out.append(median(A) - median(B))
    out.sort()
    return (out[int(0.025*len(out))], out[int(0.975*len(out))]) if out else (None, None)

def secondary(C, scor, fired):
    """S1 straddle P&L difference, S2 magnitude lift within IV quintiles."""
    from statistics import median
    print("\n  S1 - STRADDLE P&L  (entry T-1 close, exit anchor+1 close)")
    print("       DIAGNOSTIC ONLY, no pass line: an informed buyer knows the SIDE")
    print("       and a straddle discards it. See AMENDMENT 2.")
    rows, surv = [], {True: [0,0], False: [0,0]}
    for c in scor:
        k = (c["sym"], c["anchor"]); isf = k in fired
        t1 = c["pre"][-1]; po = c.get("post") or []
        if not po: continue
        r = atm_leg(C[k], c["sym"], t1, po[0])
        surv[isf][1] += 1
        if r is None: continue
        surv[isf][0] += 1
        cost, val, kk = r
        rows.append((c["anchor"], 100*(val-cost)/cost, isf))
    sf = 100*surv[True][0]/surv[True][1] if surv[True][1] else 0
    sn = 100*surv[False][0]/surv[False][1] if surv[False][1] else 0
    print("    ADMISSIBILITY GATE - pricing survival (both legs, both dates)")
    print("      fired      %3d of %3d = %5.1f%%" % (surv[True][0],surv[True][1],sf))
    print("      not fired  %3d of %3d = %5.1f%%" % (surv[False][0],surv[False][1],sn))
    if abs(sf-sn) > 10:
        print("      *** S1 VOID: survival differs by %.1f pt (>10). The arms are"
              " not comparable. ***" % abs(sf-sn)); return
    print("      gap %.1f pt - admissible" % abs(sf-sn))
    A=[r[1] for r in rows if r[2]]; B=[r[1] for r in rows if not r[2]]
    if len(A)<2 or len(B)<2:
        print("    too few priced fires (%d) to state a median" % len(A)); return
    lo,hi = boot_med_diff(rows)
    print("    median straddle P&L   fired %+6.1f%%   not fired %+6.1f%%"
          % (median(A), median(B)))
    print("    difference %+.1f pt   date-clustered 95%% CI [%+.1f, %+.1f]"
          % (median(A)-median(B), lo, hi))
    print("    (no pass line - a negative baseline is EXPECTED from vol crush)")

    print("\n  S2 - DOES THE MAGNITUDE LIFT SURVIVE CONDITIONING ON IV?")
    iv = {}
    for c in scor:
        k=(c["sym"],c["anchor"]); v=implied_at(C[k], c["sym"], c["pre"][-1])
        if v is not None: iv[k]=v
    have=[c for c in scor if (c["sym"],c["anchor"]) in iv]
    if len(have)<50: print("    only %d cases with usable IV" % len(have)); return
    have.sort(key=lambda c: iv[(c["sym"],c["anchor"])])
    q=len(have)//5; units=[]
    print("    %-8s %7s %7s %9s %10s %10s %8s" %
          ("quintile","impl","cases","fired","big|fired","big|not","diff"))
    tot_w, tot_d = 0, 0.0
    for i in range(5):
        g = have[i*q:(i+1)*q] if i<4 else have[4*q:]
        gf=[c for c in g if (c["sym"],c["anchor"]) in fired]
        gn=[c for c in g if (c["sym"],c["anchor"]) not in fired]
        if not gf or not gn: 
            print("    Q%-7d %7.1f%% %7d %9d  (no contrast)" %
                  (i+1,100*iv[(g[0]['sym'],g[0]['anchor'])],len(g),len(gf))); continue
        bf=sum(1 for c in gf if abs(c["gap"])>=BIG)/len(gf)
        bn=sum(1 for c in gn if abs(c["gap"])>=BIG)/len(gn)
        mid=iv[(g[len(g)//2]["sym"],g[len(g)//2]["anchor"])]
        print("    Q%-7d %7.1f%% %7d %9d %9.1f%% %9.1f%% %+7.1f"
              % (i+1,100*mid,len(g),len(gf),100*bf,100*bn,100*(bf-bn)))
        tot_w += len(gf); tot_d += len(gf)*100*(bf-bn)
        for c in g:
            units.append((c["anchor"], 1.0 if abs(c["gap"])>=BIG else 0.0,
                          (c["sym"],c["anchor"]) in fired))
    if tot_w:
        print("    fired-weighted mean within-quintile difference %+.1f pt" % (tot_d/tot_w))
    if units:
        lo,hi = boot_med_diff(units)
        print("    (CI on the pooled fired-vs-not big-move rate: [%+.2f, %+.2f])" % (lo,hi))
    print("    PASS LINE: excludes 0. Spans 0 while the UNCONDITIONAL lift is")
    print("               positive -> IV SELECTOR, line closes on evidence.")

def report(C, cases, label=""):
    if label: print("  === %s ===" % label)
    scor, unscor, fired = [], [], {}
    for c in cases:
        k = (c["sym"], c["anchor"])
        if k not in C: unscor.append((k, "no option data")); continue
        fw = c.get("fire_window") or c["pre"][-10:]   # FROZEN clause window
        f, ok = evaluate(k, C[k], set(fw), c["anchor"])
        if not ok: unscor.append((k, "clause inexpressible")); continue
        scor.append(c)
        if f: fired[k] = f
    print("  CORPUS ACCOUNTING")
    print("    cases in list                 %5d" % len(cases))
    uc = Counter(r for _, r in unscor)
    for r, n in uc.most_common(): print("    UNSCORABLE: %-18s %5d" % (r, n))
    print("    SCORABLE                      %5d   (%d anchor dates)"
          % (len(scor), len({c["anchor"] for c in scor})))
    print("    FIRED                         %5d cases, %d fires"
          % (len(fired), sum(len(v) for v in fired.values())))
    if not scor or not fired:
        print("\n  nothing to score"); return
    S = {(c["sym"], c["anchor"]): c for c in scor}
    bigs  = [c for c in scor if abs(c["gap"]) >= BIG]
    fbigs = [c for c in scor if abs(c["gap"]) >= BIG and (c["sym"], c["anchor"]) in fired]
    print("\n  OUTCOME MIX  (scorable cases only)")
    bc = Counter(seg(c["gap"]) for c in scor)
    fc = Counter(seg(c["gap"]) for c in scor if (c["sym"], c["anchor"]) in fired)
    print("    %-9s %7s %7s %9s %9s %7s" % ("outcome","fired","all","base","fired%","lift"))
    for s in ("UP10","UP_SOME","FLAT","DN_SOME","DOWN10"):
        b = bc[s]/len(scor); r_ = fc[s]/len(fired) if fired else 0
        print("    %-9s %7d %7d %8.1f%% %8.1f%% %6.2fx"
              % (s, fc[s], bc[s], 100*b, 100*r_, (r_/b) if b else 0))

    print("\n  SECONDARY - MAGNITUDE: does firing predict a big move either way?")
    pf, pb = len(fbigs)/len(fired), len(bigs)/len(scor)
    print("    P(|gap|>=%g%% | fired)  %d/%d = %5.1f%%" % (BIG,len(fbigs),len(fired),100*pf))
    print("    P(|gap|>=%g%%) base     %d/%d = %5.1f%%" % (BIG,len(bigs),len(scor),100*pb))
    print("    lift %.2fx   PASS LINE: CI excludes 1.00x" % (pf/pb if pb else 0))
    u = [(c["anchor"],
          1 if (abs(c["gap"])>=BIG and (c["sym"],c["anchor"]) in fired) else 0,
          1 if (c["sym"],c["anchor"]) in fired else 0,
          1 if abs(c["gap"])>=BIG else 0, 1) for c in scor]
    lo, hi = boot_diff(u, None, None)
    print("    date-clustered 95%% CI on the DIFFERENCE in pts: %s"
          % ("UNAVAILABLE (degenerate - too few fires)" if lo is None
             else "[%+.1f, %+.1f]" % (lo, hi)))

    print("\n  PRIMARY - DIRECTION, conditional on a big move")
    if len(fbigs) == 0:
        print("    no fired big movers - untestable"); return
    up_f = sum(1 for c in fbigs if c["gap"] >= BIG)
    up_b = sum(1 for c in bigs  if c["gap"] >= BIG)
    print("    P(UP | big mover, fired)  %d/%d = %5.1f%%" % (up_f,len(fbigs),100*up_f/len(fbigs)))
    print("    P(UP | big mover) base    %d/%d = %5.1f%%" % (up_b,len(bigs),100*up_b/len(bigs)))
    print("    difference %+.1f pt  on n=%d fired big movers"
          % (100*(up_f/len(fbigs) - up_b/len(bigs)), len(fbigs)))
    u2 = [(c["anchor"],
           1 if (c["gap"]>=BIG and (c["sym"],c["anchor"]) in fired) else 0,
           1 if (c["sym"],c["anchor"]) in fired else 0,
           1 if c["gap"]>=BIG else 0, 1) for c in bigs]
    lo2, hi2 = boot_diff(u2, None, None)
    if lo2 is None:
        print("    date-clustered 95%% CI: UNAVAILABLE - fewer than %d fired big"
              " movers,\n    so the bootstrap is degenerate. Exact test instead:" % MIN_ARM)
        from math import comb
        pb = up_b/len(bigs); n_ = len(fbigs); k_ = up_f
        tl = sum(comb(n_, j)*pb**j*(1-pb)**(n_-j) for j in range(k_, n_+1))
        print("      P(>=%d of %d UP | NO direction signal, p=%.3f) = %.3f"
              % (k_, n_, pb, tl))
        print("    VERDICT: UNINFORMATIVE on direction. Not a pass, not a fail.")
    else:
        print("    date-clustered 95%% CI: [%+.1f, %+.1f] pt" % (lo2, hi2))
    print("    PASS LINE: excludes 0 -> directional (either sign). Spans 0 ->")
    print("               NOT DETECTABLE at this n, which is not the same as absent.")

    secondary(C, scor, fired)

    print("\n  THE FIRES")
    print("    %-6s %-11s %-9s %7s %-20s %-11s %7s %7s" %
          ("sym","anchor","outcome","gap%","contract","build day","OI(d)","dOI"))
    for k in sorted(fired, key=lambda k: (seg(S[k]["gap"]), k[0])):
        for con, d, o0, doi, o1, o2 in fired[k]:
            print("    %-6s %-11s %-9s %+7.1f %-20s %-11s %7.0f %+7.0f"
                  % (k[0], k[1], seg(S[k]["gap"]), S[k]["gap"], con, d, o0, doi))

# ---------------- SELF TEST: plant cases, verify each clause --------------
def selftest():
    SESS = ["2025-01-%02d" % x for x in range(2, 18)]   # 16 fake sessions
    anchor = SESS[14]
    pre = SESS[4:14]
    def mk(oiseries, vols=None, puts=None, exp="2025-02-21"):
        ser = {}
        for i, d in enumerate(SESS[:len(oiseries)]):
            v = (vols[i] if vols else 10000)
            ser[d] = (v, oiseries[i], exp)
        sides = {"C": {".TESTC100": ser}}
        if puts is not None: sides["P"] = {".TESTP100": puts}
        return sides
    base = [10]*9 + [10, 300, 300, 300, 300, 300, 300]   # build across SESS[9]
    T = []
    T.append(("GOOD - should fire", mk(base), 1))
    lowdoi = [10]*9 + [10, 40, 40, 40, 40, 40, 40]
    T.append(("dOI 30 < MIN_DOI 50", mk(lowdoi), 0))
    held = [10]*5 + [90]*4 + [10, 300, 300, 300, 300, 300, 300]
    T.append(("prior OI 90 > UNHELD 40", mk(held), 0))
    nostick = [10]*9 + [10, 300, 100, 100, 100, 100, 100]
    T.append(("OI(d+2) 100 < 80%% of 300", mk(nostick), 0))
    v = [10000]*9 + [100] + [10000]*6
    T.append(("dOI 290 > volume 100", mk(base, vols=v), 0))
    pser = {d: (10000, (10 if i < 10 else 10), "2025-02-21") for i, d in enumerate(SESS)}
    pser[SESS[9]] = (10000, 500, "2025-02-21"); pser[SESS[10]] = (10000, 100, "2025-02-21")
    T.append(("put closes 400 >= 50%% of build", mk(base, puts=pser), 0))
    short = [10, 10, 300, 300]
    T.append(("only 4 sessions - inexpressible", mk(short), "unscorable"))
    print("  SELF TEST - each planted case must give the stated verdict")
    ok = True
    for label, sides, want in T:
        f, exp = evaluate(("TEST", anchor), sides, set(pre), anchor)
        got = "unscorable" if not exp else len(f)
        good = (got == want)
        ok &= good
        print("    %-38s want %-11s got %-11s %s"
              % (label, want, got, "ok" if good else "*** FAIL ***"))
    # deployability
    late = [10]*12 + [10, 300, 300, 300]     # build on SESS[12], d+2 = SESS[14] = anchor
    f, exp = evaluate(("TEST", anchor), mk(late), set(pre), anchor)
    print("    %-38s want %-11s got %-11s %s"
          % ("build at T-2: d+2 IS the anchor", 0, len(f),
             "ok" if len(f) == 0 else "*** FAIL ***"))
    ok &= (len(f) == 0)
    print("\n  SELF TEST %s" % ("PASSED" if ok else "FAILED"))
    return ok

if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(0 if selftest() else 1)
    random.seed(20261113)
    # explicit list/corpus paths so RUN2 and RUN3 cannot be confused
    def arg(flag, dflt):
        return sys.argv[sys.argv.index(flag)+1] if flag in sys.argv else dflt
    four = "--four" in sys.argv
    clist = arg("--cases", ("hist_cases_2023_2024_2025_2026.json" if four
                            else "hist_cases_2023_2025.json"))
    corpus = arg("--corpus", ("sched_daily_33sess_2023-2026.csv" if four
                              else "sched_daily_12sess_2023-2025.csv"))
    cases = json.loads(open(H+clist).read())
    C = load_corpus(H+corpus)
    # AMENDMENT 4: RUN3 scores the ADDED cases only, so the two samples are
    # DISJOINT and run 3 is a replication rather than a second look.
    if "--minus" in sys.argv:
        prior = {(c["sym"], c["anchor"]) for c in
                 json.loads(open(H+arg("--minus","hist_cases_RUN2.json")).read())}
        before = len(cases)
        cases = [c for c in cases if (c["sym"], c["anchor"]) not in prior]
        print("  --minus: %d cases - %d already in %s = %d ADDED cases\n"
              % (before, before-len(cases), arg("--minus","?"), len(cases)))
    ins = [c for c in cases if c.get("insample")]
    oos = [c for c in cases if not c.get("insample")]
    print("FROZEN ISOLATED-POSITION DETECTOR - 2023+2025 - SCORED ONCE")
    print("  UNHELD<=%d for %d prior sessions | dOI>=%d | stuck>=%.0f%% | dOI<=%gxvol"
          % (UNHELD, MIN_PRIOR, MIN_DOI, 100*HOLD, MAXCONV))
    print("  d+2 strictly pre-anchor | calls only | H25 offset %.0f%%\n" % (100*OFFSET))
    report(C, oos, "OUT OF SAMPLE  (%d cases, %d in-sample cases held out)"
           % (len(oos), len(ins)))
    if ins:
        print("\n")
        report(C, ins, "IN-SAMPLE PLAYGROUND CASES - reference only, NOT a test")
