"""WITHIN GAPPED-DOWN ONLY. A catalogue, not a comparison.

The user: "Do not bother comparing them at all. Work within a group. DOWN
gapped first." So this asks one question - when a stock crashed on its
earnings, what was in the option tape beforehand? - and answers it case by
case. No UP arm, no quiet arm, no ratios.

A BLOCK is one contract-session, pre-event, volume >= VMIN, clip (volume/count)
>= CMULT x the case's own median clip, one-sided (ask share outside 0.35-0.65).
Open vs close from dOI on the FOLLOWING session (one-session booking lag).
open_interest <= 0 is treated as MISSING, never as zero.

Each case gets ONE signature: its most striking block, ranked by
volume x clip-multiple. Cases with no qualifying block are counted as such -
that count matters as much as the rest.

Usage:  python3.12 study/spoor/within_down.py [vmin] [cmult]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, statistics as st, sys
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
VMIN = float(sys.argv[1]) if len(sys.argv) > 1 else 500
CMULT = float(sys.argv[2]) if len(sys.argv) > 2 else 5.0
NEAR = 10

def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d

CON = defaultdict(dict); gap = {}
for r in csv.DictReader(open(H / "panel_sched.csv")):
    if r["grp"] != "EARN_GAP_DOWN": continue
    oi = f(r["open_interest"])
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = dict(
        half=r["half"], oi=(oi if oi > 0 else None), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        c=f(r["close"]), K=f(r["strike"]), side=r["side"], spot=f(r["spot"]),
        dte=f(r["dte"]))
    gap[(r["sym"], r["anchor"])] = f(r["gap"])

clips = defaultdict(list); sess = defaultdict(set)
for (sym, anch, con), days in CON.items():
    for d, rr in days.items():
        if rr["half"] != "PRE": continue
        sess[(sym, anch)].add(d)
        if rr["cnt"] > 0 and rr["v"] > 0: clips[(sym, anch)].append(rr["v"] / rr["cnt"])
medclip = {k: st.median(v) for k, v in clips.items() if v}

BLK = defaultdict(list)
for (sym, anch, con), days in CON.items():
    case = (sym, anch); mc = medclip.get(case)
    if not mc: continue
    order = sorted(sess[case])
    for d in sorted(days):
        rr = days[d]
        if rr["half"] != "PRE" or rr["v"] < VMIN or rr["cnt"] <= 0: continue
        clip = rr["v"] / rr["cnt"]
        if clip < CMULT * mc: continue
        if d not in order or len(order) - 1 - order.index(d) > NEAR: continue
        nxt = [x for x in sorted(days) if x > d]
        if not nxt or days[nxt[0]]["oi"] is None or rr["oi"] is None: continue
        doi = days[nxt[0]]["oi"] - rr["oi"]
        tot = rr["a"] + rr["b"]
        if tot <= 0: continue
        ask = rr["a"] / tot
        if 0.35 < ask < 0.65: continue
        # bought + OI up   = LONG        (bought to open)
        # sold   + OI up   = SHORT       (written to open)
        # sold   + OI down = SOLD-CLOSE  (a long position liquidated)
        # bought + OI down = BUY-CLOSE   (a short position bought back)
        bought = ask >= 0.65
        if bought and doi > 0:    pre_ = "LONG "
        elif not bought and doi > 0: pre_ = "SHORT "
        elif not bought and doi < 0: pre_ = "SOLD-CLOSE "
        else:                     pre_ = "BUY-CLOSE "
        kind = pre_ + ("PUT" if rr["side"] == "P" else "CALL")
        BLK[case].append(dict(con=con, date=d, v=rr["v"], clip=clip,
            mult=clip / mc, ask=ask, doi=doi, kind=kind, K=rr["K"],
            spot=rr["spot"], dte=rr["dte"], close=rr["c"],
            sb=len(order) - 1 - order.index(d), score=rr["v"] * (clip / mc)))

cases = sorted(gap)
print(f"  GAPPED DOWN after earnings: {len(cases)} cases collected so far")
print(f"  median gap {st.median([gap[c] for c in cases]):+.1f}%   "
      f"range {min(gap.values()):+.0f}% to {max(gap.values()):+.0f}%")
print(f"  blocks: volume >= {VMIN:.0f}, clip >= {CMULT:.0f}x the case's own "
      f"median, within {NEAR} sessions\n")

sig = {}
for c in cases:
    v = BLK.get(c)
    sig[c] = max(v, key=lambda b: b["score"]) if v else None
have = [c for c in cases if sig[c]]
print(f"  cases with at least one block : {len(have)} of {len(cases)}  "
      f"({100*len(have)/len(cases):.0f}%)")
print(f"  cases with NOTHING            : {len(cases)-len(have)}  "
      f"({100*(len(cases)-len(have))/len(cases):.0f}%)\n")

print("  THE DOMINANT SIGNATURE OF EACH CRASH")
print("  %-14s%8s%8s%12s%12s%12s"
      % ("signature", "cases", "% of all", "med volume", "med clipx", "med sess"))
cnt = defaultdict(list)
for c in have: cnt[sig[c]["kind"]].append(sig[c])
for k, v in sorted(cnt.items(), key=lambda kv: -len(kv[1])):
    print("  %-14s%8d%7.0f%%%12.0f%11.0fx%12.0f"
          % (k, len(v), 100*len(v)/len(cases), st.median(b["v"] for b in v),
             st.median(b["mult"] for b in v), st.median(b["sb"] for b in v)))
print("  %-14s%8d%7.0f%%" % ("(nothing)", len(cases)-len(have),
                             100*(len(cases)-len(have))/len(cases)))

print("\n  HOW MANY BLOCKS DOES A CRASH HAVE?")
for lo, hi, l in ((1,1,'exactly 1'),(2,3,'2-3'),(4,9,'4-9'),(10,999,'10+')):
    g = [c for c in have if lo <= len(BLK[c]) <= hi]
    if not g: continue
    print("    %-12s%5d cases  (%2.0f%%)   dominant signature: %s"
          % (l, len(g), 100*len(g)/len(cases),
             ", ".join("%s %d" % (k, sum(1 for c in g if sig[c]["kind"] == k))
                       for k in sorted({sig[c]["kind"] for c in g}))))

print("\n  THE FIFTEEN CLEAREST TRACES (by volume x clip multiple)")
print("  %-7s%-11s%-12s%8s%7s%7s%7s%8s%6s%6s  %s"
      % ("sym", "anchor", "contract", "vol", "clip", "xmed", "ask%", "dOI", "sess", "gap", "signature"))
for c in sorted(have, key=lambda c: -sig[c]["score"])[:15]:
    b = sig[c]
    print("  %-7s%-11s%-12s%8.0f%7.0f%7.0f%7.2f%8.0f%6d%+6.0f  %s"
          % (c[0], c[1], b["con"][-9:], b["v"], b["clip"], b["mult"], b["ask"],
             b["doi"], b["sb"], gap[c], b["kind"]))

print("\n\n  ======== DETAIL: DO THE SIGNATURES DIFFER IN ANYTHING ELSE? ========")
RIGHT = {"SHORT CALL", "LONG PUT"}
WRONG = {"SHORT PUT", "LONG CALL"}
def grp_of(c):
    if not sig[c]: return "no block"
    k = sig[c]["kind"]
    return "right side" if k in RIGHT else ("wrong side" if k in WRONG else "closed")

print("  %-13s%7s%10s%10s%10s%10s%10s%10s"
      % ("group", "cases", "med gap", "mean gap", "worst", "med mny", "med dte", "med sess"))
for g in ("right side", "wrong side", "closed", "no block"):
    cs = [c for c in cases if grp_of(c) == g]
    if not cs: continue
    gaps = [gap[c] for c in cs]
    if g == "no block":
        print("  %-13s%7d%10.1f%10.1f%10.0f%10s%10s%10s"
              % (g, len(cs), st.median(gaps), st.mean(gaps), min(gaps), "-", "-", "-"))
        continue
    mn = [sig[c]["K"]/sig[c]["spot"] for c in cs if sig[c]["spot"]]
    print("  %-13s%7d%10.1f%10.1f%10.0f%10.2f%10.0f%10.0f"
          % (g, len(cs), st.median(gaps), st.mean(gaps), min(gaps),
             st.median(mn), st.median(sig[c]["dte"] for c in cs),
             st.median(sig[c]["sb"] for c in cs)))

print("\n  BY INDIVIDUAL SIGNATURE")
print("  %-16s%7s%10s%10s%11s%10s%10s"
      % ("signature", "cases", "med gap", "med mny", "med clipx", "med dte", "med sess"))
for k, v in sorted(cnt.items(), key=lambda kv: -len(kv[1])):
    cs = [c for c in have if sig[c]["kind"] == k]
    mn = [sig[c]["K"]/sig[c]["spot"] for c in cs if sig[c]["spot"]]
    print("  %-16s%7d%10.1f%10.2f%10.0fx%10.0f%10.0f"
          % (k, len(cs), st.median(gap[c] for c in cs),
             st.median(mn) if mn else 0, st.median(sig[c]["mult"] for c in cs),
             st.median(sig[c]["dte"] for c in cs),
             st.median(sig[c]["sb"] for c in cs)))

print("\n  THRESHOLD SWEEP - does the right/wrong mix shift with the bar?")
print("  %-22s%8s%9s%9s%9s%9s"
      % ("block bar", "cases", "right", "wrong", "closed", "none"))
import importlib
for vm, cm in ((500,5),(1000,10),(2000,10),(2000,20),(5000,20),(5000,50)):
    B2 = defaultdict(list)
    for (sym, anch, con), days in CON.items():
        case = (sym, anch); mc = medclip.get(case)
        if not mc: continue
        order = sorted(sess[case])
        for d in sorted(days):
            rr = days[d]
            if rr["half"] != "PRE" or rr["v"] < vm or rr["cnt"] <= 0: continue
            cl = rr["v"]/rr["cnt"]
            if cl < cm*mc: continue
            if d not in order or len(order)-1-order.index(d) > NEAR: continue
            nx = [x for x in sorted(days) if x > d]
            if not nx or days[nx[0]]["oi"] is None or rr["oi"] is None: continue
            doi = days[nx[0]]["oi"] - rr["oi"]
            tt = rr["a"]+rr["b"]
            if tt <= 0: continue
            ak = rr["a"]/tt
            if 0.35 < ak < 0.65: continue
            bq = ak >= 0.65
            kk = ("LONG " if bq and doi>0 else "SHORT " if (not bq and doi>0)
                  else "SOLD-CLOSE " if (not bq and doi<0) else "BUY-CLOSE ") + \
                 ("PUT" if rr["side"]=="P" else "CALL")
            B2[case].append(dict(kind=kk, score=rr["v"]*(cl/mc)))
    s2 = {c: (max(B2[c], key=lambda b: b["score"])["kind"] if B2.get(c) else None)
          for c in cases}
    r = sum(1 for c in cases if s2[c] in RIGHT)
    w = sum(1 for c in cases if s2[c] in WRONG)
    cl2 = sum(1 for c in cases if s2[c] and s2[c] not in RIGHT and s2[c] not in WRONG)
    n = sum(1 for c in cases if not s2[c])
    tot2 = r+w+cl2
    print("  vol>=%-5d clip>=%-3dx%8d%8.0f%%%8.0f%%%8.0f%%%8.0f%%"
          % (vm, cm, len(cases), 100*r/max(tot2,1), 100*w/max(tot2,1),
             100*cl2/max(tot2,1), 100*n/len(cases)))
