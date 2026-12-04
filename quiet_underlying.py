"""THE ORDER THAT ISN'T A REACTION. Pre-test on the TnS playground.

THE IDEA, inverted from a measured fact. [[option-flow-is-reactive]]: option
prints FOLLOW stock moves 3-12x more often than they precede them. We have only
ever used that as a WARNING. Inverted it is a filter: if nearly all option flow
is a reaction to a move that already happened, then an order placed into a FLAT,
QUIET underlying is the rare one reacting to nothing on the screen.

WHY IT IS NOT THE 16TH ACTIVITY PROXY. It is a statement about the ABSENCE of
UNDERLYING activity, conditional on OPTION activity - a different instrument, so
it cannot collapse onto the option-volume/IV axis by construction
([[iv-is-the-benchmark]]). It is also the per-order form of the user's own
reading of the O/S idea: "when this ratio spikes quietly on a low-volume
consolidation day" - the DENOMINATOR being quiet is the whole claim, and a daily
ratio is far too coarse to express it.

PRE-SPECIFIED, no sweeping. For each order, the 30 minutes of underlying bars
strictly BEFORE its timestamp:
    move  = |close(t-1) / close(t-30) - 1|
    vol   = sum of underlying volume over the window
Each is converted to a PERCENTILE WITHIN THAT NAME's own window distribution, so
no cross-name threshold is needed and liquidity differences cannot leak in.
    QUIET = move percentile < 0.25 AND volume percentile < 0.25
    LOUD  = move percentile > 0.75 (the reaction population, as a control)

INFERENCE: the statistic is ORDER-level, the permutation is CASE-level - shuffle
which cases are UP10, keep every order's case membership
([[feedback-one-stock-per-event]], [[count-independent-dates]]).

COVERAGE WAS CHECKED FIRST and is balanced: per-case minute-bar coverage is a
median 100% for UP10 and for non-UP10 alike, unlike oi_prior
([[oi-coverage-selected-on-outcome]]).

FITTING POOL. A positive here is a SCREEN - "worth spending FRESHNOV on" - never
evidence.
"""
import csv, collections, random, bisect
from math import log, sqrt, erf
from datetime import datetime, timedelta

def N(x): return 0.5*(1+erf(x/sqrt(2)))
def bs(S,K,T,s):
    d1=(log(S/K)+0.5*s*s*T)/(s*sqrt(T)); return S*N(d1)-K*N(d1-s*sqrt(T))
def iv(S,K,T,px):
    lo,hi=1e-4,8.0
    if px<=max(S-K,0)+1e-9 or px>=S: return None
    for _ in range(60):
        m=.5*(lo+hi)
        if bs(S,K,T,m)<px: lo=m
        else: hi=m
    return .5*(lo+hi)
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d

# ---- underlying minute bars, per name, as sorted (minute, close, volume) ----
bars=collections.defaultdict(list)
for r in csv.DictReader(open("IB_eqbar_1min_oct26.csv")):
    c,v=f(r["close"]),f(r["volume"],0.0)
    if c is None: continue
    bars[r["sym"]].append((r["minute_utc"][:16], c, v))
for s in bars: bars[s].sort()
idx={s:[x[0] for x in bars[s]] for s in bars}
print("  minute bars: %d names, %d bars" % (len(bars), sum(len(v) for v in bars.values())))

WIN=30
def window(sym, ts):
    """(move, vol) over the 30 bars strictly before ts, or None."""
    if sym not in idx: return None
    key=ts[:16]
    j=bisect.bisect_left(idx[sym], key)
    if j < WIN+1: return None
    seg=bars[sym][j-WIN:j]
    if len(seg) < WIN: return None
    if seg[0][0][:10] != key[:10]: return None      # same session only
    c0,c1=seg[0][1],seg[-1][1]
    if not c0: return None
    return (abs(c1/c0-1.0), sum(x[2] for x in seg))

# ---- qualifying option orders ---------------------------------------------
BREACH={"AXGN","KNSA"}
cases=collections.defaultdict(list); gap={}
for r in csv.DictReader(open("playground_orders.csv")):
    if r["scheduled"]!="yes" or r["sym"] in BREACH: continue
    if str(r["is_anchor"]).lower() in ("true","1"): continue
    g=f(r["gap"])
    if g is None: continue
    gap[(r["sym"],r["anchor"])]=g
    if r["side"]!="C" or r["leg_type"]!="SINGLE": continue
    if int(f(r["n_contracts_at_instant"],1))!=1: continue
    S,K,T,px=f(r["spot_at_trade"]),f(r["strike"]),f(r["dte"]),f(r["price"])
    if None in (S,K,T,px) or min(S,K,T,px)<=0 or K<=S: continue
    Ty=T/365.0; s=iv(S,K,Ty,px)
    if not s or s<=.01 or s>=7.9: continue
    dl=N((log(S/K)+0.5*s*s*Ty)/(s*sqrt(Ty)))
    if not (0.25<=dl<=0.50): continue
    w=window(r["sym"], r["ts"])
    if w is None: continue
    r["_mv"],r["_vl"]=w
    cases[(r["sym"],r["anchor"])].append(r)

keys=sorted(gap); lab={k:gap[k]>=10 for k in keys}
have=sorted(cases)
nord=sum(len(v) for v in cases.values())
print("  %d orders with a usable 30-min pre-window, in %d of %d cases"
      % (nord, len(have), len(keys)))

# ---- percentile WITHIN NAME ------------------------------------------------
pm=collections.defaultdict(list); pv=collections.defaultdict(list)
for k,rs in cases.items():
    for r in rs: pm[k[0]].append(r["_mv"]); pv[k[0]].append(r["_vl"])
for s in pm: pm[s].sort(); pv[s].sort()
def pct(a,x): return bisect.bisect_left(a,x)/max(len(a),1)

lo,hi=0.25,0.75
for k,rs in cases.items():
    for r in rs:
        r["_pm"]=pct(pm[k[0]],r["_mv"]); r["_pv"]=pct(pv[k[0]],r["_vl"])

NDRAW=4000; rnd=random.Random(80808)
def test(name, fn):
    m_t=m_u=u_t=u_u=0; per={}
    for k in have:
        c=sum(1 for r in cases[k] if fn(r))
        per[k]=c; m_t+=c; u_t+=len(cases[k])-c
        if lab[k]: m_u+=c; u_u+=len(cases[k])-c
    if not m_t: print("  %-32s NO MARKED ORDERS"%name); return
    a,b=m_u/m_t, u_u/max(u_t,1); obs=a-b
    L=[lab[k] for k in have]; d=[]
    for _ in range(NDRAW):
        rnd.shuffle(L); sl=dict(zip(have,L))
        x=sum(per[k] for k in have if sl[k])
        y=sum(len(cases[k])-per[k] for k in have if sl[k])
        d.append(x/m_t - y/max(u_t,1))
    d.sort(); p=sum(1 for z in d if z>=obs)/NDRAW
    print("  %-32s marked %5d (%4.1f%%)  in-UP10 %5.1f%% vs %5.1f%%  diff %+5.1fpt"
          "  perm p95 %+5.1fpt  p=%.3f"
          %(name,m_t,100*m_t/nord,100*a,100*b,100*obs,100*d[int(.95*NDRAW)],p))

print()
test("QUIET (move<p25 AND vol<p25)", lambda r: r["_pm"]<lo and r["_pv"]<lo)
test("quiet MOVE only (<p25)",       lambda r: r["_pm"]<lo)
test("quiet VOLUME only (<p25)",     lambda r: r["_pv"]<lo)
test("LOUD (move>p75)  [control]",   lambda r: r["_pm"]>hi)
test("LOUD both (>p75 move and vol)",lambda r: r["_pm"]>hi and r["_pv"]>hi)
