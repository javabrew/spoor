"""Patch for quote_xcheck_seq.py: the pre-trade quote was taken only from a 3s window, so a
quote unchanged for >3s before the print was dropped. Re-fetch the LAST quote strictly before
the trade second for rows where ib_pre_bid is empty."""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib
from datetime import datetime, timedelta
from ib_insync import IB, Option
H = pathlib.Path(SPOOR_HOME)
P = H/"QUOTE_XCHECK_sample40.csv"
rows = list(csv.DictReader(P.open())); cols = list(rows[0].keys())
ib = IB(); ib.connect("127.0.0.1", 7497, clientId=244, readonly=True, timeout=45)
for r in rows:
    if r.get("ib_pre_bid") not in ("", None) or r.get("ib_post_bid") in ("", "None") and r.get("ib_pre_bid") == "None": continue
    s = r["event_symbol"][1:]; j = 0
    while not s[j].isdigit(): j += 1
    u, rest = s[:j], s[j:]
    c = ib.qualifyContracts(Option(u, "20"+rest[:6], float(rest[7:]), rest[6], "SMART", tradingClass=u))
    if not c: continue
    sec = datetime.fromisoformat(r["trade_utc"]).replace(microsecond=0)
    ba = ib.reqHistoricalTicks(c[0], "", sec.strftime("%Y%m%d-%H:%M:%S"), 10, "BID_ASK", useRth=True)
    ba = [x for x in ba if x.time < sec]
    if not ba: continue
    q = ba[-1]; p = float(r["price"])
    r.update(ib_pre_bid=q.priceBid, ib_pre_ask=q.priceAsk, ib_pre_bidsz=q.sizeBid, ib_pre_asksz=q.sizeAsk,
             ib_pre_age_s=round((sec-q.time).total_seconds(),0))
    r["ib_pre_side"] = "BUY" if p >= q.priceAsk else "SELL" if p <= q.priceBid else "INSIDE"
    r["dx_eq_ib_pre"] = abs(float(r["dx_bid"])-q.priceBid)<1e-9 and abs(float(r["dx_ask"])-q.priceAsk)<1e-9
    print("patched", r["event_symbol"], r["trade_utc"][5:19], q.priceBid, q.priceAsk, "age %ss" % r["ib_pre_age_s"], r["ib_pre_side"], flush=True)
ib.disconnect()
if "ib_pre_age_s" not in cols: cols.append("ib_pre_age_s")
with P.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore"); w.writeheader(); [w.writerow(r) for r in rows]
