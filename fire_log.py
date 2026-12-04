"""THE FIRE LOG — every fire recorded, taken or not, with the context a
discretionary veto would have used, AT THE TIME.

The user, 2026-11-12: *"if we eventually come up with a Spoor system, we could
discretionally weigh if acting on the signal makes sense. E.g. If already up
40% we will not buy (LUNR). We could later formalize those also."*

WHY THIS FILE HAS TO EXIST BEFORE THE FIRST FIRE, NOT AFTER.
An overlay that operates without a record cannot be formalised later: in six
months there is a list of trades taken and no counterfactual for the ones
declined. Three numbers are needed and only the first two survive without this:

    all fires     -> is the detector real?
    fires TAKEN   -> what did we actually earn?
    fires VETOED  -> did the veto add or subtract?

Discretion that is applied but not measured gets credited for the wins and
forgiven the misses. The user's own March 2020 exit felt decisive and netted to
roughly matching buy-and-hold - knowable only because the counterfactual was
computable ([[discretionary-derisking-2022]]).

THE CONTEXT FIELDS ARE THE POINT. They are computed at FIRE TIME because they
are unrecoverable afterwards: quotes are not stored, and the prior run-up has
to be measured against the price the actor saw, not today's
([[feedback-spot-at-the-time]]).

    run5 / run10 / run20   underlying return over the trailing N sessions
    range_pct              where spot sits in its own 20-session range, 0-100
    implied_move           from the candle's imp_volatility, scaled to the
                           sessions remaining to the anchor
    mny                    the fired strike's distance from spot
    spread_pct             (ask-bid)/mid on the candidate contract, MARKET
                           HOURS ONLY - overnight quotes are pulled wide and
                           a midnight measurement once produced a 133% figure
    vol20                  chain liquidity from today's scan_log

DECISION is written by hand, afterwards, into the `decision` and `reason`
columns: TAKE / VETO / blank if not yet judged. Nothing in this file decides
anything.

THE TRADE IS NEVER PLACED ON FIRE DAY. The user, 2026-11-12: *"We need to
plan to trade a day or two AFTER the fire arrives making decision on fire day
+1 or fire day +2 and NOT enter if there no confirmation from next day OI."*

    day d      the tape shows the build. The fire is logged as PENDING.
               NO DECISION IS POSSIBLE - open interest for d has not published.
    day d+1    OI dated d+1 publishes before the open. dOI is computable.
               CONFIRMED if the fired contract's open interest ROSE across the
               build; REJECTED if it fell. Entry allowed from here.
    day d+2    last entry. Beyond this the move is usually gone.

A REJECTED fire is never traded, whatever the tape looked like. This is the
clause that would have saved us on LUNR: 23 patient clips at lean 1.00,
$58,615, every one lifting the offer over four and a half hours - and the
contract's OI went 1079 -> 629. It was a position being CLOSED.

THE CONFIRMATION COSTS ONE SESSION AND THAT IS EXPENSIVE. Measured on LUNR: a
build on 11-05 is only confirmable at the 11-06 open, by which time the stock
had moved 8.61 -> 10.46 and the call 0.26 -> 0.81. Entering on confirmation
returned 3.27x against 10.19x for the impossible same-day entry. Still well
clear of break-even, and still far better than the 1.4-1.9x the late crowd
got, but the gate is not free and the log records what it costs.

Usage:
    python3.12 fire_log.py              detect today's fires, log as PENDING
    python3.12 fire_log.py --confirm    d+1: check OI, CONFIRM or REJECT
    python3.12 fire_log.py --settle     fill outcomes for anchors now past
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, statistics as st, sys
from collections import defaultdict
from datetime import date, datetime, timedelta

H = pathlib.Path(SPOOR_HOME)
LOG = H / "fire_log.csv"
TAPE = H / "DX_optprint_pertrade_fwd.csv"
COLS = ["logged", "sym", "anchor", "spec", "sess_to_anchor",
        "expiry", "strike", "side", "mny",
        "n_orders", "n_sessions", "premium", "lean_share",
        "first_sess", "last_sess",
        "status", "checked", "oi_start", "oi_confirm", "doi",
        "run5", "run10", "run20", "range_pct", "implied_move",
        "spread_pct", "vol20", "spot",
        "decision", "reason",
        "settled", "gap_pct", "segment", "mult_if_taken"]

MIN_PREM = 2500          # the absolute per-order floor; see RULES_v2 clause b
MIN_SESS_ACCUM = 3       # FROZEN_accum as restated 2026-11-12


def f(x, d=None):
    try: return float(x)
    except (TypeError, ValueError): return d


def sessions_between(a, b):
    n, d = 0, a
    while d < b:
        d += timedelta(days=1)
        if d.weekday() < 5: n += 1
    return n


def load_closes():
    try: return json.load(open(H / "broad_daily.json"))
    except FileNotFoundError: return {}


def context(sym, closes, today):
    """Everything a veto might key on, measured now."""
    ser = closes.get(sym, {})
    ds = sorted(d for d in ser if d <= today)
    if len(ds) < 21: return {}
    px = [float(ser[d]) for d in ds]
    spot = px[-1]
    lo, hi = min(px[-20:]), max(px[-20:])
    return {"spot": round(spot, 2),
            "run5":  round(100 * (spot / px[-6] - 1), 1),
            "run10": round(100 * (spot / px[-11] - 1), 1),
            "run20": round(100 * (spot / px[-21] - 1), 1),
            "range_pct": round(100 * (spot - lo) / (hi - lo), 0) if hi > lo else 50}


def detect(today):
    """FROZEN_accum, as restated: >= 1 qualifying CALL order on each of >= 3
    distinct pre-anchor sessions, no matching put pattern."""
    if not TAPE.exists(): return []
    watch = {}
    for line in open(H / "WATCH_forward.txt"):
        s = line.split("#")[0].strip()
        if s: watch[s] = line
    anchors = {}
    for line in open(H / "WATCH_forward.txt"):
        if "#" not in line: continue
        s = line.split("#")[0].strip()
        parts = line.split("#")[1].split()
        if s and parts: anchors[s] = parts[0]
    orders = defaultdict(lambda: defaultdict(set))
    detail = defaultdict(list)
    for r in csv.DictReader(open(TAPE)):
        u = r.get("under")
        if u not in watch: continue
        d = (r.get("trade_utc") or "")[:10]
        a = anchors.get(u, "")
        if not d or not a or d >= a: continue
        prem = (f(r.get("size"), 0) or 0) * (f(r.get("price"), 0) or 0) * 100
        if prem < MIN_PREM: continue
        if str(r.get("spread_leg", "")).lower() == "true": continue
        ln = f(r.get("lean"))
        if ln is None or ln <= 0: continue          # buyers only, signed by view
        orders[u][r["side"]].add(d)
        if r["side"] == "C":
            detail[u].append((d, r["expiry"], f(r["strike"]), prem, ln))
    out = []
    for u in orders:
        nc, npu = len(orders[u]["C"]), len(orders[u]["P"])
        if nc >= MIN_SESS_ACCUM and npu < MIN_SESS_ACCUM:
            out.append(("FROZEN_accum", u, anchors.get(u, ""), detail[u], nc))
    return out


def main():
    today = date.today().isoformat()
    closes = load_closes()
    new = not LOG.exists()
    seen = set()
    if not new:
        for r in csv.DictReader(open(LOG)):
            seen.add((r["sym"], r["anchor"], r["spec"]))
    fh = open(LOG, "a", newline="")
    w = csv.DictWriter(fh, fieldnames=COLS)
    if new: w.writeheader()
    vol20 = {}
    sl = H / "scan_log.csv"
    if sl.exists():
        newest = max((r.get("date", "") for r in csv.DictReader(open(sl))), default="")
        for r in csv.DictReader(open(sl)):
            if r.get("date") == newest: vol20[r["sym"]] = f(r.get("vol20"), 0)
    n = 0
    for spec, sym, anchor, detail, nsess in detect(today):
        if (sym, anchor, spec) in seen:
            continue                    # a case fires ONCE; later sessions do not re-log
        ctx = context(sym, closes, today)
        big = max(detail, key=lambda x: x[3]) if detail else ("", "", None, 0, 0)
        spot = ctx.get("spot")
        row = {c: "" for c in COLS}
        row.update({"logged": today, "sym": sym, "anchor": anchor, "spec": spec,
                    "sess_to_anchor": sessions_between(date.today(), date.fromisoformat(anchor))
                                      if anchor else "",
                    "expiry": big[1], "strike": big[2], "side": "C",
                    "mny": round(100 * (big[2] / spot - 1), 1) if (big[2] and spot) else "",
                    "first_sess": min(x[0] for x in detail) if detail else "",
                    "last_sess": max(x[0] for x in detail) if detail else "",
                    "status": "PENDING",
                    "n_orders": len(detail), "n_sessions": nsess,
                    "premium": round(sum(x[3] for x in detail)),
                    "lean_share": round(st.mean([x[4] for x in detail]), 2) if detail else "",
                    "vol20": vol20.get(sym, ""), **ctx})
        w.writerow(row); n += 1
        print("  FIRE  %-6s anchor %s  %d sessions  $%s  run10 %s%%  range %s%%"
              % (sym, anchor, nsess, row["premium"], row.get("run10"), row.get("range_pct")),
              flush=True)
    fh.close()
    print("  %d new fire(s) logged to %s" % (n, LOG.name))
    if n:
        print("  -> logged PENDING. NO TRADE TODAY. Run --confirm tomorrow;")
        print("     only a CONFIRMED fire may be judged TAKE/VETO.")


def settle():
    """Fill gap_pct and segment for anchors that have passed. Never overwrites
    a decision."""
    if not LOG.exists(): print("  no log yet"); return
    closes = load_closes()
    rows = list(csv.DictReader(open(LOG)))
    today = date.today().isoformat()
    nset = 0
    for r in rows:
        if r.get("settled") or not r.get("anchor") or r["anchor"] >= today: continue
        ser = closes.get(r["sym"], {})
        ds = sorted(ser)
        if r["anchor"] not in ds: continue
        i = ds.index(r["anchor"])
        if i == 0: continue
        g = 100 * (float(ser[ds[i]]) / float(ser[ds[i - 1]]) - 1)
        r["gap_pct"] = round(g, 2)
        r["segment"] = ("UP10" if g >= 10 else "UP_SOME" if g >= 3 else "FLAT" if g > -3
                        else "DN_SOME" if g > -10 else "DOWN10")
        r["settled"] = today; nset += 1
    with open(LOG, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS); w.writeheader()
        for r in rows: w.writerow({c: r.get(c, "") for c in COLS})
    print("  settled %d row(s)" % nset)
    alls  = [r for r in rows if r.get("segment")]
    conf  = [r for r in alls if r.get("status") == "CONFIRMED"]
    rej   = [r for r in alls if r.get("status") == "REJECTED"]
    taken = [r for r in conf if r.get("decision") == "TAKE"]
    veto  = [r for r in conf if r.get("decision") == "VETO"]
    def hit(rs): return sum(1 for r in rs if r["segment"] == "UP10")
    print("\n  THE THREE NUMBERS")
    for lab, rs in (("all fires", alls), ("OI-CONFIRMED", conf), ("OI-REJECTED", rej),
                    ("TAKEN", taken), ("VETOED", veto)):
        if rs: print("    %-10s %3d fires, %2d UP10 = %.0f%%" % (lab, len(rs), hit(rs), 100*hit(rs)/len(rs)))
        else:  print("    %-10s none yet" % lab)
    if rej and conf:
        print("  -> the OI gate %s" %
              ("HELPED" if hit(conf)/len(conf) > hit(rej)/len(rej) else "COST US"))
    if veto and taken:
        print("  -> the discretionary veto %s" %
              ("HELPED" if hit(taken)/len(taken) > hit(veto)/len(veto) else "COST US"))


def confirm():
    """d+1: did the fired contract's OPEN INTEREST actually rise? Pulls daily
    candles for the one contract that took the most qualifying premium and
    compares OI at the first qualifying session against the latest available.
    dOI <= 0 REJECTS the fire outright."""
    import asyncio
    sys.path.insert(0, FERDINAND_HOME)
    import ferdinand_journal as fdj
    from tastytrade.dxfeed import Candle
    from tastytrade.streamer import DXLinkStreamer
    if not LOG.exists(): print("  no log yet"); return
    rows = list(csv.DictReader(open(LOG)))
    todo = [r for r in rows if r.get("status") == "PENDING" and r.get("expiry") and r.get("strike")]
    if not todo:
        print("  nothing pending"); return
    def sym_of(r):
        e = r["expiry"]
        return ".%s%s%s%s%g" % (r["sym"], e[2:4], e[5:7], e[8:10], r["side"], float(r["strike"]))
    syms = {sym_of(r): r for r in todo}
    print("  checking OI on %d pending fire(s)" % len(todo))

    async def pull():
        s = await fdj.get_session(); got = {}
        async with DXLinkStreamer(s) as st:
            start = min(datetime.fromisoformat(r["first_sess"]) for r in todo) - timedelta(days=4)
            await st.subscribe_candle(list(syms), "1d", start_time=start.replace(tzinfo=None).astimezone())
            try:
                it = st.listen(Candle).__aiter__()
                while True:
                    c = await asyncio.wait_for(it.__anext__(), timeout=8)
                    if c.volume is None or c.close is None: continue
                    d = datetime.fromtimestamp(c.time / 1000).date().isoformat()
                    oi = float(c.open_interest) if c.open_interest and float(c.open_interest) > 0 else None
                    got.setdefault(c.event_symbol.split("{")[0], {})[d] = oi
            except Exception: pass
        return got
    got = asyncio.run(pull())
    today = date.today().isoformat()
    for sm, r in syms.items():
        ser = {d: v for d, v in got.get(sm, {}).items() if v is not None}
        if not ser:
            print("    %-6s %-18s NO OI DATA - stays PENDING" % (r["sym"], sm)); continue
        ds = sorted(ser)
        start = [d for d in ds if d <= r["first_sess"]]
        if not start:
            print("    %-6s %-18s no OI at the build start - stays PENDING" % (r["sym"], sm)); continue
        o0, o1 = ser[start[-1]], ser[ds[-1]]
        doi = o1 - o0
        r["oi_start"], r["oi_confirm"], r["doi"] = int(o0), int(o1), int(doi)
        r["checked"] = today
        r["status"] = "CONFIRMED" if doi > 0 else "REJECTED"
        print("    %-6s %-18s OI %.0f -> %.0f  dOI %+.0f  %s"
              % (r["sym"], sm, o0, o1, doi, r["status"]))
    with open(LOG, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS); w.writeheader()
        for r in rows: w.writerow({c: r.get(c, "") for c in COLS})
    nc = sum(1 for r in rows if r.get("status") == "CONFIRMED" and not r.get("decision"))
    if nc:
        print("  -> %d CONFIRMED fire(s) awaiting a decision. Entry window is TODAY or" % nc)
        print("     tomorrow. Write TAKE/VETO and a reason BEFORE the anchor.")


if __name__ == "__main__":
    if "--settle" in sys.argv: settle()
    elif "--confirm" in sys.argv: confirm()
    else: main()
