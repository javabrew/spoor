"""2026-12-02 CORRECTION: dxFeed TimeAndSale history now reaches ONLY THE CURRENT SESSION (probed on SPY/QQQ/AEO options; the Dec 1 backfill returned 1 print). A missed day must come from IB: ib_tns_day.py. The "4 days" below is history.

Top up DX_optprint_pertrade_fwd.csv from dxFeed's HISTORICAL TimeAndSale window.

THE CORRECTION THIS FILE EXISTS FOR. The project recorded dxFeed TimeAndSale as
LIVE-ONLY, so a missed session was treated as lost permanently
([[tick-data-is-free]], now corrected). It is not. The DXLink
FEED_SUBSCRIPTION message takes `fromTime` for any TIME-SERIES event, and
TimeAndSale is one - `subscribe_candle` differs from `subscribe` by that single
field and nothing else. Verified 2026-11-13 with the market CLOSED, so every
event returned was history:

    77 events, oldest 2026-11-11T14:30:03 (= 09:30 ET, the session open),
    carrying aggressor_side AND exchange_sale_conditions intact.

**DEPTH IS ABOUT 4 DAYS AND IS A TIME CAP, NOT AN EVENT CAP.** Asking for 7,
30, 120 or 365 days all returned the same oldest print, and two contracts of
very different liquidity (ZM 60 events, SPY 204) capped at the SAME date.
Treat 3 days as the reliable reach and never plan around more.

WHY THIS MATTERS MORE THAN IT SOUNDS. On 2026-11-13 the collector died at
09:33 ET and lost ~5h including the 09:30-10:00 half-hour, the busiest of the
day. That is recoverable here WITH the aggressor, which the IB route cannot
give: IB resolves one quote per trade and 68.8% come back INSIDE.

Usage: python3.12 tns_backfill.py [days_back] [watchlist]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, pathlib, sys, time
from datetime import datetime, timedelta, timezone
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import TimeAndSale
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
DST = H / "DX_optprint_pertrade_fwd.csv"
DAYS = float(sys.argv[1]) if len(sys.argv) > 1 else 3.0
CHUNK, WAIT = 40, 25.0

def have_keys():
    """dedup on the same key the tape is unique by - verified 0 duplicates"""
    k = set()
    if DST.exists():
        with DST.open() as fh:
            for r in csv.DictReader(fh):
                k.add((r["event_symbol"], r["trade_utc"], r["price"],
                       r["size"], r.get("seq", "")))
    return k

async def main():
    syms = sorted({r["event_symbol"] for r in csv.DictReader(DST.open())})
    print("  %d contracts from the existing tape, asking %.1f days back"
          % (len(syms), DAYS), flush=True)
    seen = have_keys()
    print("  %d prints already on file" % len(seen), flush=True)
    with DST.open() as fh: cols = next(csv.reader(fh))
    sess = await fdj.get_session()
    back = datetime.now(timezone.utc) - timedelta(days=DAYS)
    ts = round(back.timestamp() * 1000)
    fh = DST.open("a", newline=""); w = csv.DictWriter(fh, fieldnames=cols)
    added = 0
    for i in range(0, len(syms), CHUNK):
        chunk = syms[i:i+CHUNK]
        rows = []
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
                t0 = time.time()
                while time.time() - t0 < WAIT:
                    try: e = await asyncio.wait_for(it.__anext__(), timeout=7)
                    except Exception: break
                    rows.append(e)
        except Exception as ex:
            print("    chunk error: %s" % str(ex)[:70], flush=True); continue
        n = 0
        for e in rows:
            sym = e.event_symbol
            tu = datetime.fromtimestamp(e.time/1000, tz=timezone.utc).isoformat()
            key = (sym, tu, str(float(e.price)), str(e.size), str(e.sequence))
            if key in seen: continue
            seen.add(key)
            # option symbol .XXXyymmddCnnn -> parts, same shape collect_tns writes
            body = sym[1:]; j = 0
            while j < len(body) and not body[j].isdigit(): j += 1
            und, rest = body[:j], body[j:]
            exp = "20%s-%s-%s" % (rest[0:2], rest[2:4], rest[4:6])
            side = rest[6]; strike = rest[7:]
            d = {c: "" for c in cols}
            d.update({"recv_utc": datetime.now(timezone.utc).isoformat(),
                      "event_symbol": sym, "under": und, "expiry": exp,
                      "side": side, "strike": strike, "trade_utc": tu,
                      "price": float(e.price), "size": e.size,
                      "bid_price": e.bid_price, "ask_price": e.ask_price,
                      "aggressor_side": e.aggressor_side,
                      "spread_leg": getattr(e, "spread_leg", ""),
                      "exchange_code": e.exchange_code,
                      "exchange_sale_conditions": getattr(e, "exchange_sale_conditions", ""),
                      "trade_through_exempt": (e.trade_through_exempt or "").replace("\x00", ""),  # dxFeed sends \x00 for "no flag"; 2026-11-17
                      "ext_hours": getattr(e, "extended_trading_hours", ""),
                      "valid_tick": getattr(e, "valid_tick", ""),
                      "seq": e.sequence})
            b, a = e.bid_price, e.ask_price
            if b is not None and a is not None and float(a) > float(b):
                mid = (float(a)+float(b))/2
                d["lean"] = round((float(e.price)-mid)/((float(a)-float(b))/2), 4)
            w.writerow(d); n += 1; added += 1
        fh.flush()
        print("    %d/%d contracts  %d events  +%d NEW (total %d)"
              % (min(i+CHUNK, len(syms)), len(syms), len(rows), n, added), flush=True)
    fh.close()
    print("  BACKFILL DONE: +%d prints" % added, flush=True)

asyncio.run(main())
