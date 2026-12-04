"""TEST_CLEAN.csv - the SPEC'S UNIVERSE, every defect FLAGGED, nothing dropped.

PURPOSE, stated by the user 2026-11-13: "We are building this set to test
cleanly the previous encouraging result (10 UP+ from 29 fires) with our frozen
filter and then possibly with SINGLE LEGGED put writes addition."

So it must be fit for THREE things, and an earlier draft was fit for none:
  1. FROZEN_conflict's UP arm. Its universe is vol20 in [250, 25,000] - NOT
     thin-only. The 29-fire result was measured on the whole pool, so a
     thin-only file cannot reproduce it. `band` marks THIN (<2,000) vs MID so
     the thin subset is still one filter away.
  2. The VETO, which needs PUT orders in the same cases - so both sides are
     kept, never filtered to calls.
  3. The single-legged PUT WRITE arm - same reason, plus `aggr` must be able
     to say SHORT.

And the clause that decided everything earlier is now COMPUTED here rather
than left to the caller: `oi_held`, the published-OI "still open at anchor-1"
test. Doing it per-analysis is how it ended up measured two different ways.

TWO INFERENCES, BOTH AT THE USER'S INSTRUCTION 2026-11-13, BOTH LABELLED:

  leg_type  "LEG_INFERRED is OK, infer." A blank IB code is uppercase `I`,
            SINGLE-LEG AUTO ELECTRONIC, which IB does not pass through.
            46.2% blank here against dxFeed's `I` at 45.8%, and dxFeed's
            independent spread_leg is False on 100% of its `I` prints.
            `leg_src` = STATED | INFERRED_BLANK.

  aggressor "UNSIGNABLE_INSIDE ok no agressor, infer trade." A trade INSIDE
            the spread has no exchange-stated aggressor, but the quote rule
            applies: above the mid is a buy, below is a sell. This holds even
            for price-improvement auctions - a customer BUY is improved DOWN
            FROM THE ASK, so it still lands above the mid. Exactly at the mid
            stays UNKNOWN; there is no tick test available here.
            Exactly at the mid, the TICK TEST applies instead - the user,
            2026-11-13: "Infer also buy looking at opposite trade." Compare
            with the PREVIOUS trade in the same contract: an uptick is a buy,
            a downtick a sell, and a zero tick inherits the last non-zero
            direction. This is the Lee-Ready fallback and it is used ONLY
            where the quote rule cannot decide.
            `aggr_src` = STATED | INFERRED_LEAN | INFERRED_TICK. Every result
            must be reportable at each level, because lean also measures the
            routing channel ([[aggressor-lean-is-an-attribute]]).

dOI IS RECOMPUTED FROM THE PUBLISHED OI SERIES, not taken from
playground_orders. That field came from OI recorded only on contract-days one
of our captured orders touched (median 4 sessions per contract), which is why
93 orders carried a dOI EXCEEDING that session's volume - arithmetically
impossible, an OI/volume source mismatch. The published daily series has every
session the contract existed.

Flags, never deletions: a clause can exclude explicitly, and the exclusion is
visible and reversible.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, os, sys
sys.path.insert(0, SPOOR_HOME)
from thin_def import is_thin, is_tradeable, premium_ok, VOL as VOL20
from collections import Counter, defaultdict
H = _os.path.join(SPOOR_HOME, "")
MULTI = {"f","g","i","j","o","h","p"}
SINGLE_STATED = {"I","a","c","S","b","e","k","n","v","l"}

def nd(s):
    s = (s or "").strip()
    return "%s-%s-%s" % (s[:4],s[4:6],s[6:8]) if len(s)==8 and s.isdigit() else s
def key(sym,d,ts,exp,k,sd):
    try: kk = "%.2f" % float(k)
    except Exception: kk = k
    return (sym, nd(d), ts, nd(exp), kk, sd)
def f(x):
    try: return float(x)
    except Exception: return None
def dxs(sym,exp,k,sd):
    e = nd(exp).replace("-","")[2:]; kf = float(k)
    ks = str(int(kf)) if abs(kf-int(kf))<1e-9 else ("%g"%kf)
    return ".%s%s%s%s" % (sym,e,sd,ks)

eq = json.load(open(H+"broad_daily.json"))
def sess(s): return sorted(x for x in eq.get(s,{}) if eq[s].get(x))
Q = {}
for r in csv.DictReader(open(H+"IB_nbbo_perorder_oct26.csv")):
    Q[key(r["sym"],r["date"],r["ts"],r["expiry"],r["strike"],r["side"])] = r
OI = defaultdict(dict); VOL = defaultdict(dict)
for fn in ("DX_optcandle_perday_oct26.csv","tns_oi.csv"):
    if not os.path.exists(H+fn): continue
    for r in csv.DictReader(open(H+fn)):
        v = f(r["open_interest"])
        if v: OI[r["contract"]][r["date"]] = v
        vv = f(r.get("volume"))
        if vv is not None: VOL[r["contract"]][r["date"]] = vv
WL = {(r["sym"],r["anchor"]) for r in csv.DictReader(open(H+"IB_nbbo_worklist_oct26.csv"))}
# ---- per-contract trade sequence, for the TICK TEST ----------------------
SEQ = defaultdict(list)
for _r in csv.DictReader(open(H+"playground_orders.csv")):
    if _r.get("is_anchor") != "0": continue
    _p = f(_r.get("price"))
    if _p is None: continue
    SEQ[(_r["sym"],_r["anchor"],_r["expiry"],_r["strike"],_r["side"])].append((_r["ts"], _p))
for _k in SEQ: SEQ[_k].sort()
def tick_side(ck, ts, px):
    """uptick -> LONG, downtick -> SHORT, zero tick -> last non-zero direction."""
    seq = SEQ.get(ck) or []
    prev = [(t,p) for t,p in seq if t < ts]
    if not prev: return None
    last = prev[-1][1]
    if px > last: return "LONG"
    if px < last: return "SHORT"
    # zero tick: walk back to the last price change
    for i in range(len(prev)-1, 0, -1):
        if prev[i][1] != prev[i-1][1]:
            return "LONG" if prev[i][1] > prev[i-1][1] else "SHORT"
    return None
COLS = ["sym","anchor","segment","gap","band","vol20","date","ts","expiry","strike",
        "side","price","lots","premium","cond","leg_type","leg_src",
        "n_contracts_at_instant","outright","bid","ask","lean","aggr","aggr_eff",
        "aggr_src","quote_src",
        "doi_pub","doi_src","doi_pre_anchor","day_vol_pub","conversion","oi_series",
        "oi_held","flags"]
out = []; fl = Counter()
for r in csv.DictReader(open(H+"playground_orders.csv")):
    c = (r["sym"], r["anchor"])
    if r.get("is_anchor") != "0": continue
    v = VOL20.get(r["sym"])
    # THE SPEC'S UNIVERSE: vol20 in [250, 25,000]. Unclassified names are kept
    # and marked, never silently admitted or dropped.
    if v is not None and not (250 <= v <= 25000): continue
    band = ("THIN" if (v is not None and v < 2000) else
            "MID" if v is not None else
            ("THIN?" if is_thin(*c) else "UNKNOWN"))
    if not premium_ok(r["premium"]): continue
    flags = []
    cd = {x for x in (r.get("cond") or "").split(",") if x}
    if cd & MULTI: lt, ls = "MULTI", "STATED"
    elif cd & SINGLE_STATED: lt, ls = "SINGLE", "STATED"
    elif not cd: lt, ls = "SINGLE", "INFERRED_BLANK"; flags.append("LEG_INFERRED")
    else: lt, ls = "UNKNOWN", "STATED"; flags.append("LEG_UNKNOWN")
    try: nc = int(float(r.get("n_contracts_at_instant") or 1))
    except Exception: nc = None
    outr = int(lt == "SINGLE" and nc == 1)
    q = Q.get(key(r["sym"],r["date"],r["ts"],r["expiry"],r["strike"],r["side"]))
    if not q:
        flags.append("NO_QUOTE")
        if c not in WL: flags.append("NEVER_QUEUED")
        bid = ask = ln = aggr = qs = ""
    else:
        bid,ask,ln,aggr,qs = (q.get("bid",""),q.get("ask",""),q.get("lean",""),
                              q.get("aggr",""),q.get("quote_src",""))
        b,a = f(bid), f(ask)
        if b is not None and a is not None and a <= b: flags.append("QUOTE_LOCKED_OR_CROSSED")
        if f(ln) is not None and abs(f(ln)) > 1.0001: flags.append("LEAN_OUT_OF_RANGE")
        if aggr == "INSIDE": flags.append("INSIDE_SIDE_INFERRED")
    # ---- EFFECTIVE AGGRESSOR: stated where the exchange says so, else the
    # quote rule on the lean. Provenance kept in aggr_src.
    aggr_eff = ""; aggr_src = ""
    if aggr in ("LONG","SHORT"):
        aggr_eff, aggr_src = aggr, "STATED"
    elif aggr == "INSIDE":
        lv = f(ln)
        if lv is None:
            ck = (r["sym"],r["anchor"],r["expiry"],r["strike"],r["side"])
            t = tick_side(ck, r["ts"], f(r.get("price")))
            if t: aggr_eff, aggr_src = t, "INFERRED_TICK"
            else: flags.append("INSIDE_NO_LEAN")
        elif lv > 0: aggr_eff, aggr_src = "LONG", "INFERRED_LEAN"
        elif lv < 0: aggr_eff, aggr_src = "SHORT", "INFERRED_LEAN"
        else:
            ck = (r["sym"],r["anchor"],r["expiry"],r["strike"],r["side"])
            t = tick_side(ck, r["ts"], f(r.get("price")))
            if t: aggr_eff, aggr_src = t, "INFERRED_TICK"
            else: flags.append("AT_MID_NO_PRIOR_TRADE")
    # ---- dOI from the PUBLISHED series -----------------------------------
    con = dxs(r["sym"],r["expiry"],r["strike"],r["side"])
    ser, vser = OI.get(con), VOL.get(con)
    doi_pub = ""; doi_src = ""; dayvol = ""; conv = ""
    if not ser: flags.append("NO_OI_SERIES")
    else:
        ds = sorted(ser)
        d0 = nd(r["date"])
        later = [x for x in ds if x > d0]
        if d0 in ser and later:
            doi_pub = ser[later[0]] - ser[d0]; doi_src = "PUBLISHED"
            if vser is not None and vser.get(d0):
                dayvol = vser[d0]
                conv = round(doi_pub/dayvol, 4)
                # ARITHMETIC: a build cannot exceed that session's volume
                if doi_pub > dayvol: flags.append("DOI_EXCEEDS_VOLUME")
        else:
            flags.append("OI_MISSING_AT_NEEDED_SESSIONS")
    # ---- NOT CLOSED, from PUBLISHED OI: still >=80% of the post-build level
    # at the last pre-anchor session. Computed HERE so every analysis uses the
    # same test - measuring it two ways is what produced 2.18x and 1.19x for
    # the same arm on 2026-11-13.
    oi_held = ""
    if ser:
        ds2 = sorted(ser); d0 = nd(r["date"])
        later = [x for x in ds2 if x > d0]
        pre_a = [x for x in ds2 if x < r["anchor"]]
        if d0 in ser and later and pre_a and later[0] < r["anchor"]:
            oi_held = int(ser[pre_a[-1]] >= 0.80*ser[later[0]])
        else:
            flags.append("OI_HELD_UNDECIDABLE")
    sd = sess(r["sym"]); pre = ""
    if r["date"] in sd:
        i = sd.index(r["date"])
        pre = int(i+1 < len(sd) and sd[i+1] < r["anchor"])
        if not pre: flags.append("DOI_WINDOW_REACHES_ANCHOR")
    for x in flags: fl[x] += 1
    out.append({**{k: r.get(k,"") for k in ("sym","anchor","segment","gap","date","ts",
        "expiry","strike","side","price","lots","premium","cond")},
        "leg_type":lt,"leg_src":ls,"n_contracts_at_instant":nc if nc is not None else "",
        "outright":outr,"bid":bid,"ask":ask,"lean":ln,"aggr":aggr,
        "aggr_eff":aggr_eff,"aggr_src":aggr_src,"quote_src":qs,
        "doi_pub":doi_pub,"doi_src":doi_src,"doi_pre_anchor":pre,"day_vol_pub":dayvol,
        "conversion":conv,"oi_series":int(bool(ser)),"oi_held":oi_held,
        "band":band,"vol20":("%.0f"%v) if v is not None else "",
        "flags":"|".join(flags)})
with open(H+"TEST_CLEAN.csv","w",newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=COLS, extrasaction="ignore"); w.writeheader()
    for r in out: w.writerow(r)
n = len(out)
print("TEST_CLEAN.csv  %d orders, %d cases. dOI and oi_held from PUBLISHED OI." %
      (n, len({(r["sym"],r["anchor"]) for r in out})))
bb = Counter(r["band"] for r in out)
print("  band: %s" % dict(bb.most_common()))
print("  cases by band: %s" % dict(Counter(
      r["band"] for r in {(x["sym"],x["anchor"]):x for x in out}.values()).most_common()))
print("  %-34s %5s %7s" % ("flag","count","share"))
for k,v in fl.most_common(): print("  %-34s %5d %6.1f%%" % (k,v,100*v/n))
def usable(rs):
    return [r for r in rs if r["outright"] and r["doi_pre_anchor"] == 1
            and r["oi_held"] != "" and "DOI_EXCEEDS_VOLUME" not in r["flags"]]
print()
print("  aggr_src: %s" % dict(Counter(r["aggr_src"] or "none" for r in out).most_common()))
print()
print("  FITNESS at each inference level:")
print("    %-32s %13s %13s %13s" % ("","STATED","+LEAN","+TICK"))
for lbl, side, want in (("UP arm (bought calls)","C","LONG"),
                        ("VETO (bought puts)","P","LONG"),
                        ("single-legged PUT WRITES","P","SHORT")):
    cells=[]
    for srcs in (("STATED",),("STATED","INFERRED_LEAN"),("STATED","INFERRED_LEAN","INFERRED_TICK")):
        u = usable([r for r in out if r["side"]==side and r["aggr_eff"]==want
                    and r["aggr_src"] in srcs])
        cells.append("%4d o/%3d c" % (len(u),len({(r["sym"],r["anchor"]) for r in u})))
    print("    %-32s %13s %13s %13s" % (lbl,*cells))
