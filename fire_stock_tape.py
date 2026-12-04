"""STOCK TICKS around each firing order, to measure the DEALER'S HEDGE.

WHY. The dealer who sells a call is short delta and buys stock to hedge. Dealers WANT to
warehouse uninformed flow - retail premium is their income - and lay off only the flow they
expect to lose on. So hedging INTENSITY is the dealer's own belief about whether an order is
informed, expressed in ACTION rather than in a quote. The quote itself is mechanically
pinned by the spread and reveals nothing (FROZEN_dormant_long.md AMENDMENT 16).

    hedge ratio = signed stock volume in the minutes after the print / the order's delta
    near 1 -> laid it off, they feared it.    near 0 -> warehoused it as noise.

WHY IT IS VISIBLE AT ALL, and why thin names matter: delta shares against the stock's own
median 1-minute volume on the order's session ran 94% (FTAI, 21 lots), 223% (FLEX, 299),
275% (ALGN, 22). A 300-lot order is 224-3,750% of a median minute in this universe. The
earlier finding that the hedge is "10-20x below the noise floor" was measured IN PRICE;
in FLOW it is enormous.

WHY THIS CAN BE DONE RETROSPECTIVELY. Option ticks die ~6 weeks out and expired contracts
become unresolvable, which is why the option corpus is forward-only. STOCKS NEVER EXPIRE,
so the contract always resolves - verified 2026-11-14: IB served TRADES and BID_ASK ticks
for STT on 2026-10-08, 5.3 weeks back. That means hedge ratio is testable on the EXISTING
October fires instead of waiting months for forward cases.

AND IT COSTS NO TRADEABLE WINDOW. The measured slack between the earliest possible entry
and the event is a MEDIAN OF ONE SESSION (min 0 - ALGN is already unexecutable). Clause d
spends that entire budget. Signed stock flow is same-session, observable within minutes of
the print and before open interest is even published, so it adds a feature without costing
the window. That is why it ranks above every open-interest-derived idea.

PAGING. reqHistoricalTicks returns at most 1,000 ticks. Given startDateTime it pages
FORWARD, so walk the window by advancing start to the last tick received. 1,000 ticks is
~45 seconds in a name like FTAI, so a 15-minute window needs ~20 calls per side.

Usage:  python3.12 fire_stock_tape.py [minutes_after] [clientId]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, signal, sys
from datetime import datetime, timedelta, timezone

H = pathlib.Path(SPOOR_HOME)
OUT_T = H / "IB_eqtick_trades_oct26fires.csv"
OUT_Q = H / "IB_eqtick_quotes_oct26fires.csv"
MINS = int(sys.argv[1]) if len(sys.argv) > 1 else 15
CID = int(sys.argv[2]) if len(sys.argv) > 2 else 911
signal.alarm(3000)

sys.path.insert(0, str(H))
from fire_orders import firing_orders          # single source of truth, no hand-typing

from ib_insync import IB, Stock

def page(ib, con, start, end, what, cap=40):
    """Walk forward from `start` to `end`, 1,000 ticks at a time."""
    got, cur, seen = [], start, 0
    for _ in range(cap):
        # PASS A TZ-AWARE DATETIME, never a formatted string. The order ts is UTC;
        # formatting it with a "US/Eastern" label asked for a window 4 hours off and
        # returned zero ticks on every order (2026-11-14).
        ticks = ib.reqHistoricalTicks(con, cur, "", 1000, what, useRth=False)
        if not ticks:
            break
        new = [t for t in ticks if t.time > cur or seen == 0]
        if not new:
            break
        got += new
        last = max(t.time for t in new)
        if last >= end:
            break
        cur = last
        seen += 1
        ib.sleep(0.12)
    return [t for t in got if start <= t.time <= end]

def main():
    orders = firing_orders()
    print("  %d firing orders across %d names" % (len(orders), len({o["sym"] for o in orders})), flush=True)
    ib = IB()
    ib.connect("127.0.0.1", 7497, clientId=CID, readonly=True, timeout=40)
    print("  connected: %s" % ib.isConnected(), flush=True)
    ft = OUT_T.open("w", newline=""); wt = csv.writer(ft)
    wt.writerow(["sym", "anchor", "order_ts", "tick_utc", "price", "size", "exch", "cond"])
    fq = OUT_Q.open("w", newline=""); wq = csv.writer(fq)
    wq.writerow(["sym", "anchor", "order_ts", "tick_utc", "bid", "ask", "bidsz", "asksz"])
    nt = nq = 0
    for o in orders:
        con = ib.qualifyContracts(Stock(o["sym"], "SMART", "USD"))
        if not con:
            print("  %-5s NOT QUALIFIED" % o["sym"], flush=True); continue
        t0 = datetime.fromisoformat(o["ts"])
        start = t0 - timedelta(minutes=2)
        end = t0 + timedelta(minutes=MINS)
        tr = page(ib, con[0], start, end, "TRADES")
        qt = page(ib, con[0], start, end, "BID_ASK")
        for t in tr:
            wt.writerow([o["sym"], o["anchor"], o["ts"], t.time.isoformat(),
                         t.price, t.size, getattr(t, "exchange", ""),
                         getattr(t, "specialConditions", "")])
        for q in qt:
            wq.writerow([o["sym"], o["anchor"], o["ts"], q.time.isoformat(),
                         q.priceBid, q.priceAsk, q.sizeBid, q.sizeAsk])
        nt += len(tr); nq += len(qt)
        ft.flush(); fq.flush()
        print("  %-5s %s  lots %4.0f  trades %5d  quotes %5d  (%s .. +%dmin)"
              % (o["sym"], o["ts"][:16], o["lots"], len(tr), len(qt), o["ts"][11:19], MINS), flush=True)
    ft.close(); fq.close(); ib.disconnect()
    print("  -> %s (%d) and %s (%d)" % (OUT_T.name, nt, OUT_Q.name, nq))

if __name__ == "__main__":
    main()
