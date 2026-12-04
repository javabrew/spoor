"""A FULL DAY of option trades across one chain, from IB ticks.

QCOM closed 185.34 on 2026-10-29 and gapped -11.0% to 164.88 the next session.
This pulls every individual trade in the Nov-20 chain on the 29th - the day a
bearish position would have been built - and characterises what the tape
actually contains.

Questions it answers, none of which a bar can:
  how big is ONE order, really
  what do the condition codes look like, and how common is each
  how is flow split across venues
  how many trades are large enough to matter at all
"""
import sys, time
from collections import Counter, defaultdict
from ib_insync import IB, Option, util

util.logToConsole(level=40)
SYM, EXP, SPOT = "QCOM", "20261120", 185.34
END = "20261029 20:00:00 US/Eastern"
STRIKES = [160, 165, 170, 175, 180, 185, 190, 195, 200]

ib = IB()
ib.connect("127.0.0.1", 7497, clientId=78, readonly=True, timeout=15)
print("  %s %s chain on 2026-10-29, spot %.2f, gapped -11.0%% next session\n"
      % (SYM, EXP, SPOT))

rows = []
for right in ("P", "C"):
    for k in STRIKES:
        c = Option(SYM, EXP, float(k), right, "SMART", currency="USD", multiplier="100")
        try:
            q = ib.qualifyContracts(c)
        except Exception:
            continue
        if not q:
            continue
        try:
            t = ib.reqHistoricalTicks(q[0], "", END, 1000, "TRADES", useRth=True)
        except Exception:
            continue
        for x in t:
            rows.append(dict(right=right, strike=float(k), t=x.time,
                             px=float(x.price), sz=float(x.size),
                             exch=getattr(x, "exchange", ""),
                             cond=(getattr(x, "specialConditions", "") or "").strip()))
        time.sleep(0.4)
ib.disconnect()

if not rows:
    sys.exit("  no ticks returned")
print("  %s individual trades across %d contracts\n" % (f"{len(rows):,}", 2 * len(STRIKES)))

sz = sorted(r["sz"] for r in rows)
import statistics as st
print("  TRADE SIZE - this is the thing bars destroy")
print("    median %.0f   p75 %.0f   p90 %.0f   p99 %.0f   max %.0f contracts"
      % (st.median(sz), sz[int(.75 * len(sz))], sz[int(.9 * len(sz))],
         sz[int(.99 * len(sz))], sz[-1]))
for lo, hi, lab in ((1, 2, "1 lot"), (2, 5, "2-4"), (5, 10, "5-9"),
                    (10, 25, "10-24"), (25, 100, "25-99"), (100, 1e9, "100+")):
    n = sum(1 for x in sz if lo <= x < hi)
    print("    %-8s%6d  (%4.1f%%)" % (lab, n, 100 * n / len(sz)))

prem = [(r["sz"] * r["px"] * 100, r) for r in rows]
big = [p for p, r in prem if p >= 25000]
print("\n    trades >= $25,000 of premium: %d of %s  (%.2f%%)"
      % (len(big), f"{len(rows):,}", 100 * len(big) / len(rows)))
print("    they are %.0f%% of all premium traded"
      % (100 * sum(big) / sum(p for p, _ in prem)))

print("\n  CONDITION CODES")
for c, n in Counter(r["cond"] for r in rows).most_common(8):
    print("    %-10s%6d  (%4.1f%%)" % (repr(c), n, 100 * n / len(rows)))
print("\n  VENUES")
for e, n in Counter(r["exch"] for r in rows).most_common(8):
    print("    %-12s%6d  (%4.1f%%)" % (e, n, 100 * n / len(rows)))

print("\n  THE 12 LARGEST SINGLE TRADES")
print("    %-10s%4s%8s%7s%9s%12s%-10s%s" % ("time", "C/P", "strike", "size", "price", "premium$", "venue", "cond"))
for p, r in sorted(prem, key=lambda z: -z[0])[:12]:
    print("    %-10s%4s%8.0f%7.0f%9.2f%12s%-10s%s"
          % (r["t"].strftime("%H:%M:%S"), r["right"], r["strike"], r["sz"],
             r["px"], f"{int(p):,}", r["exch"], r["cond"]))
