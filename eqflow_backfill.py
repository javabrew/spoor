"""THIS ROUTE DOES NOT WORK. KEPT AS THE RECORD OF A MEASURED NULL.

*** dxFeed SERVES TimeAndSale HISTORY FOR OPTIONS BUT NOT FOR EQUITIES. ***
Probed 2026-11-15 with the market closed, so anything returned was history:

    SPY daily candle                  2 candles   <- the feed is alive
    SPY equity TnS,  1 day back       0 events
    SPY equity TnS,  3 days back      0 events
    SPY equity TnS,  7 days back      0 events
    SPY OPTION TnS,  3 days back      3 events, oldest 2026-11-13T15:50

The option control proves the `fromTime` trick itself still works. Equities
return nothing at any lookback. (A first probe used .FTAI261120C170 and also
returned zero - that contract simply had no trades in the window, which made
the control useless. SPY's option is the valid control.)

CONSEQUENCE, and it is the important part: **signed per-minute equity flow is
LIVE-CAPTURE-ONLY. There is no history and none can be recovered.** A session
not captured is gone permanently - a harder constraint than the option tape's
~3-day window.

Which is why the eqflush bug matters so much: collect_tns.py subscribed to
equity TimeAndSale from 2026-11-14 but flushed it only from `if n%20==0`, a
counter of OPTION trades, and never from the finally block. With the option
stream dying minutes after the open all week, every session accumulated equity
minutes in memory and lost all of them. Fixed 2026-11-15. The data lost before
that fix is unrecoverable.

--- the original intent, left for reference ---
RECOVER PER-MINUTE SIGNED EQUITY FLOW from dxFeed's ~3-day TimeAndSale
history, aggregating on the fly.

WHY THIS EXISTS. collect_tns.py has subscribed to equity TimeAndSale since
2026-11-14 but wrote ZERO rows, because eqflush() was only reachable from
`if n%20==0` (which counts OPTION trades) and was absent from the finally block.
Fixed 2026-11-15. This script recovers what the bug lost, as far back as the
feed reaches.

WHY IT MATTERS. Signed stock flow is the only observable that separates a real
informed option buy from a dealer's own hedge:
    a real informed CALL buy -> the dealer BUYS stock
    a dealer's own call buy  -> hedging a sold put -> he SELLS stock
And after 2026-11-15's finding that bought puts are protection rather than
informed bets, it is where the DOWN arm has to live.

PRINTS ARE NEVER STORED. Equity TnS runs ~60x the option rate, so each print is
folded into one row per (symbol, minute) and discarded.

Usage: python3.12 eqflow_backfill.py [days] [sym1,sym2,...]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, pathlib, sys, time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import TimeAndSale
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
OUT = H / "DX_eqflow_permin_fwd.csv"
COLS = ["sym","minute_utc","buy_vol","sell_vol","undef_vol",
        "buy_n","sell_n","undef_n","last_px"]
DAYS = float(sys.argv[1]) if len(sys.argv) > 1 else 3.0
CHUNK, WAIT, QUIET = 2, 150.0, 8.0

async def main():
    if len(sys.argv) > 2:
        syms = sys.argv[2].split(",")
    else:
        syms = sorted({r["under"] for r in
                       csv.DictReader((H/"DX_optprint_pertrade_fwd.csv").open())})
    have = set()
    if OUT.exists():
        for r in csv.DictReader(OUT.open()):
            have.add((r["sym"], r["minute_utc"]))
    print("  %d symbols, %.1f days back, %d (sym,minute) rows already on file"
          % (len(syms), DAYS, len(have)), flush=True)
    sess = await fdj.get_session()
    ts = round((datetime.now(timezone.utc) - timedelta(days=DAYS)).timestamp() * 1000)
    newf = not OUT.exists()
    fh = OUT.open("a", newline=""); w = csv.DictWriter(fh, fieldnames=COLS)
    if newf: w.writeheader(); fh.flush()
    total = 0
    for i in range(0, len(syms), CHUNK):
        chunk = syms[i:i+CHUNK]
        agg = defaultdict(lambda: {"bv":0.0,"sv":0.0,"uv":0.0,"bn":0,"sn":0,"un":0,"px":""})
        nev = 0; t0 = time.time()
        try:
            async with DXLinkStreamer(sess) as st:
                await st.subscribe(TimeAndSale, chunk)
                await asyncio.sleep(1.2)
                await st._websocket.send_json({
                    "type": "FEED_SUBSCRIPTION",
                    "channel": st._channels["TimeAndSale"],
                    "add": [{"symbol": s, "type": "TimeAndSale", "fromTime": ts}
                            for s in chunk]})
                it = st.listen(TimeAndSale).__aiter__()
                while time.time() - t0 < WAIT:
                    try: e = await asyncio.wait_for(it.__anext__(), timeout=QUIET)
                    except Exception: break
                    if not e.time: continue
                    nev += 1
                    mi = datetime.fromtimestamp(e.time/1000, timezone.utc).strftime("%Y-%m-%dT%H:%M")
                    v = agg[(e.event_symbol, mi)]
                    try: sz = float(e.size or 0)
                    except Exception: sz = 0.0
                    sd = (e.aggressor_side or "").upper()
                    if sd == "BUY":    v["bv"] += sz; v["bn"] += 1
                    elif sd == "SELL": v["sv"] += sz; v["sn"] += 1
                    else:              v["uv"] += sz; v["un"] += 1
                    try: v["px"] = float(e.price)
                    except Exception: pass
        except Exception as ex:
            print("    chunk error: %s" % str(ex)[:70], flush=True)
        n = 0
        for (sym, mi), v in sorted(agg.items()):
            if (sym, mi) in have: continue
            w.writerow({"sym":sym,"minute_utc":mi,"buy_vol":v["bv"],"sell_vol":v["sv"],
                        "undef_vol":v["uv"],"buy_n":v["bn"],"sell_n":v["sn"],
                        "undef_n":v["un"],"last_px":v["px"]})
            have.add((sym, mi)); n += 1; total += 1
        fh.flush()
        mins = sorted({m for _, m in agg})
        print("    %-14s %7d prints -> %4d new minutes  (%s .. %s)  %.0fs"
              % (",".join(chunk), nev, n, mins[0][:16] if mins else "-",
                 mins[-1][:16] if mins else "-", time.time()-t0), flush=True)
    fh.close()
    print("  EQFLOW BACKFILL DONE -> %s  (%d new minute-rows)" % (OUT.name, total), flush=True)

asyncio.run(main())
