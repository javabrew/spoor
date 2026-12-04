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
OUT, QUAL, SOUT = H+"batch1_ticks.csv", H+"batch1_chain.csv", H+"batch1_stock.csv"
COLS = ["sym","anchor","gap","date","ts","expiry","strike","side","price","size",
        "exch","cond","spot_at_trade","otm_at_trade","dte_at_anchor","prem"]
targets = json.load(open(H+"targets.json"))
done = set()
if os.path.exists(OUT):
    for r in csv.DictReader(open(OUT)): done.add((r["sym"], r["anchor"]))
print("  %d targets, %d already done" % (len(targets), len(done)), flush=True)

ib = IB(); ib.connect("127.0.0.1", 7497, clientId=98, readonly=True, timeout=25)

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
                ib.reqCurrentTime(); alive = True; break
            except Exception:
                ib.sleep(20)
        if not alive:
            print("  CONNECTION DEAD at %s - HALTING so the rest can resume" % sym,
                  flush=True)
            break
        print("  %-6s stock will not qualify (connection verified alive)" % sym,
              flush=True)
        continue

    # ---- stock side: 1-MINUTE BARS, one request per session ---------------
    path = {}
    for day in t["spans"]:
        dd = day.replace("-", "")
        got = []
        try:
            bars = ib.reqHistoricalData(sq[0],
                endDateTime=dd + " 16:00:00 US/Eastern", durationStr="1 D",
                barSizeSetting="1 min", whatToShow="TRADES", useRTH=True) or []
        except Exception:
            bars = []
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
    for e, dte in live:
        got = 0
        for k in strikes:
            for r in ("C", "P"):
                try: qq = ib.qualifyContracts(Option(sym, e, float(k), r, "SMART",
                                 currency="USD", multiplier="100"))
                except Exception: continue
                if not qq: continue
                for day in t["spans"]:
                    dd = day.replace("-", "")
                    try: tk = ib.reqHistoricalTicks(qq[0], "", dd+" 16:00:00 US/Eastern",
                                 1000, "TRADES", useRth=True) or []
                    except Exception: tk = []
                    for x in tk:
                        S = spot_at(dd, x.time.isoformat())
                        otm = (100*(1-k/S)*(1 if r == "P" else -1)) if S else ""
                        w.writerow(dict(sym=sym, anchor=anch, gap=gap, date=dd,
                            ts=x.time.isoformat(), expiry=e, strike=k, side=r,
                            price=x.price, size=x.size, exch=x.exchange,
                            cond=getattr(x, "specialConditions", ""),
                            spot_at_trade=(round(S, 2) if S else ""),
                            otm_at_trade=(round(otm, 2) if S else ""),
                            dte_at_anchor=dte, prem=round(x.price*x.size*100)))
                        got += 1
                    f.flush()
        qw.writerow([sym, anch, e, dte, len(strikes), got]); qf.flush()
        print("         %s (dte %d): %d option ticks" % (e, dte, got), flush=True)
print("COLLECTION COMPLETE", flush=True)
ib.disconnect()
