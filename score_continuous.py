"""Score the detector on the CONTINUOUS outcome, not a band.

WHY. Every band edge is a threshold and every threshold is a degree of freedom.
Our risk set is 39 cases with 6 UP10 and ZERO UP_SOME, so splitting the up side
further gives cells of 2-3 - below the MIN_ARM=8 floor imposed to stop
degenerate bootstraps. The user, 2026-11-14: "no intermediate bands, but do some
continuous measure."

So the bands stay for REPORTING - they show the shape of a fire set at a glance -
and inference moves to the continuous outcome, which has more power and no
threshold to choose.

TWO MEASURES, and they answer different questions:

  A  LOG GAP, defined on every case. log(1 + gap/100).
     Log because a +/-X% band is NOT symmetric in return space: +10% and -10%
     are not equal moves, and a symmetric cut slightly over-counts the down side
     ([[earnings-reaction-base-rates]]). This is the INFERENCE.

  B  TRADE RETURN on the fires, from real option closes - entry at the d+1
     close (the earliest actionable moment, since OI publishes a session late),
     exit at the post-event close. This is the ECONOMICS, and it is only
     defined where we would actually have a position.

     NEVER mark at intrinsic. A flat case kept 45% of its premium with 22 days
     to run; intrinsic forced it to -100% and understated the winners too
     ([[spoor-dormant-long-candidate]]).

NULL: within-date permutation, not case-level. Cases on one date move together -
three of five October fires sat on two consecutive sessions, and a case-level
shuffle took one p-value from 0.103 to 0.037 by pretending independence
([[count-independent-dates]]).

Usage: python3.12 score_continuous.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, random, statistics as st
from collections import defaultdict

H = pathlib.Path(SPOOR_HOME)
NPERM = 20000
FLOOR, OICAP, NPRI = 2500.0, 40, 5

def nd(s):
    s = (s or "").strip()
    return "%s-%s-%s" % (s[:4], s[4:6], s[6:8]) if len(s) == 8 and s.isdigit() else s

def qk(sym, d, ts, exp, k, sd):
    try: kk = "%.2f" % float(k)
    except Exception: kk = k
    return (sym, nd(d), ts, nd(exp), kk, sd)

def load():
    Q = {}
    for r in csv.DictReader((H/"IB_nbbo_perorder_oct26.csv").open()):
        Q[qk(r["sym"], r["date"], r["ts"], r["expiry"], r["strike"], r["side"])] = r.get("aggr", "")
    OI, CL = defaultdict(dict), defaultdict(dict)
    for r in csv.DictReader((H/"DX_optcandle_perday_oct26.csv").open()):
        k = (r["under"], nd(r["expiry"]), "%.2f" % float(r["strike"]), r["side"]); d = nd(r["date"])
        for fld, tgt in (("open_interest", OI), ("close", CL)):
            try:
                v = float(r.get(fld) or "")
                if v > 0: tgt[k][d] = v
            except Exception: pass
    return Q, OI, CL

def main():
    Q, OI, CL = load()
    rows = list(csv.DictReader((H/"playground_orders.csv").open()))
    MC = json.loads((H/"mcap.json").read_text()); B = 1e9
    def f(r, k):
        try: return float(r.get(k, ""))
        except Exception: return None
    gap, sealed, sched = {}, {}, {}
    for r in rows:
        c = (r["sym"], r["anchor"]); g = f(r, "gap")
        if g is not None: gap[c] = g
        sealed[c] = r.get("sealed", ""); sched[c] = r.get("scheduled", "")
    BREACH = {("AXGN", "2026-10-28"), ("KNSA", "2026-10-27")}
    POOL = {c for c in gap if sched[c] == "yes" and sealed[c] == "1" and c not in BREACH
            and MC.get(c[0]) is not None and MC[c[0]] < 100*B}
    def oi_state(r):
        k = (r["sym"], nd(r["expiry"]), "%.2f" % float(r["strike"]), r["side"]); s = OI.get(k)
        if not s: return None
        ds = sorted(s); d = nd(r["date"])
        if d not in s: return None
        i = ds.index(d); lots = f(r, "lots") or 0
        if i+1 >= len(ds) or ds[i+1] >= r["anchor"] or lots <= 0: return None
        pri = [s[ds[j]] for j in range(max(0, i-NPRI), i)]
        if len(pri) < NPRI: return None
        return ((s[ds[i+1]] - s[d]) >= lots) and all(x <= OICAP for x in pri)
    scor, fired, sig = set(), set(), {}
    for r in rows:
        c = (r["sym"], r["anchor"])
        if c not in POOL or r.get("side") != "C" or r.get("leg_type") != "SINGLE": continue
        if (f(r, "premium") or 0) < FLOOR: continue
        k = qk(r["sym"], r["date"], r["ts"], r["expiry"], r["strike"], r["side"])
        stt = oi_state(r)
        if k in Q and stt is not None:
            scor.add(c)
            if Q[k] == "LONG" and stt is True:
                fired.add(c)
                if c not in sig or nd(r["date"]) < nd(sig[c]["date"]): sig[c] = r
    import math
    lg = {c: math.log1p(gap[c]/100.0) for c in scor}
    F = sorted(fired); N = sorted(scor - fired)
    print("CONTINUOUS SCORING - risk set %d cases (%d fires, %d not), %d dates"
          % (len(scor), len(F), len(N), len({c[1] for c in scor})))
    print()
    print("A. LOG GAP  (log(1+gap/100), defined on every case)")
    mf, mn = st.mean(lg[c] for c in F), st.mean(lg[c] for c in N)
    medf, medn = st.median(lg[c] for c in F), st.median(lg[c] for c in N)
    print("     fires      mean %+.4f   median %+.4f   (%+.1f%% / %+.1f%% in price terms)"
          % (mf, medf, 100*(math.exp(mf)-1), 100*(math.exp(medf)-1)))
    print("     not fired  mean %+.4f   median %+.4f   (%+.1f%% / %+.1f%%)"
          % (mn, medn, 100*(math.exp(mn)-1), 100*(math.exp(medn)-1)))
    obs = mf - mn
    # rank statistic: AUC of fired vs not on the continuous outcome
    pairs = sum(1 for a in F for b in N if lg[a] > lg[b]) + 0.5*sum(1 for a in F for b in N if lg[a] == lg[b])
    auc = pairs/(len(F)*len(N))
    print("     difference in means %+.4f  (%+.1f pt of log return)" % (obs, 100*obs))
    print("     rank AUC of fires over non-fires  %.3f" % auc)
    # WITHIN-DATE permutation
    bydate = defaultdict(list)
    for c in scor: bydate[c[1]].append(c)
    random.seed(20261114)
    nd_, na = 0, 0
    for _ in range(NPERM):
        lab = {}
        for d, cs in bydate.items():
            vs = [lg[c] for c in cs]; random.shuffle(vs); lab.update(zip(cs, vs))
        m1 = st.mean(lab[c] for c in F); m0 = st.mean(lab[c] for c in N)
        if m1 - m0 >= obs: nd_ += 1
        pp = sum(1 for a in F for b in N if lab[a] > lab[b]) + 0.5*sum(1 for a in F for b in N if lab[a] == lab[b])
        if pp/(len(F)*len(N)) >= auc: na += 1
    print("     WITHIN-DATE permutation, %d draws:  mean-difference p = %.4f   rank-AUC p = %.4f"
          % (NPERM, nd_/NPERM, na/NPERM))
    print()
    print("B. TRADE RETURN on the fires, real option closes, entry d+1 -> exit post-event")
    print("     %-6s %8s %9s %9s %9s" % ("sym", "gap%", "entry", "exit", "return"))
    rets = []
    for c in sorted(F, key=lambda c: -gap[c]):
        r = sig[c]; K = f(r, "strike")
        ck = (c[0], nd(r["expiry"]), "%.2f" % K, "C")
        ds = sorted(CL.get(ck, {})); d0 = nd(r["date"])
        nxt = [x for x in ds if x > d0]; post = [x for x in ds if x >= c[1]]
        e = CL[ck].get(nxt[0]) if nxt else None
        x = CL[ck].get(post[0]) if post else None
        if e and x is not None:
            ret = x/e - 1; rets.append(ret)
            print("     %-6s %+7.1f%% %9.2f %9.2f %+8.0f%%" % (c[0], gap[c], e, x, 100*ret))
        else:
            print("     %-6s %+7.1f%% %9s %9s %9s" % (c[0], gap[c], "-", "-", "unpriceable"))
    if rets:
        print("     %-6s %8s %9s %9s %+8.0f%%  equal-weighted" % ("", "", "", "", 100*st.mean(rets)))
        w = [x for x in rets if x > 0]; l = [x for x in rets if x <= 0]
        if w and l:
            print("     winners %d mean %+.0f%%   losers %d mean %+.0f%%   breakeven %.0f%%   observed %.0f%%"
                  % (len(w), 100*st.mean(w), len(l), 100*st.mean(l),
                     100*abs(st.mean(l))/(st.mean(w)+abs(st.mean(l))), 100*len(w)/len(rets)))

if __name__ == "__main__":
    main()
