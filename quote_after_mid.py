"""MID-PRINT TEST 2026-11-21 (copy of quote_after_pilot.py): INSIDE prints, 100 above mid + 100 below mid.


Ground truth = orders whose side is already known from IB's pre-trade quote
(aggr LONG = bought at the ask, SHORT = sold at the bid). For each, fetch the
option BID_ASK ticks starting the second AFTER the trade, find the first quote
change within 60 s, and record its direction (mid up / down). Also fetch the
stock's quote just before the trade and at that change, to see whether the
option quote simply followed the stock.

If buys are not followed by quote rises clearly more often than sells, quote
revision cannot sign the mid prints and the idea is dropped.

Usage: python3.12 quote_after_pilot.py [n_per_side]   -> quote_after_mid.csv
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, random, sys, datetime as dt, asyncio
from ib_insync import IB, Option, Stock

H = _os.path.join(SPOOR_HOME, "")
N = int(sys.argv[1]) if len(sys.argv) > 1 else 100
TODAY = dt.date.today().strftime("%Y%m%d")
rows = [r for r in csv.DictReader(open(H + "IB_nbbo_perorder_oct26.csv"))
        if r["quote_src"] == "REAL" and r["aggr"] == "INSIDE" and r["lean"] not in ("", "nan") and abs(float(r["lean"])) >= 0.1
        and r["expiry"] > TODAY and r["date"] >= "20261020"]
random.seed(7)
pick = []
for side in ("ABOVE", "BELOW"):
    s = [r for r in rows if (float(r["lean"]) > 0) == (side == "ABOVE")]
    pick += random.sample(s, min(N, len(s)))
print("eligible", len(rows), " sampled", len(pick), flush=True)

ib = IB(); ib.connect("127.0.0.1", 7497, clientId=192, readonly=True, timeout=30)
def ticks(c, start, end, n):
    try:
        return ib.run(asyncio.wait_for(ib.reqHistoricalTicksAsync(c, start, end, n, "BID_ASK", useRth=True), 20)) or []
    except Exception:
        return []
fmt = lambda t: t.astimezone(dt.timezone.utc).strftime("%Y%m%d-%H:%M:%S")
mid = lambda q: (q.priceBid + q.priceAsk) / 2
stk = {}
out = open(H + "quote_after_mid.csv", "w", newline="")
cols = ["sym","date","ts","expiry","strike","side","aggr","lean","price","bid","ask","lots",
        "chg_secs","chg_dir","new_bid","new_ask","stk_mid_before","stk_mid_at_chg","stk_dir","status"]
w = csv.DictWriter(out, fieldnames=cols); w.writeheader()
for i, r in enumerate(pick):
    o = {c: r.get(c, "") for c in cols}; o["lots"] = r["size"]
    t0 = dt.datetime.fromisoformat(r["ts"])
    t1 = t0.replace(microsecond=0) + dt.timedelta(seconds=1)   # first whole second strictly AFTER the trade second
    c = ib.qualifyContracts(Option(r["sym"], r["expiry"], float(r["strike"]), r["side"], "SMART", currency="USD", multiplier="100"))
    if not c:
        o["status"] = "NO_CONTRACT"; w.writerow(o); continue
    after = [q for q in ticks(c[0], fmt(t1), "", 20) if q.time >= t1]
    b0, a0 = float(r["bid"]), float(r["ask"])
    chg = next((q for q in after if (q.time - t0).total_seconds() <= 60
                and (abs(q.priceBid - b0) > 1e-9 or abs(q.priceAsk - a0) > 1e-9)
                and q.priceBid > 0 and q.priceAsk >= q.priceBid), None)
    if not after:
        o["status"] = "NO_TICKS"
    elif chg is None:
        o["status"] = "NO_CHANGE_60S"
    else:
        o["status"] = "CHANGED"
        o["chg_secs"] = round((chg.time - t0).total_seconds(), 1)
        o["new_bid"], o["new_ask"] = chg.priceBid, chg.priceAsk
        d = mid(chg) - (b0 + a0) / 2
        o["chg_dir"] = "UP" if d > 1e-9 else "DOWN" if d < -1e-9 else "WIDEN/NARROW"
        if r["sym"] not in stk:
            stk[r["sym"]] = (ib.qualifyContracts(Stock(r["sym"], "SMART", "USD")) or [None])[0]
        s = stk[r["sym"]]
        if s:
            sb = ticks(s, "", fmt(t0.replace(microsecond=0) - dt.timedelta(seconds=1)), 1); sa = ticks(s, "", fmt(chg.time), 1)
            if sb and sa:
                o["stk_mid_before"], o["stk_mid_at_chg"] = round(mid(sb[-1]), 4), round(mid(sa[-1]), 4)
                ds = mid(sa[-1]) - mid(sb[-1])
                o["stk_dir"] = "UP" if ds > 1e-9 else "DOWN" if ds < -1e-9 else "FLAT"
    w.writerow(o); out.flush()
    if (i + 1) % 25 == 0: print(f"  {i+1}/{len(pick)}", flush=True)
ib.disconnect(); print("done", flush=True)
