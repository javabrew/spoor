"""THE BUILD-UP: several sessions of tick-level option trades before a gap.

The user: "Take just 1-3 names for several days prior to GAP."

QCOM closed 185.34 on 2026-10-29 and gapped -11.0% to 164.88 on 2026-10-30.
This pulls every individual trade in the Nov-20 chain for the five sessions
before it, so the accumulation - if there is one - is visible as it happens
rather than as a daily total.

Only trades are pulled, not quotes: a session has tens of trades per contract
and thousands of quote updates per SECOND, so trades are cheap and quotes are
not. Buy/sell attribution needs the quote and comes later, for large trades
only.
"""
import sys, time
from collections import defaultdict
import statistics as st
from ib_insync import IB, Option, util

util.logToConsole(level=40)
SYM, EXP = "QCOM", "20261120"
SPOT = {"2026-10-23": 180.07, "2026-10-26": 182.4, "2026-10-27": 183.1,
        "2026-10-28": 182.92, "2026-10-29": 185.34}
DAYS = ["20261023", "20261026", "20261027", "20261028", "20261029"]
STRIKES = [160, 165, 170, 175, 180, 185, 190, 195, 200, 205]

ib = IB()
ib.connect("127.0.0.1", 7497, clientId=79, readonly=True, timeout=15)
print("  %s %s chain, five sessions before a -11.0%% gap on 2026-10-30\n" % (SYM, EXP))

rows = []
for d in DAYS:
    end = "%s 20:00:00 US/Eastern" % d
    for right in ("P", "C"):
        for k in STRIKES:
            c = Option(SYM, EXP, float(k), right, "SMART", currency="USD", multiplier="100")
            try:
                q = ib.qualifyContracts(c)
                if not q:
                    continue
                t = ib.reqHistoricalTicks(q[0], "", end, 1000, "TRADES", useRth=True)
            except Exception:
                continue
            for x in t:
                day = x.time.astimezone().strftime("%Y-%m-%d")
                rows.append(dict(day=day, right=right, strike=float(k), t=x.time,
                                 px=float(x.price), sz=float(x.size),
                                 prem=float(x.price) * float(x.size) * 100,
                                 exch=getattr(x, "exchange", ""),
                                 cond=(getattr(x, "specialConditions", "") or "").strip()))
            time.sleep(0.25)
    print("    %s done, %s trades so far" % (d, f"{len(rows):,}"), flush=True)
ib.disconnect()

rows = [r for r in rows if r["day"] in SPOT]
print("\n  %s individual trades over %d sessions\n" % (f"{len(rows):,}", len(SPOT)))
print("  DAILY SHAPE")
print("    %-12s%8s%9s%11s%11s%11s%9s%9s"
      % ("date", "spot", "trades", "premium$", "put $", "call $", "put sh", ">=25k"))
for d in sorted(SPOT):
    rr = [r for r in rows if r["day"] == d]
    if not rr:
        continue
    pp = sum(r["prem"] for r in rr if r["right"] == "P")
    pc = sum(r["prem"] for r in rr if r["right"] == "C")
    big = [r for r in rr if r["prem"] >= 25000]
    print("    %-12s%8.2f%9d%11s%11s%11s%8.0f%%%9d"
          % (d, SPOT[d], len(rr), "%.2fM" % ((pp + pc) / 1e6), "%.2fM" % (pp / 1e6),
             "%.2fM" % (pc / 1e6), 100 * pp / (pp + pc) if pp + pc else 0, len(big)))

print("\n  EVERY TRADE >= $25,000 OVER THE FIVE SESSIONS")
print("    %-12s%-10s%4s%8s%7s%9s%12s%-10s%s"
      % ("date", "time", "C/P", "strike", "size", "price", "premium$", "venue", "cond"))
for r in sorted([r for r in rows if r["prem"] >= 25000], key=lambda z: z["t"]):
    print("    %-12s%-10s%4s%8.0f%7.0f%9.2f%12s%-10s%s"
          % (r["day"], r["t"].astimezone().strftime("%H:%M:%S"), r["right"],
             r["strike"], r["sz"], r["px"], f"{int(r['prem']):,}", r["exch"], r["cond"]))
