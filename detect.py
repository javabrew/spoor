"""THE DETECTOR. One case in, one call out: UP10 or UNKNOWN.

The user, 2026-11-08: "Our job is to detect a spoor within each name, not
averaging, and not even comparing directly within a test group. Spoor detected?
If yes, mark it UP if not UNKNOWN. That's it."

So this is NOT a cross-sectional model. It reads one case's tape, applies R4
clause by clause, and fires or abstains. Nothing is averaged across cases and
no case is compared to another. The only score is PRECISION on the fires, with
the pool's own base rate printed beside it because a precision without its base
rate means nothing.

R4 — a case fires UP10 when it contains ONE order satisfying ALL of:
  a OUTRIGHT   not a leg of a same-instant size-matched package, ANY expiry
  b LARGE      RETIRED - was >= 20x the case median, which was really >=20 lots
  c DOMINANT   >= 2x the largest opposing outright order in the case
  d UNBOUNDED  a long call, and OTM - strike above spot at the trade
  f OPENING    OI build positive over that contract
  g SURVIVES   OI at the anchor is most of the peak OI built
  h SINGLE     a large share of that contract's whole-day volume
  j CREATED    the OI build is a real fraction of the order's OWN size, so the
               position was CREATED, not handed over by a closing counterparty
R4b abstain whenever unsure. R5 a self-raised structural objection disqualifies:
  activity PEAKED more than 2 sessions before the anchor and tapered into it.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, statistics as st, sys
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
# CLEAN tapes: 7.9% of prints were IB paging duplicates and both the LARGE and
# SINGLE clauses threshold on size, so duplicates can manufacture a fire
# (CLEANING.md). ticks_set_clean is included because the 15-case rehearsal tape
# holds cases no pN file has.
TAPES = ["batch1_ticks_clean.csv","p1_ticks_clean.csv","p2_ticks_clean.csv",
         "p3_ticks_clean.csv","p4_ticks_clean.csv","ticks_set_clean.csv"]
# EXCLUDE.json: zero-tick and truncated cases are discarded outright
import json as _json
_HARD = {(v["sym"],v["anchor"]) for v in _json.load(open(
    _os.path.join(SPOOR_HOME, "EXCLUDE.json"))).values()
    if any(r["reason"] in ("TRUNCATED","NO_TICKS") for r in v["reasons"])}
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 else e
def d2(d):  return "%s-%s-%s" % (d[:4],d[4:6],d[6:8]) if len(d)==8 else d

# POOL AND TARGET ARE ARGUMENTS NOW.
#   default pool   SCHED_PLAY80_sealed.json - 80 earnings cases, the playground
#   default target UP = any up move >= +3% (UP10 + UP_SOME), per the user
#                  2026-11-08: "Our goal is to detect UP10 + UP_SOME"
# NEVER point this at SCHED_TEST156 until the rule is frozen in RULES_v2.md.
# NEVER point it at PLAY148 - that pool is 90% UNSCHEDULED and these rules were
# derived from 15 cases of which 12 were earnings (R18).
POOL = sys.argv[1] if len(sys.argv) > 1 else "SCHED_PLAY80_sealed.json"
if "TEST156" in POOL and "--i-have-frozen-the-rule" not in sys.argv:
    raise SystemExit("  REFUSING: %s is the sealed out-of-sample half.\n"
                     "  See SEALED_DO_NOT_SCORE.md. Freeze the rule in RULES_v2.md\n"
                     "  first, then pass --i-have-frozen-the-rule." % POOL)
print("  pool: %s" % POOL)
sealed = {(c["sym"],c["anchor"]): c for c in json.load(open(H/POOL))}
OI, VOL = {}, {}
for r in csv.DictReader(open(H/"oi_exact.csv")):
    k=(r["sym"], r["expiry"][:10], f(r["strike"]), r["side"], r["date"])
    oi=f(r["open_interest"], -1)
    if oi>0: OI[k]=oi                       # <=0 is MISSING, never zero
    if r["volume"]: VOL[k]=f(r["volume"])

tape=defaultdict(list)
for t in TAPES:
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        if (r["sym"],r["anchor"]) in _HARD: continue
        tape[(r["sym"],r["anchor"])].append(r)

# EXCHANGE LEG-TYPE FLAGS, from IB's specialConditions (Cboe/OPRA).
#   MULTI-LEG, options only:
#     f  complex book / COA          g  complex electronic auction
#     i  MULTI-LEG FLOOR TRADE       j  complex
#     h  pre-arranged option-only spread/straddle, electronic cross
#   MULTI-LEG, OPTIONS + STOCK  (the other leg is STOCK, so cross-contract
#   option co-occurrence CANNOT detect these - the empirical test is blind
#   to them by construction, which is why h/o/p scored 0% size-matched):
#     o  pre-arranged stock/option package, electronic cross
#     p  institutional BLOCK TIED-HEDGE, physical floor pit
#   SINGLE LEG (keep):
#     '' regular    a  single-leg auction (AIM/SAM)    c  customer-to-customer
#     S, b, e, k, n, v, l
#   An uppercase I would be single-leg auto electronic; this tape has none.
# A TIED-HEDGE (o, p) is delta-neutral by construction: it looks like enormous
# conviction and expresses no directional view. Excluding it is the point.
COMPLEX_CODES={"f","g","i","j","o","h","p"}
# R4 clause i - the AGGRESSOR LEAN, used as a TIE-BREAKER not a gate.
#   lean <= -0.9  disqualify (the aggressor went SHORT - a writer)
#   lean >= +0.9  confirm (raises confidence, never fires alone)
#   otherwise     ignore; never abstain merely because a quote is missing.
# Crosses ('c') and auctions ('a') have no aggressor and are never leaned on.
# R4 THRESHOLDS, LOOSENED 2026-11-08 at the user's instruction ("loosen it
# temporarily"). Reason: at 80 cases the test has 74% power for a 2x lift only
# if the detector fires on >=20% of them; at the original settings it fired on
# 9%, which needs a 3x lift to see. Abstention is free when candidates are
# abundant - here each abstention costs power that the 34-day tick retention
# window makes unreplaceable.
# CALIBRATED ON COVERAGE ALONE, never on precision: the 20% target is a
# label-free property of the pool. Tuning these against outcomes would be
# fitting. Restore the strict values before any economic claim.
# b LARGE — RETIRED 2026-11-10. The user: "b) Does not make sense to me, retire".
# It was meant to read "large for THIS name" - order size against the case's own
# median. But 68% of cases have a median order of 1 lot and 85% have <=2, because
# option tapes are mostly single-contract prints, so the denominator is pinned at
# the floor and ">=20x the median" was really ">=20 lots": a flat absolute size
# threshold with no within-name content. It was also doing nearly all the
# filtering - 6,574 rejections against 1,715 for the next clause - so it
# determined the whole fire set, and it selected the wrong population. All 7
# false fires in the earnings cell were >=78 lots because b required it, while
# the orders that actually paid in the UP10 cases were 1-2 lots (REGN 930C for
# $200 -> 25.4x, PNR 65C for $10 -> 19x) and could never have passed it.
# 0 = fully off. Set SPOOR_LARGE=20 to restore the old behaviour.
LARGE_X   = float(__import__("os").environ.get("SPOOR_LARGE", "0"))
# clause c (DOMINANT) RETIRED 2026-11-08, default 1.0 = OFF.
# It required the call order to be >= 2x the largest opposing PUT order, i.e. it
# treated put SIZE as evidence AGAINST the call. That premise is contradicted by
# a separate measurement: 87% of large put buys carry a short leg, so they are
# HEDGES, not opposing views (precrash-flow-is-spreads, wing-asymmetry). The
# clause therefore penalises names that hedge heavily, which is unrelated to
# whether anyone knew anything.
# On partial PLAY80 it rejected 325 candidate orders and cost ALL 11 positives:
# coverage 9% -> 18% and precision 0% -> 30% with it off. That is a REASONED
# removal (the premise is false), not a tuned one; the precision change is a
# consequence, not the justification. Set SPOOR_DOM=2.0 to restore it.
DOMINANT_X= float(__import__("os").environ.get("SPOOR_DOM",   "0.0"))  # RETIRED (0.0 = fully off; 1.0 still rejected calls smaller than the biggest put)
SHARE_MIN = float(__import__("os").environ.get("SPOOR_SHARE", "0.30")) # strict 0.30
SURVIVE_F = float(__import__("os").environ.get("SPOOR_SURV",  "0.70")) # strict 0.70
# R4 clause j - COVER. Not a sign test (clause f already does that) but a
# MAGNITUDE test: dOI must be at least this fraction of the order's own size.
# An order of 1,000 lots in a contract whose OI rose by 5 passes clause f and
# is still a TRANSFER - the counterparty was closing, so no new position was
# created and nobody took on new risk. 0.5 means at least half the order's
# contracts are newly outstanding. Set on the MECHANISM, not swept against
# outcomes; clause h already guarantees the order is most of the day's volume,
# so dOI is attributable to it (see daily-oi-cannot-describe-a-tick).
COVER_MIN = float(__import__("os").environ.get("SPOOR_COVER", "0.50"))
LEAN_DISQUALIFY = -0.9
# LEAN_GATE: require POSITIVE evidence the aggressor lifted the offer, i.e. went
# LONG the call. LEAN_MIN is the floor; 0.0 means "above the midpoint", which is
# the weakest defensible reading of "bought".
LEAN_GATE = __import__("os").environ.get("SPOOR_LEANGATE","1") != "0"
LEAN_MIN  = float(__import__("os").environ.get("SPOOR_LEANMIN","0.0"))
LEAN_CONFIRM    = +0.9
MINHITS = int(__import__("os").environ.get("SPOOR_MINHITS","1"))
OTM_ONLY = __import__("os").environ.get("SPOOR_OTMONLY","1") != "0"
# d's floor, in percent OTM at the trade. 0 = any OTM strike. Was a hand-cut in
# an analysis script that reported 1.20x; made a parameter so the detector can
# be scored on it rather than a reimplementation of its clause chain.
OTM_MIN  = float(__import__("os").environ.get("SPOOR_OTMMIN","0"))
# CHEAP BY CONSTRUCTION: an alternative to clause i, not a bypass. Nobody writes
# a 10-cent call for the premium, so below this price per contract the order is
# a BUY whatever the quote says - the same reasoning already on file for the
# deep-OTM put side. 0 disables it. Only applies when there is NO quote; a
# quoted order is judged on its lean as before.
CHEAP_PX = float(__import__("os").environ.get("SPOOR_CHEAPPX","0"))
NQUAL = {}
NO_AGGRESSOR    = {"c","a"}
LEANS = {}
try:
    for _r in csv.DictReader(open(H/"IB_nbbo_perorder_oct26.csv")):
        if _r.get("lean") not in (None,""):
            # STRIKE KEYED AS A FLOAT. It used to be keyed as the raw CSV text
            # ("105.0") and looked up as "%g" ("105"), so 98% of resolved leans
            # - every whole-number strike - were invisible and reported as
            # "NO QUOTE". That made clause i abstain on orders we had quoted.
            LEANS[(_r["sym"],_r["date"],_r["ts"],_r["expiry"],float(_r["strike"]),_r["side"])] = float(_r["lean"])
except Exception:
    pass
ATT=defaultdict(int)
def decide(case, rs):
    """Return (call, reason). Pure per-case - sees nothing outside this tape."""
    sym, anch = case
    sym_case, anch_case = sym, anch
    QUAL=[]                 # every order satisfying ALL of R4, not just the first
    o=defaultdict(lambda: {"size":0.0,"prem":0.0,"spot":0.0,"px":0.0,"n":0,"cond":set()})
    for r in rs:
        k=(r["date"],r["ts"],r["expiry"],f(r["strike"]),r["side"])
        d=o[k]; d["size"]+=f(r["size"]); d["prem"]+=f(r["prem"]); d["n"]+=1
        d["cond"].add(r.get("cond",""))
        pxv=f(r.get("price"))
        if pxv>0: d["px"]=pxv          # price per contract, for CHEAP_PX
        sp=f(r.get("spot_at_trade"))
        if sp>0: d["spot"]=sp
    if not o: ATT["no orders"]+=1; return "UNKNOWN","no orders in tape"
    orders=[dict(v, key=k) for k,v in o.items()]
    med=st.median([x["size"] for x in orders])
    if med<=0: ATT["zero median"]+=1; return "UNKNOWN","degenerate median"

    # a OUTRIGHT - use the EXCHANGE'S OWN multi-leg flag, not a heuristic.
    # IB passes OPRA/Cboe special condition codes through in specialConditions:
    #     a = SINGLE LEG, electronic auction (AIM, SAM price improvement)
    #     f = MULTI-LEG (complex), electronic book / COA
    #     g = MULTI-LEG (complex), electronic auction (C-AIM, C-SAM)
    #     j = behaves as complex too (56% size-matched cross-contract)
    # Verified empirically before adopting: size-matched co-occurrence in a
    # DIFFERENT contract runs 3% for 'a' against 64% for 'f' and 75% for 'g' -
    # exactly as documented.
    # The old heuristic (same instant, different contract, sizes within 10%)
    # was wrong BOTH ways on 104,676 prints: it missed 10,182 real spread legs
    # (31% of them) and falsely condemned 8,726 genuine outright trades.
    # Complex prints are 31.4% of the tape and 27.3% of all premium.
    outright=[x for x in orders if not (x["cond"] & COMPLEX_CODES)]
    if not outright: ATT["a OUTRIGHT"]+=1; return "UNKNOWN","every order is a package leg"

    calls=[x for x in outright if x["key"][4]=="C"]
    puts =[x for x in outright if x["key"][4]=="P"]
    if not calls: ATT["d UNBOUNDED"]+=1; return "UNKNOWN","no outright call orders"
    maxput=max([x["size"] for x in puts], default=0.0)

    cands=sorted(calls, key=lambda x:-x["size"])
    for x in cands:
        date,ts,exp,strike,side=x["key"]
        # d OTM — the strike must be ABOVE spot at the trade.
        # The user, 2026-11-10: "we may completely ignore ITM call buying ...
        # even 2% ITM is likely not informed, anyway we cannot catch them all".
        # NOTE ON THE EVIDENCE, 2026-11-10. Two corrections, in order.
        # (1) The original justification was an artifact: "ITM-only fired 10
        #     times and caught ZERO up-moves (p=0.012)" described which cases
        #     R4 fires on, not ITM.
        # (2) My replacement test was ALSO wrong, and worse. The user: "we are
        #     looking for spoors, spoors are not there by definition". Right - a
        #     spoor is ONE order among hundreds or thousands in a case. Comparing
        #     the POPULATION of ITM vs OTM orders between UP and non-UP cases
        #     cannot detect it: if one order in a thousand is informed, the
        #     case's moneyness distribution is unchanged either way. A
        #     population statistic cannot refute a claim about a rare subset.
        # So the clause rests on the PRIOR, which is sound and untested rather
        # than tested-and-unsupported: an ITM call is a stock substitute with
        # delta near 1, not leverage, and an informed buyer with limited capital
        # would not choose one.
        # The withdrawn text follows for the record.
        # ORIGINAL JUSTIFICATION (artifact, do not rely on):
        # "an ITM-only rule fired 10 times and caught ZERO up-moves (p=0.012)".
        # The user: "I am very suspicious of this D thing" - rightly. Those 10
        # fires were selected BY R4, so the result described which cases R4
        # fires on, not ITM. Tested independently on all 53 earnings cases:
        #   biggest outright call buy, UP cases median +2.6% OTM, 32% ITM
        #                              non-UP       median +1.9% OTM, 29% ITM
        #   and at >=20 lots EVERY band is below base - deep ITM 0.51x, just
        #   ITM 0.49x, just OTM 0.81x, OTM 5-15% 0.75x, OTM >=15% 0.66x. ITM is
        #   not distinctively bad; the SIZE FLOOR is what poisons all of them.
        # The clause is kept on the PRIOR only - an ITM call is a stock
        # substitute with delta near 1, not leverage, so an informed buyer with
        # limited capital would not choose one. That reasoning stands; the
        # measurement does not support it either way.
        # SPOOR_OTMONLY=0 disables it.
        if OTM_ONLY:
            sp=x.get("spot") or 0.0
            if sp<=0:
                ATT["d OTM (no spot at the trade)"]+=1; continue
            if strike<=sp:
                ATT["d OTM (ITM/ATM call - stock substitute)"]+=1; continue
            if OTM_MIN>0 and 100.0*(strike/sp-1.0) < OTM_MIN:
                ATT["d OTM below the %.0f%% floor" % OTM_MIN]+=1; continue
        if x["size"] < LARGE_X*med:         ATT["b LARGE"]+=1; continue
        if maxput>0 and x["size"] < DOMINANT_X*maxput: ATT["c DOMINANT"]+=1; continue
        # clause e (CHEAP, premium <=4% of spot) DELETED 2026-11-08: it made the
        # detector WORSE THAN RANDOM (0.40x lift with it, 1.31x without) and
        # killed 8 of 20 UP10 cases by itself. Premium measured against SPOT is
        # a low-volatility filter, not leverage, and low-volatility names do
        # not gap 10%. See RULES_v2.md R4 e.
        ck=(sym, iso(exp), strike, "C", d2(date))
        prior=OI.get(ck); dv=VOL.get(ck)
        if prior is None:                    ATT["f OPENING (no OI)"]+=1; continue
        later=sorted(d for (s2,e2,k2,r2,d) in OI if (s2,e2,k2,r2)==(sym,iso(exp),strike,"C") and d>d2(date))
        if not later:                        ATT["f OPENING (no next OI)"]+=1; continue
        build=OI[(sym,iso(exp),strike,"C",later[0])]-prior
        if build<=0:                         ATT["f OPENING"]+=1; continue
        if dv and build>dv+0.5:              ATT["f OPENING (build>vol)"]+=1; continue
        # g SURVIVES - OI at the anchor is most of the peak built
        series=[(d,OI[(sym,iso(exp),strike,"C",d)]) for (s2,e2,k2,r2,d) in OI
                if (s2,e2,k2,r2)==(sym,iso(exp),strike,"C")]
        series.sort()
        peak=max(v for _,v in series) if series else 0
        atanch=[v for d,v in series if d<=anch]
        if not peak or not atanch:           ATT["g SURVIVES (no series)"]+=1; continue
        if atanch[-1] < SURVIVE_F*peak:      ATT["g SURVIVES"]+=1; continue
        # h SINGLE ORDER - large share of that contract's whole day
        if not dv or dv<=0:                  ATT["h SINGLE (no day vol)"]+=1; continue
        if x["size"]/dv < SHARE_MIN:         ATT["h SINGLE"]+=1; continue
        # j CREATED - the OI build must be a real fraction of the order's own
        # size. Clause f only asked whether the build was POSITIVE. A 1,000-lot
        # order in a contract whose OI rose 5 contracts cleared f and is still a
        # handover: volume without open interest means the counterparty closed
        # an existing position. Nothing was created, nobody took new risk, and
        # a roll looks exactly like this. Only reachable after h, so the order
        # is already most of the day's volume and the build is attributable.
        if build < COVER_MIN*x["size"]:      ATT["j CREATED (transfer)"]+=1; continue
        # i AGGRESSOR LEAN - tie-breaker, asymmetric. A clean SHORT lean means
        # the aggressor hit the bid and WROTE the call; no amount of size makes
        # that bullish, so it disqualifies. A clean LONG lean confirms but can
        # never fire alone. Anything else, or no quote at all, is ignored -
        # never abstain merely for want of a quote.
        # Crosses and auctions have no aggressor and are never leaned on.
        lean = None
        if not (x["cond"] & NO_AGGRESSOR):
            lean = LEANS.get((sym, date, ts, exp, float(strike), side))
        # CLAUSE i IS NOW A GATE, NOT A TIE-BREAKER.
        # The user, 2026-11-08: "So you are using the wrong detector. Ours should
        # look at long calls." Right. The premise is that somebody BOUGHT calls
        # because they knew. A WRITTEN call is the opposite trade, and with no
        # quote we cannot tell which we are looking at - so we do not have a
        # candidate, we have an unknown.
        # As a tie-breaker (ignore a missing quote) the detector fired on 60% of
        # DOWN10 cases and 0% of UP10: CHRW -11.1%, ENPH -15.9%, RBLX -18.2%,
        # all large opening CALL orders, consistent with the on-file finding that
        # the largest blocks before down gaps are 54-92% calls, MOSTLY WRITTEN.
        # SPOOR_LEANGATE=0 restores the old permissive behaviour.
        if LEAN_GATE:
            if x["cond"] & NO_AGGRESSOR:
                ATT["i no aggressor exists (abstain)"]+=1; continue
            if lean is None:
                if CHEAP_PX>0 and 0 < x.get("px",0) <= CHEAP_PX:
                    # BOUGHT BY CONSTRUCTION. Treated as a lift of the offer, so
                    # the lean test below sees a pass rather than a None - which
                    # is what it crashed on before this line existed.
                    ATT["i CHEAP so BOUGHT by construction (no quote needed)"]+=1
                    lean=1.0
                else:
                    ATT["i NO QUOTE (abstain - cannot tell long from short)"]+=1; continue
            if lean <= LEAN_MIN:
                ATT["i LEAN not long enough (wrote it or unclear)"]+=1; continue
            ATT["i LEAN long (gated through)"]+=1
        else:
            if lean is not None and lean <= LEAN_DISQUALIFY:
                ATT["i LEAN short (wrote it)"]+=1; continue
            if lean is not None and lean >= LEAN_CONFIRM:
                ATT["i LEAN long (confirmed)"]+=1
            elif lean is None:
                ATT["i LEAN no quote (ignored)"]+=1
        # R5 - activity peaked >2 sessions before the anchor and tapered
        bysess=defaultdict(float)
        for r in rs: bysess[r["date"]]+=f(r["prem"])
        if bysess:
            order_s=sorted(bysess, reverse=True)
            rank={d:i+1 for i,d in enumerate(order_s)}
            pk=max(bysess, key=bysess.get)
            if rank.get(pk,99)>3:            ATT["R5 tapered"]+=1; continue
        QUAL.append("%s %s %gC %s  %.0f lots, %.0fx median, OI+%.0f, %.0f%% of day" % (
            sym, date, strike, exp, x["size"], x["size"]/med, build, 100*x["size"]/dv))
    # HOW MANY qualifying orders, not just whether one exists.
    NQUAL[(sym_case, anch_case)] = len(QUAL)
    if len(QUAL) >= MINHITS:
        ATT["FIRED"]+=1
        return "UP10", ("[%d qualifying] " % len(QUAL)) + QUAL[0]
    if QUAL:
        ATT["under MINHITS (%d qualifying)" % len(QUAL)]+=1
    return "UNKNOWN","no order satisfied all of R4"

def lab(c):
    g=f(c.get("gap"))
    return "UP10" if g>=10 else "UP_SOME" if g>=3 else "FLAT" if g>-3 else "DN_SOME" if g>-10 else "DOWN10"
def is_target(c):
    return f(c.get("gap")) >= 3.0        # UP10 or UP_SOME - what we are detecting

calls=[]
PERCASE={}
for k,c in sealed.items():
    if k not in tape: continue
    _before=dict(ATT)
    call,why=decide(k,tape[k])
    PERCASE[k]={a:ATT[a]-_before.get(a,0) for a in ATT if ATT[a]-_before.get(a,0)>0}
    calls.append(dict(case=k, call=call, why=why, truth=lab(c), gap=f(c.get("gap")),
                      ctrl=bool(c.get("ctrl_matched"))))
# SCORE ON EVERY CONTROL, quiet and volatility-matched alike.
# The user, 2026-11-08: "In the UNSCHEDULED if we compare them by volatility,
# we will immediately throw away 45 FLAT. So we shouldn't."
# Right: volatility matching exists to stop a CROSS-SECTIONAL comparison from
# manufacturing fake separation. A per-name detector compares nothing - it
# fires or it abstains - so a quiet control is as valid a test as a volatile
# one, and quiet names are 54% of what a live scanner actually sees. The
# matched controls are not a replacement for the quiet ones, they are the HARD
# ones: a busyness-driven detector will fire on them. Where the false positives
# LAND is the diagnostic; discarding controls would hide it.
n=len(calls)
fires=[c for c in calls if c["call"]=="UP10"]
hits=[c for c in fires if c["gap"]>=3.0]
base=sum(1 for c in calls if c["gap"]>=3.0)/n if n else 0
# TWO BANDS, REPORTED SEPARATELY. The user, 2026-11-08: "I thought we have 2
# bands UP-SOME and UP10, who told you to replace it?" - right. They pay
# differently (UP10 2.2-3.9x vs UP_SOME 1.9-2.5x on real closes) and their base
# rates differ (11.3% vs 19.3% true), so merging them hides WHICH one a detector
# catches. spoor-segments: never pool.
import math as _m
def _band(lo,hi,lab):
    pool=[c for c in calls if lo<=c["gap"]<hi]
    f_=[c for c in fires if lo<=c["gap"]<hi]
    b=len(pool)/n if n else 0
    nf=len(fires); h=len(f_)
    pv=sum(_m.comb(nf,i)*b**i*(1-b)**(nf-i) for i in range(h,nf+1)) if nf and b>0 else 1.0
    print("    %-14s%7d%8d%10.0f%%%8.0f%%%8.2fx%10.2f"
          % (lab,len(pool),h,100*h/nf if nf else 0,100*b,(h/nf)/b if nf and b else 0,pv))
print("  DETECTOR RUN — one call per case, nothing averaged")
print("  scanned %d cases  |  fired %d  |  abstained %d  (coverage %.0f%%)"
      % (n, len(fires), n-len(fires), 100*len(fires)/max(n,1)))
print()
if fires:
    print("  PRECISION  %d of %d fires were真 UP10 = %.0f%%" .replace("真","")
          % (len(hits), len(fires), 100*len(hits)/len(fires)))
    print("  BASE RATE  %.0f%% of the pool went UP >=3%% (%d of %d)"
          % (100*base, sum(1 for c in calls if c["gap"]>=3.0), n))
    print("  LIFT       %.2fx" % ((len(hits)/len(fires))/base if base>0 else 0))
    print()
    print("  THE TWO BANDS, SEPARATELY (never merged)")
    print("    %-14s%7s%8s%10s%8s%8s%10s"
          % ("band","in pool","hits","precision","base","lift","P(>=hits)"))
    _band(10.0,1e9,"UP10")
    _band(3.0,10.0,"UP_SOME")
    _band(3.0,1e9,"both (for ref)")
else:
    print("  no fires — nothing to score")
print()
print("  WHAT THE FIRES ACTUALLY WERE")
print("  %-7s%-12s%9s%-11s  %s" % ("sym","anchor","gap","truth","evidence"))
for c in sorted(fires, key=lambda z:-z["gap"]):
    print("  %-7s%-12s%+8.1f%% %-11s %s" % (c["case"][0],c["case"][1],c["gap"],c["truth"],c["why"][:70]))
print()
# where do the false positives land? that is the confound, made visible
if fires:
    fp=[c for c in fires if c["truth"]!="UP10"]
    print("  WHERE THE FALSE POSITIVES LAND  (the confound, visible instead of filtered)")
    print("    %-26s%8s%10s%12s" % ("control family","in pool","fired","fire rate"))
    fams=[("volatility-matched ctrl", lambda c: c["ctrl"]),
          ("quiet FLAT",              lambda c: (not c["ctrl"]) and c["truth"]=="FLAT"),
          ("UP_SOME (+3..10%)",       lambda c: c["truth"]=="UP_SOME"),
          ("DN_SOME (-10..-3%)",      lambda c: c["truth"]=="DN_SOME")]
    for nm,fn in fams:
        pool=[c for c in calls if fn(c)]
        hit=[c for c in fires if fn(c)]
        if not pool: continue
        print("    %-26s%8d%10d%11.0f%%" % (nm,len(pool),len(hit),100*len(hit)/len(pool)))
    up=[c for c in calls if c["truth"]=="UP10"]
    upf=[c for c in fires if c["truth"]=="UP10"]
    print("    %-26s%8d%10d%11.0f%%" % ("UP10 (the target)",len(up),len(upf),
          100*len(upf)/max(len(up),1)))
    print()
    print("    if the matched-control fire rate matches the UP10 fire rate, the")
    print("    detector is reading volatility. if it is much lower, it is not.")
    print()

print("  ATTRITION — which clause rejects the most candidate orders")
for k,v in sorted(ATT.items(), key=lambda t:-t[1]):
    print("    %-26s %5d" % (k,v))
print()
print("  RECALL on the UP cases: %d of %d fired"
      % (sum(1 for c in calls if c["gap"]>=3.0 and c["call"]=="UP10"),
         sum(1 for c in calls if c["gap"]>=3.0)))
