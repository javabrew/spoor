"""Clean the TimeAndSale tape into ORDERS, with OPRA leg type and daily OI.

THE UNIT IS AN ORDER, NOT A PRINT. One order sweeping four venues prints four
times; counting prints makes one decision look like four and inflates every
size measure ([[order-reconstruction-method]], where six separate method bugs
each produced a wrong reading). Prints are grouped when they share
contract + timestamp + price.

WHAT dxFeed GIVES THAT IB CANNOT ([[opra-condition-codes-give-leg-type]]):
  exchange_sale_conditions  100%   - OPRA code, so LEG TYPE is stated
  aggressor_side            100%   - BUY/SELL, so BOUGHT vs WRITTEN is stated
  spread_leg                100%   - an independent multi-leg boolean
  bid_price / ask_price     100%   - so lean needs no per-trade quote request
There is no INSIDE bucket and no 69% unclassifiable tail: the IB route resolved
one quote per trade and still lost two thirds to INSIDE.

LEG TYPE: taken from the code, and CROSS-CHECKED against spread_leg. They agreed
exactly on an earlier sample (I/a/S/e -> False, g/f/j/n/k -> True), so any
disagreement is logged rather than silently resolved.

A BLANK CODE IS SINGLE-LEG, NOT UNKNOWN. IB does not pass uppercase `I`
(SINGLE-LEG AUTO ELECTRONIC) through `specialConditions`, so IB-sourced rows
carry a blank where dxFeed carries `I`: IB blank 46.2% against dxFeed `I`
45.8%, with `a` matching at 15.5/15.8, and dxFeed's independent `spread_leg`
False on 100% of its `I` prints ([[opra-condition-codes-give-leg-type]]).
This cleaner must handle BOTH tapes because today's dxFeed gap is backfillable
from IB (reqHistoricalTicks, ~4.9 weeks) - and treating blanks as UNKNOWN would
throw away 46% of any IB rows, which is exactly the defect fixed in
build_playground.py on 2026-11-13 ([[naked-single-leg-direction]]).

`leg_src` keeps the two apart: STATED when a code was present, INFERRED_BLANK
when leg type rests on the blank-is-`I` argument. Any result that depends on
leg type must be reportable both ways.

OI AND THE LAG: open interest lags one session, so the build created by an
order on session d is OI(next session) - OI(d) ([[oi-lag-and-missing-data]]).
`open_interest <= 0` is MISSING and arrives empty from tns_oi.py; a missing
endpoint leaves doi EMPTY and never 0 ([[oi-zeros-are-missing]]).

DO NOT DEDUPE ON (symbol, time, price, size). 8.41% of prints collide on that
key, which looks exactly like the IB paging duplicates that once inflated
premium by 6% ([[tape-cleaning]]). They are NOT duplicates. Settled 2026-11-13
against the published daily volume, which is ground truth:

    1,151 (contract,date) cells, tape lots / published volume
    median 1.000   p90 1.000   max 1.000   cells exceeding volume: 0

Summing EVERY print reproduces published volume exactly, so the colliding rows
are genuine split fills - two fills in the same millisecond at the same price
against the same quote, distinguished by dxFeed's `sequence`, which is part of
the event's own uniqueness key. 996 of 2,543 collision groups also span
different venues, i.e. real sweeps. Deduping would UNDERCOUNT.

The VOLUME RECONCILIATION below runs on every pass so a future paging bug
cannot pass silently.

Usage: python3.12 tns_clean.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib
from collections import defaultdict, Counter

H = pathlib.Path(SPOOR_HOME)
MULTI = {"f","g","i","j","o","h","p"}
SINGLE = {"I","a","c","S","b","e","k","n","v","l"}
COLS = ["under","contract","expiry","side","strike","date","ts","price","lots",
        "premium","n_prints","n_venues","n_contracts_at_instant","outright",
        "code","leg_type","leg_src","aggressor",
        "spread_leg","bid","ask","lean","oi_d","oi_next","doi","day_vol",
        "share_of_day","conversion","leg_disagree",
        "ib_bid","ib_ask","aggr_ib"]
# FORWARD SIGNING = IB (user decision 2026-11-17: "Use IB for forward signing").
# `aggressor` is dxFeed's STATED flag and is kept ONLY as a cross-check: on 78
# prints checked against IB's full quote sequence, 23 of the 43 it called
# BUY/SELL printed INSIDE the pre-trade NBBO ([[dxfeed-signs-inside-prints]]).
# `aggr_ib` = LONG / SHORT / INSIDE from IB's last quote strictly before the
# trade second (fill_quotes_all.py + aggr_rule.py), joined from
# IB_nbbo_perorder_oct26.csv. EMPTY until the 14:30 quote sweep has reached the
# order (orders >= $1,000 only) - empty means NOT YET SIGNED, never a value.
def _iso(e):
    e=(e or "").strip(); return "%s-%s-%s"%(e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
IBQ = {}
try:
    for _r in csv.DictReader((H/"IB_nbbo_perorder_oct26.csv").open()):
        if not _r.get("bid"): continue
        try: _k = (_r["sym"], _r["ts"], _iso(_r["expiry"]), float(_r["strike"]), _r["side"])
        except Exception: continue
        IBQ[_k] = (_r["bid"], _r["ask"], _r.get("aggr",""))
except FileNotFoundError:
    pass

def f(x, d=None):
    try: return float(x)
    except (TypeError, ValueError): return d

def main():
    # ---- daily OI, per contract, as an ordered session list ----------------
    oi = defaultdict(dict); vol = defaultdict(dict)
    for r in csv.DictReader((H/"tns_oi.csv").open()):
        oi[r["contract"]][r["date"]] = f(r["open_interest"])
        vol[r["contract"]][r["date"]] = f(r["volume"])
    # ---- prints -> orders --------------------------------------------------
    grp = defaultdict(list); dropped = Counter()
    for r in csv.DictReader((H/"DX_optprint_pertrade_fwd.csv").open()):
        if str(r.get("valid_tick")).lower() in ("false","0"): dropped["invalid tick"]+=1; continue
        if str(r.get("ext_hours")).lower() in ("true","1"): dropped["extended hours"]+=1; continue
        if f(r.get("size"),0) <= 0 or f(r.get("price"),0) <= 0: dropped["zero size/price"]+=1; continue
        grp[(r["event_symbol"], r["trade_utc"], r["price"])].append(r)
    # ---- SAME-INSTANT MATCHING, a SECOND and INDEPENDENT spread test ------
    # The OPRA code and co-occurrence catch DIFFERENT things:
    #   * the code catches STOCK-TIED packages (o, p) that an option-only match
    #     can never see, because the other leg is not an option;
    #   * matching catches spread legs hiding in the BLANK bucket, where the
    #     code says nothing. A blank is "not known to be multi-leg", never
    #     "known to be outright" ([[opra-condition-codes-give-leg-type]]).
    # Measured on the thin slice: 4.4% of code-SINGLE orders co-trade with
    # another contract at the same instant, and 5.7% within the blanks - which
    # is exactly where the residual contamination was predicted to sit.
    inst = defaultdict(set)
    for (con, ts, px), ps in grp.items():
        inst[(ps[0]["under"], ts)].add(con)

    out = []; dis = 0
    for (con, ts, px), ps in grp.items():
        p0 = ps[0]
        raw = {(x.get("exchange_sale_conditions") or "").strip() for x in ps}
        codes = raw - {""}
        if codes & MULTI:
            lt, lsrc = "MULTI", "STATED"
        elif codes & SINGLE:
            lt, lsrc = "SINGLE", "STATED"
        elif not codes:
            # blank == uppercase I, which IB drops. See the docstring.
            lt, lsrc = "SINGLE", "INFERRED_BLANK"
        else:
            lt, lsrc = "UNKNOWN", "STATED"
        sl = {str(x.get("spread_leg")).lower() for x in ps}
        slb = "True" if "true" in sl else "False" if "false" in sl else ""
        bad = int((lt=="MULTI" and slb=="False") or (lt=="SINGLE" and slb=="True"))
        dis += bad
        ag = {x.get("aggressor_side") for x in ps}
        aggr = ag.pop() if len(ag)==1 else "MIXED"
        lots = sum(f(x["size"],0) for x in ps)
        date = ts[:10]
        ncon = len(inst[(p0["under"], ts)])
        # OUTRIGHT = passes BOTH tests: code not multi-leg AND alone at its
        # instant. This is the field a spoor clause should use, not leg_type.
        outright = int(lt == "SINGLE" and ncon == 1)
        ser = sorted(oi.get(con, {}))
        oid = oi.get(con, {}).get(date)
        nxt = [d for d in ser if d > date]
        oin = oi.get(con, {}).get(nxt[0]) if nxt else None
        doi = (oin - oid) if (oid is not None and oin is not None) else None
        dv = vol.get(con, {}).get(date)
        out.append({
            "under": p0["under"], "contract": con, "expiry": p0["expiry"],
            "side": p0["side"], "strike": p0["strike"], "date": date, "ts": ts,
            "price": px, "lots": lots, "premium": round(lots*f(px,0)*100, 2),
            "n_prints": len(ps), "n_venues": len({x.get("exchange_code") for x in ps}),
            "n_contracts_at_instant": ncon, "outright": outright,
            "code": ",".join(sorted(codes)), "leg_type": lt, "leg_src": lsrc,
            "aggressor": aggr,
            "spread_leg": slb, "bid": p0.get("bid_price"), "ask": p0.get("ask_price"),
            "lean": p0.get("lean"),
            "oi_d": "" if oid is None else oid, "oi_next": "" if oin is None else oin,
            "doi": "" if doi is None else doi,
            "day_vol": "" if dv is None else dv,
            "share_of_day": "" if not dv else round(lots/dv, 4),
            "conversion": "" if (doi is None or not dv) else round(doi/dv, 4),
            "leg_disagree": bad,
            **dict(zip(("ib_bid","ib_ask","aggr_ib"),
                       IBQ.get((p0["under"], ts, _iso(p0["expiry"]), f(p0["strike"]), p0["side"]), ("","",""))))})
    with (H/"tns_orders.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS); w.writeheader()
        for r in sorted(out, key=lambda x: (x["under"], x["date"], x["ts"])): w.writerow(r)
    # ---- report ------------------------------------------------------------
    n = len(out)
    print("  prints dropped: %s" % (dict(dropped) or "none"))
    print("  %d prints -> %d ORDERS  (%.2f prints per order)"
          % (sum(len(v) for v in grp.values()), n, sum(len(v) for v in grp.values())/n))
    lt = Counter(r["leg_type"] for r in out); ag = Counter(r["aggressor"] for r in out)
    print("  leg_type:  %s" % dict(lt))
    print("  leg_src:   %s   <- INFERRED_BLANK rests on blank==I" % dict(Counter(r["leg_src"] for r in out)))
    sing = [r for r in out if r["leg_type"] == "SINGLE"]
    co = [r for r in sing if r["n_contracts_at_instant"] > 1]
    print("  MATCHING: %d of %d code-SINGLE orders co-trade with another contract"
          % (len(co), len(sing)))
    print("    at the same instant = %.1f%% probable spread legs the CODE MISSED."
          % (100*len(co)/len(sing) if sing else 0))
    print("  OUTRIGHT (code single AND alone at its instant): %d"
          % sum(r["outright"] for r in out))
    print("  aggressor: %s" % dict(ag))
    print("  code/spread_leg DISAGREEMENTS: %d = %.2f%%  (expected ~0)" % (dis, 100*dis/n))
    print("  OI joined:  oi_d %.1f%%  doi %.1f%%  conversion %.1f%%"
          % (100*sum(1 for r in out if r["oi_d"]!="")/n,
             100*sum(1 for r in out if r["doi"]!="")/n,
             100*sum(1 for r in out if r["conversion"]!="")/n))
    big = [r for r in out if r["premium"] >= 5000]
    print("  orders >= $5k premium: %d" % len(big))
    nb = [r for r in big if r["leg_type"]=="SINGLE" and r["aggressor"]=="BUY"]
    print("  NAKED BOUGHT >= $5k (single-leg AND aggressor=BUY): %d  (%d calls, %d puts)"
          % (len(nb), sum(1 for r in nb if r["side"]=="C"), sum(1 for r in nb if r["side"]=="P")))
    opening = [r for r in nb if r["doi"] != "" and float(r["doi"]) > 0]
    print("  ... of those, OPENING (doi > 0): %d" % len(opening))
    # ---- VOLUME RECONCILIATION, every run -------------------------------
    tape = defaultdict(float)
    for r in out: tape[(r["contract"], r["date"])] += r["lots"]
    pub = {}
    for r in csv.DictReader((H/"tns_oi.csv").open()):
        v = f(r["volume"])
        if v: pub[(r["contract"], r["date"])] = v
    both = [(k, tape[k], pub[k]) for k in pub if k in tape]
    over = [x for x in both if x[1] > x[2]*1.02]
    under = [x for x in both if x[1] < x[2]*0.98]
    if both:
        rr = sorted(x[1]/x[2] for x in both)
        print("  VOLUME RECONCILIATION  %d cells  ratio median %.3f  max %.3f"
              % (len(both), rr[len(rr)//2], rr[-1]))
        print("    OVER published volume (would mean DUPLICATES): %d cells" % len(over))
        print("    UNDER by >2%% (session not fully captured):     %d cells" % len(under))
        for k, t, pv in sorted(over, key=lambda x: -(x[1]/x[2]))[:3]:
            print("      *** %s %s tape %.0f vs published %.0f = %.2fx" % (k[0],k[1],t,pv,t/pv))
    print("  wrote tns_orders.csv")

main()
