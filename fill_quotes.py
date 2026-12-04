"""Backfill the prevailing NBBO for each option print in tape_FFIV.csv.

WHY THIS EXISTS. ffiv_tape.py asked for 1000 BID_ASK ticks ending at 16:00,
which on an active contract covers only the last few minutes of the session.
966 of 967 prints came back with no quote. reqHistoricalTicks returns the LAST
N ticks before endDateTime, so the only exact way to get the quote prevailing
at a trade is to end the request AT that trade's timestamp.

One request per trade. Resumable: re-reads its own output and skips rows
already filled, so a TWS disconnect costs only the row in flight.
Flushes every row - the previous version lost everything to a write buffer.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, os, sys
from ib_insync import IB, Option

H = _os.path.join(SPOOR_HOME, "")
SRC, DST = H + "tape_FFIV.csv", H + "tape_FFIV_q.csv"
COLS = ["sym","anchor","date","ts","expiry","strike","side","price","size",
        "exch","cond","bid","ask","aggr","spot","prem"]

rows = list(csv.DictReader(open(SRC)))
done = {}
if os.path.exists(DST):
    for r in csv.DictReader(open(DST)):
        if r.get("bid"): done[(r["date"], r["ts"], r["expiry"], r["strike"], r["side"], r["price"])] = r
print("  %d prints, %d already have a quote" % (len(rows), len(done)), flush=True)

ib = IB(); ib.connect("127.0.0.1", 7497, clientId=96, readonly=True, timeout=25)

cache = {}
def contract(exp, k, r):
    key = (exp, k, r)
    if key not in cache:
        q = ib.qualifyContracts(Option("FFIV", exp, float(k), r, "SMART",
                                       currency="USD", multiplier="100"))
        cache[key] = q[0] if q else None
    return cache[key]

f = open(DST, "w", newline="")
w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); f.flush()
hit = miss = 0
for i, r in enumerate(rows):
    key = (r["date"], r["ts"], r["expiry"], r["strike"], r["side"], r["price"])
    if key in done:
        w.writerow({c: done[key].get(c, "") for c in COLS}); f.flush(); hit += 1; continue
    c = contract(r["expiry"], r["strike"], r["side"])
    if c is not None:
        try:
            # end the request AT the trade; take the last quote at or before it
            ba = ib.reqHistoricalTicks(c, "", r["ts"].replace("T", " ").replace("+00:00", "") + " UTC",
                                       10, "BID_ASK", useRth=True) or []
            ba = [x for x in ba if x.time.isoformat() <= r["ts"]]
            if ba:
                q = ba[-1]
                r["bid"], r["ask"] = q.priceBid, q.priceAsk
                hit += 1
            else:
                miss += 1
        except Exception as e:
            miss += 1
    else:
        miss += 1
    w.writerow({c2: r.get(c2, "") for c2 in COLS}); f.flush()
    if (i + 1) % 50 == 0:
        print("    %d/%d   filled %d  missing %d" % (i + 1, len(rows), hit, miss), flush=True)
print("  wrote %s   filled %d of %d" % (DST, hit, len(rows)), flush=True)
ib.disconnect()
