"""IB historical option TICKS. The data this project has never had.

The user: "We don't even need live until we are at day 4 or 5. Just daily tick
data" - which removes the hardest engineering problem. A nightly batch pull
replaces a live process that must never drop.

QCOM gapped -11.0% on 2026-10-30 from 185.34. This asks IB for the individual
trades in the QCOM Nov-20 put on the session BEFORE that - 2026-10-29 - the
day a bearish position would have been established.

readonly=True throughout. Nothing is ordered, modified or cancelled.
"""
import sys
from datetime import datetime
from ib_insync import IB, Option, util

util.logToConsole(level=40)
ib = IB()
ib.connect("127.0.0.1", 7497, clientId=77, readonly=True, timeout=15)
print("  connected to TWS, server %s\n" % ib.client.serverVersion())

TRIES = [("QCOM", "20261120", 180.0, "P"),
         ("QCOM", "20261120", 175.0, "P"),
         ("AVGO", "20261120", 340.0, "P"),
         ("TSM",  "20261120", 420.0, "P")]
END = "20261029 20:00:00 US/Eastern"

for sym, exp, strike, right in TRIES:
    c = Option(sym, exp, strike, right, "SMART", currency="USD", multiplier="100")
    try:
        q = ib.qualifyContracts(c)
    except Exception as e:
        print("  %-5s %s %s%g  qualify failed: %s" % (sym, exp, right, strike, e)); continue
    if not q:
        print("  %-5s %s %s%g  NOT RESOLVED" % (sym, exp, right, strike)); continue
    print("  %s %s %s%g  conId %s" % (sym, exp, right, strike, q[0].conId))
    for what in ("TRADES", "BID_ASK"):
        try:
            t = ib.reqHistoricalTicks(q[0], "", END, 1000, what, useRth=True)
        except Exception as e:
            print("    %-8s request failed: %s" % (what, str(e)[:70])); continue
        print("    %-8s %d ticks" % (what, len(t)))
        for x in t[:6]:
            if what == "TRADES":
                print("      %s  px %-8s size %-6s exch %-6s  conds %s"
                      % (x.time.strftime("%H:%M:%S"), x.price, x.size,
                         getattr(x, "exchange", ""), getattr(x, "specialConditions", "")))
            else:
                print("      %s  bid %-8s x%-6s   ask %-8s x%s"
                      % (x.time.strftime("%H:%M:%S"), x.priceBid, x.sizeBid,
                         x.priceAsk, x.sizeAsk))
    print()
ib.disconnect()
