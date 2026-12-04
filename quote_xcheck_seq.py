"""IB vs dxFeed quote at the SAME print, with IB's FULL quote sequence around it.
2026-11-17. Pre-specified in the theme file before running.

Sample: 40 random dxFeed prints 2026-11-13..17, size>=10, single-leg, 09:35-15:55 ET,
the ONLY print on that contract in that whole second (IB stamps whole seconds).
Per print: IB TRADES ticks in the second; IB BID_ASK ticks from t-3s to t+2s.
Saves raw IB ticks to QUOTE_XCHECK_ib_ticks{TAG}.csv and per-print results to
QUOTE_XCHECK_sample40{TAG}.csv. Usage: quote_xcheck_seq.py [seed] [tag]
A second batch (seed 261117, tag _b2) excludes batch-1 contracts and expired ones.
PRE-TRADE QUOTE = the LAST BID_ASK tick strictly before the trade second, fetched
on its own (batch 1 cut it to a 3s window and had to be patched). Limitation: the 'consumed side' test reads IB's own
quotes, so it tests IB's COHERENCE, not truth; dxFeed has no quote history.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, random, sys, pathlib
from collections import Counter
from datetime import datetime, timezone, timedelta
from ib_insync import IB, Option
H = pathlib.Path(SPOOR_HOME)
N = 40
SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 161117
TAG = sys.argv[2] if len(sys.argv) > 2 else ""
random.seed(SEED)
EXCL = set()
if TAG:
    EXCL = {r["event_symbol"] for r in csv.DictReader((H/"QUOTE_XCHECK_sample40.csv").open())}
from datetime import date as _date
rows = list(csv.DictReader((H/"DX_optprint_pertrade_fwd.csv").open(newline="")))
persec = Counter((r["event_symbol"], r["trade_utc"][:19]) for r in rows)
def ok(r):
    t = r["trade_utc"]
    if not ("2026-11-13" <= t[:10] <= "2026-11-17"): return False
    if not ("14:35" <= t[11:16] <= "20:55"): return False   # 09:35-15:55 ET (EST = UTC-5)
    try:
        if int(r["size"]) < 10 or float(r["bid_price"]) <= 0 or float(r["ask_price"]) <= 0: return False
    except Exception: return False
    if r["event_symbol"] in EXCL or r["expiry"] <= _date.today().isoformat(): return False
    return r["spread_leg"] == "False" and persec[(r["event_symbol"], t[:19])] == 1
pool = [r for r in rows if ok(r)]
random.shuffle(pool)
samp, seen = [], set()
for r in pool:
    if r["event_symbol"] in seen: continue
    seen.add(r["event_symbol"]); samp.append(r)
    if len(samp) == N: break
print("eligible prints %d, contracts %d, sampled %d" % (len(pool), len({r['event_symbol'] for r in pool}), len(samp)), flush=True)

ib = IB(); ib.connect("127.0.0.1", 7497, clientId=243, readonly=True, timeout=45)
fmt = lambda d: d.strftime("%Y%m%d-%H:%M:%S")
TK = (H/("QUOTE_XCHECK_ib_ticks%s.csv" % TAG)).open("w", newline=""); tw = csv.writer(TK)
tw.writerow(["event_symbol","trade_utc","kind","time_utc","bid_or_price","ask_or_size","bid_size_or_exch","ask_size"])
OUT = []
def side(p, b, a):
    if b is None or a is None: return ""
    if abs(p-a) < 1e-9 or p > a: return "BUY"
    if abs(p-b) < 1e-9 or p < b: return "SELL"
    return "INSIDE"
for i, r in enumerate(samp, 1):
    t = datetime.fromisoformat(r["trade_utc"]); sec = t.replace(microsecond=0)
    p, sz = float(r["price"]), int(r["size"])
    db, da = float(r["bid_price"]), float(r["ask_price"])
    o = {"event_symbol": r["event_symbol"], "trade_utc": r["trade_utc"], "price": p, "size": sz,
         "dx_exch": r["exchange_code"], "dx_bid": db, "dx_ask": da, "dx_flag": r["aggressor_side"],
         "dx_side": side(p, db, da)}
    try:
        c = ib.qualifyContracts(Option(r["under"], r["expiry"].replace("-",""), float(r["strike"]),
                                       r["side"], "SMART", tradingClass=r["under"]))[0]
        tr = ib.reqHistoricalTicks(c, "", fmt(sec+timedelta(seconds=1)), 100, "TRADES", useRth=True)
        tr = [x for x in tr if x.time.replace(microsecond=0) == sec]
        for x in tr: tw.writerow([r["event_symbol"], r["trade_utc"], "TRADE", x.time.isoformat(), x.price, x.size, x.exchange, ""])
        # quotes up to the END of t+2s; ask enough ticks to reach back past t-3s
        ba, end, need = [], sec+timedelta(seconds=3), sec-timedelta(seconds=3)
        for _ in range(4):
            chunk = ib.reqHistoricalTicks(c, "", fmt(end), 1000, "BID_ASK", useRth=True)
            if not chunk: break
            ba = chunk + ba
            if chunk[0].time <= need: break
            end = chunk[0].time
        ba = [x for x in ba if need <= x.time < sec+timedelta(seconds=3)]
        for x in ba: tw.writerow([r["event_symbol"], r["trade_utc"], "QUOTE", x.time.isoformat(), x.priceBid, x.priceAsk, x.sizeBid, x.sizeAsk])
        pre = ib.reqHistoricalTicks(c, "", fmt(sec), 10, "BID_ASK", useRth=True)
        pre = [x for x in pre if x.time < sec]
        ins = [x for x in ba if x.time == sec]
        post = [x for x in ba if x.time > sec]
        pq = pre[-1] if pre else None
        aq = (ins or post)[-1] if (ins or post) else None   # quote at END of the trade second
        aq = ins[-1] if ins else (post[0] if post else None)
        o.update({"ib_trades_in_sec": len(tr), "ib_trade_match": any(abs(x.price-p)<1e-9 and int(x.size)==sz for x in tr),
                  "ib_exch": ";".join(sorted({x.exchange for x in tr})),
                  "ib_pre_bid": pq.priceBid if pq else "", "ib_pre_ask": pq.priceAsk if pq else "",
                  "ib_pre_bidsz": pq.sizeBid if pq else "", "ib_pre_asksz": pq.sizeAsk if pq else "",
                  "ib_post_bid": aq.priceBid if aq else "", "ib_post_ask": aq.priceAsk if aq else "",
                  "ib_post_bidsz": aq.sizeBid if aq else "", "ib_post_asksz": aq.sizeAsk if aq else "",
                  "ib_quotes_in_sec": len(ins), "ib_quotes_window": len(ba),
                  "ib_pre_side": side(p, pq.priceBid, pq.priceAsk) if pq else "",
                  "ib_pre_age_s": round((sec-pq.time).total_seconds()) if pq else ""})
        o["dx_eq_ib_pre"] = bool(pq) and abs(db-pq.priceBid)<1e-9 and abs(da-pq.priceAsk)<1e-9
        o["dx_eq_ib_post"] = bool(aq) and abs(db-aq.priceBid)<1e-9 and abs(da-aq.priceAsk)<1e-9
        o["dx_bid_in_ib_stream"] = any(abs(db-x.priceBid)<1e-9 for x in ba)
        o["dx_ask_in_ib_stream"] = any(abs(da-x.priceAsk)<1e-9 for x in ba)
        cons = ""
        if pq and aq:
            if o["ib_pre_side"] == "SELL":
                cons = "BID_CONSUMED" if (aq.priceBid < pq.priceBid - 1e-9 or aq.sizeBid <= pq.sizeBid - min(sz, pq.sizeBid)*0.5) else "bid_not_consumed"
            elif o["ib_pre_side"] == "BUY":
                cons = "ASK_CONSUMED" if (aq.priceAsk > pq.priceAsk + 1e-9 or aq.sizeAsk <= pq.sizeAsk - min(sz, pq.sizeAsk)*0.5) else "ask_not_consumed"
        o["ib_consumed"] = cons
    except Exception as ex:
        o["error"] = repr(ex)[:80]
    OUT.append(o)
    print("%2d %-22s %s %5.2f x%-4d dx %s/%s %-6s | IB pre %s/%s %-6s post %s/%s %s" % (i, r["event_symbol"], r["trade_utc"][5:23], p, sz, db, da, o["dx_side"],
          o.get("ib_pre_bid"), o.get("ib_pre_ask"), o.get("ib_pre_side"), o.get("ib_post_bid"), o.get("ib_post_ask"), o.get("ib_consumed","")), flush=True)
TK.close(); ib.disconnect()
cols = sorted({k for o in OUT for k in o}, key=lambda k: list(OUT[0]).index(k) if k in OUT[0] else 99)
with (H/("QUOTE_XCHECK_sample40%s.csv" % TAG)).open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); [w.writerow(o) for o in OUT]
print("wrote QUOTE_XCHECK_sample40.csv, QUOTE_XCHECK_ib_ticks.csv")
