"""Black-Scholes delta of the pre-crash blocks, from the collected IV.

The panel has no greeks - DXFeed candles carry imp_volatility but not delta -
so delta is computed. Worth doing properly: moneyness alone means different
things at different IV. A 0.90 strike at 100% IV and 15 days is a far higher
delta than the same strike at 40% IV.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, math, pathlib, statistics as st
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
R = 0.04
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
def N(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))
def delta(side, S, K, iv, dte):
    if not (S > 0 and K > 0 and iv > 0 and dte > 0): return None
    T = dte / 365.0
    try:
        d1 = (math.log(S / K) + (R + 0.5 * iv * iv) * T) / (iv * math.sqrt(T))
    except (ValueError, ZeroDivisionError):
        return None
    return N(d1) if side == "C" else N(d1) - 1.0

CON = defaultdict(dict); gap = {}
for r in csv.DictReader(open(H / "panel_sched.csv")):
    if r["grp"] != "EARN_GAP_DOWN": continue
    oi = f(r["open_interest"])
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = dict(
        half=r["half"], oi=(oi if oi > 0 else None), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        K=f(r["strike"]), side=r["side"], spot=f(r["spot"]),
        dte=f(r["dte"]), iv=f(r["imp_volatility"]), c=f(r["close"]))
    gap[(r["sym"], r["anchor"])] = f(r["gap"])

clips = defaultdict(list); sess = defaultdict(set)
for k, days in CON.items():
    for d, rr in days.items():
        if rr["half"] != "PRE": continue
        sess[(k[0], k[1])].add(d)
        if rr["cnt"] > 0 and rr["v"] > 0: clips[(k[0], k[1])].append(rr["v"]/rr["cnt"])
medclip = {k: st.median(v) for k, v in clips.items() if v}

BLK = defaultdict(list)
for (sym, anch, con), days in CON.items():
    case = (sym, anch); mc = medclip.get(case)
    if not mc: continue
    order = sorted(sess[case])
    for d in sorted(days):
        rr = days[d]
        if rr["half"] != "PRE" or rr["v"] < 500 or rr["cnt"] <= 0: continue
        cl = rr["v"]/rr["cnt"]
        if cl < 5*mc: continue
        if d not in order or len(order)-1-order.index(d) > 10: continue
        nx = [x for x in sorted(days) if x > d]
        if not nx or days[nx[0]]["oi"] is None or rr["oi"] is None: continue
        doi = days[nx[0]]["oi"] - rr["oi"]
        tt = rr["a"]+rr["b"]
        if tt <= 0: continue
        ak = rr["a"]/tt
        if 0.35 < ak < 0.65: continue
        bq = ak >= 0.65
        kind = ("LONG " if bq and doi>0 else "SHORT " if (not bq and doi>0)
                else "SOLD-CLOSE " if (not bq and doi<0) else "BUY-CLOSE ") + \
               ("PUT" if rr["side"]=="P" else "CALL")
        dl = delta(rr["side"], rr["spot"], rr["K"], rr["iv"], rr["dte"])
        BLK[case].append(dict(kind=kind, score=rr["v"]*(cl/mc), v=rr["v"],
            mult=cl/mc, delta=dl, iv=rr["iv"], dte=rr["dte"],
            mny=(rr["K"]/rr["spot"]) if rr["spot"] else None,
            prem=rr["v"]*rr["c"]*100, side=rr["side"], sb=len(order)-1-order.index(d)))

cases = sorted(gap)
sig = {c: (max(BLK[c], key=lambda b: b["score"]) if BLK.get(c) else None) for c in cases}
have = [c for c in cases if sig[c]]
print(f"  GAPPED DOWN: {len(cases)} cases, {len(have)} with a block")
iv_ok = sum(1 for c in have if sig[c]["iv"] > 0)
print(f"  blocks with usable IV: {iv_ok} of {len(have)}\n")
print("  DELTA OF THE DOMINANT BLOCK, by signature")
print("  %-16s%7s%11s%10s%10s%10s%11s"
      % ("signature", "cases", "med delta", "10th", "90th", "med IV", "med dte"))
by = defaultdict(list)
for c in have: by[sig[c]["kind"]].append(sig[c])
for k, v in sorted(by.items(), key=lambda kv: -len(kv[1])):
    dl = [b["delta"] for b in v if b["delta"] is not None]
    if not dl: continue
    dl_s = sorted(dl)
    print("  %-16s%7d%11.3f%10.3f%10.3f%10.2f%11.0f"
          % (k, len(v), st.median(dl), dl_s[int(.1*len(dl_s))],
             dl_s[int(.9*len(dl_s))], st.median(b["iv"] for b in v if b["iv"]>0),
             st.median(b["dte"] for b in v)))

print("\n  ALL PUT BLOCKS (not just dominant) by delta band")
puts = [b for c in cases for b in BLK.get(c, []) if b["side"] == "P" and b["delta"] is not None]
print(f"  {len(puts)} put blocks in {len({c for c in cases if any(b['side']=='P' for b in BLK.get(c,[]))})} cases")
print("  %-18s%8s%10s%12s%12s%12s"
      % ("delta band", "blocks", "% LONG", "med vol", "med clipx", "med prem $"))
for lo, hi, l in ((-1.0,-0.60,"-1.00..-0.60 ITM"),(-0.60,-0.40,"-0.60..-0.40 NTM"),
                  (-0.40,-0.20,"-0.40..-0.20"),(-0.20,-0.10,"-0.20..-0.10"),
                  (-0.10,-0.03,"-0.10..-0.03 far"),(-0.03,0.0,"-0.03..0 wing")):
    g = [b for b in puts if lo <= b["delta"] < hi]
    if len(g) < 3: continue
    nl = sum(1 for b in g if b["kind"] == "LONG PUT")
    print("  %-18s%8d%9.0f%%%12.0f%11.0fx%12.0f"
          % (l, len(g), 100*nl/len(g), st.median(b["v"] for b in g),
             st.median(b["mult"] for b in g), st.median(b["prem"] for b in g)))
