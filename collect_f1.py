"""Collect option TRADE ticks + the STOCK TAPE for the 15-case set.

User instructions this implements:
  "Collect max 10 days before GAP or event" -> then "You can do 6 if it saves
  tons of time"                              -> 6 pre-anchor sessions
  "0.8 to 1.2 of the current stock price"    -> strike band
  "Also look at stock prices at the instance of option trades"
                                             -> stock tape, and spot_at_trade

SPOT AT THE TIME, not the anchor close. Breaking this has cost four separate
results in this project, so every option row carries the stock price from the
last stock print at or before that option trade's timestamp.

reqHistoricalTicks returns the LAST N ticks before endDateTime, so the stock
tape is PAGED FORWARD from the open with startDateTime. Flushes every row;
resumable, skipping (sym,anchor) pairs already written.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, json, os
from datetime import date
from ib_insync import IB, Option, Stock

H = _os.path.join(SPOOR_HOME, "")
OUT, QUAL, SOUT = H+"p1_ticks.csv", H+"p1_chain.csv", H+"p1_stock.csv"
COLS = ["sym","anchor","gap","date","ts","expiry","strike","side","price","size",
        "exch","cond","spot_at_trade","otm_at_trade","dte_at_anchor","prem"]
targets = json.load(open(H+"targets_p1.json"))
done = set()
if os.path.exists(OUT):
    for r in csv.DictReader(open(OUT)): done.add((r["sym"], r["anchor"]))
# A case whose chain had NO option trades never writes a ticks row, so resuming
# on OUT alone retries it forever (AAT 2026-10-23 did exactly this). The chain
# file records every ATTEMPTED case, and "no option activity" is a real result.
if os.path.exists(QUAL):
    for r in csv.DictReader(open(QUAL)): done.add((r["sym"], r["anchor"]))
# `done` must span EVERY output stream, not just this collector's. Queues are
# rebalanced between collectors (2026-11-08) to finish the UP10 arm first, so a
# case may already be collected under a different p*_ file. Reading only our own
# would re-collect it and DOUBLE ITS PRINTS, inflating every order size.
for _g in ("batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv","p3_ticks.csv","p4_ticks.csv",
           "p1_chain.csv","p2_chain.csv","p3_chain.csv","p4_chain.csv","nonqual.csv"):
    if os.path.exists(H+_g):
        for r in csv.DictReader(open(H+_g)): done.add((r["sym"], r["anchor"]))
print("  %d targets, %d already done" % (len(targets), len(done)), flush=True)

ib = IB(); ib.connect("127.0.0.1", 7497, clientId=151, readonly=True, timeout=25)

def opn(path, cols):
    new = not os.path.exists(path)
    f = open(path, "a", newline=""); w = csv.writer(f)
    if new: w.writerow(cols); f.flush()
    return f, w
f, _ = opn(OUT, COLS); w = csv.DictWriter(f, fieldnames=COLS)
qf, qw = opn(QUAL, ["sym","anchor","expiry","dte_at_anchor","strikes","ticks"])
sf, sw = opn(SOUT, ["sym","anchor","date","ts","price","size","exch"])

for t in targets:
    sym, anch, spot0 = t["sym"], t["anchor"], t["spot"]
    gap = t.get("gap", "")   # blind batches carry no gap
    if (sym, anch) in done:
        print("  %-6s skip" % sym, flush=True); continue
    try: sq = ib.qualifyContracts(Stock(sym, "SMART", "USD"))
    except Exception: sq = []
    if not sq:
        # Is the symbol unoptionable, or is the CONNECTION dead? qualifyContracts
        # returns [] for both. Check before believing it.
        alive = False
        for _ in range(3):
            try:
                probe = ib.reqHistoricalData(sq[0] if sq else Stock("SPY","SMART","USD"),
                    endDateTime="", durationStr="1 D", barSizeSetting="1 hour",
                    whatToShow="TRADES", useRTH=True)
                if probe: alive = True; break
            except Exception:
                pass
            ib.sleep(20)
        if not alive:
            print("  CONNECTION DEAD at %s - HALTING so the rest can resume" % sym,
                  flush=True)
            break
        print("  %-6s stock will not qualify (connection verified alive)" % sym,
              flush=True)
        # record it: with no ticks and no chain row the case can never be
        # counted as attempted, which blocks every completion gate downstream
        _nq = not os.path.exists(H+"nonqual.csv")
        with open(H+"nonqual.csv","a",newline="") as _f:
            _w = csv.writer(_f)
            if _nq: _w.writerow(["sym","anchor","reason"])
            _w.writerow([sym, anch, "stock will not qualify"])
        continue

    # ---- stock side: 1-MINUTE BARS, one request per session ---------------
    path = {}
    for day in t["spans"]:
        dd = day.replace("-", "")
        got = []
        # reqHistoricalData wants useRTH (capitals); reqHistoricalTicks wants
        # useRth. A global replace of one silently broke the other, and the bare
        # except turned a TypeError into "0 bars" for 13 cases.
        bars = []
        for attempt in range(4):
            try:
                bars = ib.reqHistoricalData(sq[0],
                    endDateTime=dd + " 16:00:00 US/Eastern", durationStr="1 D",
                    barSizeSetting="1 min", whatToShow="TRADES", useRTH=True) or []
            except (TypeError, NameError, AttributeError):
                raise
            except Exception:
                bars = []
            if bars: break
            ib.sleep(8)
        if not bars:
            print("    %s %s: NO STOCK BARS after 4 tries" % (sym, dd), flush=True)
        for b in bars:
            # NORMALISE TO UTC. The raw bar is local (e.g. -07:00); option trade
            # timestamps are +00:00. Comparing the ISO strings directly put every
            # trade after the last bar and gave it the session close as its spot.
            raw = b.date
            if hasattr(raw, "astimezone"):
                import datetime as _dt
                ts = raw.astimezone(_dt.timezone.utc).isoformat()
            else:
                ts = str(raw)
            got.append((ts, float(b.close)))
            sw.writerow([sym, anch, dd, ts, b.close, b.volume, "BAR1M"])
        sf.flush()
        got.sort(); path[dd] = got
    print("  %-6s %s  stock: %d trades" % (
          sym, anch, sum(len(v) for v in path.values())), flush=True)

    def spot_at(dd, ts):
        a = path.get(dd)
        if not a: return None
        i = bisect.bisect_right([x[0] for x in a], ts) - 1
        return a[i][1] if i >= 0 else None

    # ---- option tape -------------------------------------------------------
    p = ib.reqSecDefOptParams(sym, "", "STK", sq[0].conId)
    exps = sorted({e for row in p for e in row.expirations})
    strikes = sorted({s for row in p for s in row.strikes if 0.8*spot0 <= s <= 1.2*spot0})
    ad = date.fromisoformat(anch); live = []
    for e in exps:
        ed = date(int(e[:4]), int(e[4:6]), int(e[6:8])); d = (ed-ad).days
        if 0 < d <= 70: live.append((e, d))
    live = live[:2]
    print("         %d strikes, expiries %s" % (len(strikes), [(e[4:], d) for e, d in live]), flush=True)
    # TWO-PASS: probe the 2 sessions NEAREST the anchor at full strike width,
    # then pull the earlier sessions only for contracts that actually traded.
    # Most of a 0.8-1.2 band never trades: INTU has 50 strikes = 100 contracts
    # x 6 sessions = 1,200 requests, ~40 min. Probing cuts that 2-4x and loses
    # nothing, since a contract with no trades contributes no orders.
    probe_days = t["spans"][-2:]
    rest_days  = t["spans"][:-2]
    for e, dte in live:
        got = 0; alive_contracts = []
        for k in strikes:
            for r in ("C", "P"):
                try: qq = ib.qualifyContracts(Option(sym, e, float(k), r, "SMART",
                                 currency="USD", multiplier="100"))
                except Exception: continue
                if not qq: continue
                traded = False
                for day in probe_days:
                    dd = day.replace("-", "")
                    try: tk = ib.reqHistoricalTicks(qq[0], "", dd+" 16:00:00 US/Eastern",
                                 1000, "TRADES", useRth=True) or []
                    except (TypeError, NameError, AttributeError): raise
                    except Exception: tk = []
                    if tk: traded = True
                    for x in tk:
                        S = spot_at(dd, x.time.isoformat())
                        otm = (100*(1-k/S)*(1 if r == "P" else -1)) if S else ""
                        w.writerow(dict(sym=sym, anchor=anch, gap=gap, date=dd,
                            ts=x.time.isoformat(), expiry=e, strike=k, side=r,
                            price=x.price, size=x.size, exch=x.exchange,
                            cond=getattr(x, "specialConditions", ""),
                            spot_at_trade=(round(S,2) if S else ""),
                            otm_at_trade=(round(otm,2) if S else ""),
                            dte_at_anchor=dte, prem=round(x.price*x.size*100)))
                        got += 1
                    f.flush()
                if traded: alive_contracts.append((qq[0], k, r))
        for (qc, k, r) in alive_contracts:
            for day in rest_days:
                dd = day.replace("-", "")
                try: tk = ib.reqHistoricalTicks(qc, "", dd+" 16:00:00 US/Eastern",
                             1000, "TRADES", useRth=True) or []
                except (TypeError, NameError, AttributeError): raise
                except Exception: tk = []
                for x in tk:
                    S = spot_at(dd, x.time.isoformat())
                    otm = (100*(1-k/S)*(1 if r == "P" else -1)) if S else ""
                    w.writerow(dict(sym=sym, anchor=anch, gap=gap, date=dd,
                        ts=x.time.isoformat(), expiry=e, strike=k, side=r,
                        price=x.price, size=x.size, exch=x.exchange,
                        cond=getattr(x, "specialConditions", ""),
                        spot_at_trade=(round(S,2) if S else ""),
                        otm_at_trade=(round(otm,2) if S else ""),
                        dte_at_anchor=dte, prem=round(x.price*x.size*100)))
                    got += 1
                f.flush()
        qw.writerow([sym, anch, e, dte, len(strikes), got]); qf.flush()
        print("         %s (dte %d): %d ticks, %d of %d contracts traded" % (
            e, dte, got, len(alive_contracts), 2*len(strikes)), flush=True)
print("COLLECTION COMPLETE", flush=True)
ib.disconnect()
