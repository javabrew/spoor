"""Backfill ONE missed session of option trades from IB, for contracts the
dxFeed tape already follows.

WHY, 2026-12-02. The Mac rebooted at 06:00 PT on 2026-12-01, after the 05:45
run_tns.py trigger, so no live tape was recorded that day. tns_backfill.py
(dxFeed fromTime) returned 1 print for Dec 1: dxFeed TimeAndSale history now
reaches only the CURRENT session (probed 2026-12-02 on SPY/QQQ/AEO options).
IB reqHistoricalTicks keeps option ticks ~4.9 weeks for UNEXPIRED contracts.

WHAT IB DOES NOT GIVE, so this is a SEPARATE FILE, never appended to
DX_optprint_pertrade_fwd.csv:
  - no aggressor_side (dxFeed states it; here it is empty)
  - no NBBO at the trade (bid/ask empty; fill later if needed)
  - specialConditions drops the uppercase I code ([[opra-condition-codes]])

PAGING. reqHistoricalTicks returns at most 1000 ticks from startDateTime. A
full page is cut at its LAST TIMESTAMP: ticks at that second are dropped and
the next page starts AT that second, so the boundary second is read whole
exactly once. Repeated identical prints are REAL (see tape-cleaning) and are
never deduplicated.

Usage: python3.12 ib_tns_day.py YYYY-MM-DD SYM [SYM ...]
Writes IB_optprint_<date>.csv (resumable: skips contracts already finished,
listed in IB_optprint_<date>.done).
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, re, sys, time, pathlib
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from ib_insync import IB, Option

H = pathlib.Path(SPOOR_HOME)
DAY = sys.argv[1]
NAMES = set(sys.argv[2:])
OUT = H / f"IB_optprint_{DAY}.csv"
DONE = H / f"IB_optprint_{DAY}.done"
ET = ZoneInfo("America/New_York")
COLS = ["src", "event_symbol", "under", "expiry", "side", "strike", "trade_utc",
        "price", "size", "exchange_code", "exchange_sale_conditions",
        "past_limit", "unreported", "page"]

# contracts: every symbol the dxFeed tape followed for these names since a week
# before DAY, still unexpired on DAY
lo = (datetime.fromisoformat(DAY) - timedelta(days=7)).date().isoformat()
syms = set()
if len(sys.argv) == 3 and sys.argv[2].startswith("@"):
    # an explicit contract list, one .SYMyymmddCK per line - used 2026-12-02 for
    # the 1,014 contracts of the collector's Dec 1 grid that never printed into
    # the dxFeed tape (rebuilt from tns_pinned.json + collect_tns expiries())
    syms = {l.strip() for l in open(H / sys.argv[2][1:]) if l.strip()}
    NAMES = {re.match(r"\.([A-Z]+)", x).group(1) for x in syms}
else:
    for r in csv.DictReader(open(H / "DX_optprint_pertrade_fwd.csv")):
        if r["under"] in NAMES and r["expiry"] >= DAY and r["trade_utc"][:10] >= lo:
            syms.add(r["event_symbol"])
syms = sorted(syms)
done = set(DONE.read_text().split()) if DONE.exists() else set()
print(f"  {len(syms)} contracts for {len(NAMES)} names, {len(done)} already done",
      flush=True)

new = not OUT.exists()
fh = open(OUT, "a", newline=""); w = csv.DictWriter(fh, fieldnames=COLS)
if new: w.writeheader(); fh.flush()
dfh = open(DONE, "a")

ib = IB(); ib.connect("127.0.0.1", 7497, clientId=62, readonly=True, timeout=25)
open_et = datetime.fromisoformat(DAY + "T09:30:00").replace(tzinfo=ET)
close_utc = datetime.fromisoformat(DAY + "T16:00:00").replace(tzinfo=ET).astimezone(timezone.utc)

def parse(s):
    m = re.match(r"\.([A-Z]+)(\d{6})([CP])([\d.]+)$", s)
    u, ymd, cp, k = m.groups()
    return u, f"20{ymd[:2]}-{ymd[2:4]}-{ymd[4:6]}", cp, k

n_ok = n_fail = n_rows = 0
t_start = time.time()
for i, s in enumerate(syms, 1):
    if s in done: continue
    u, exp, cp, k = parse(s)
    try:
        q = ib.qualifyContracts(Option(u, exp.replace("-", ""), float(k), cp,
                                       "SMART", currency="USD"))
    except Exception:
        q = []
    if not q:
        n_fail += 1
        print(f"  {s:<22} NO_CONTRACT", flush=True)
        dfh.write(s + "\n"); dfh.flush(); continue
    con = q[0]
    start, page, got, failed = open_et, 0, [], False
    while True:
        page += 1
        try:
            ticks = ib.reqHistoricalTicks(con, startDateTime=start, endDateTime="",
                                          numberOfTicks=1000, whatToShow="TRADES",
                                          useRth=True)
        except Exception as e:
            print(f"  {s:<22} ERROR {type(e).__name__}: {str(e)[:60]}", flush=True)
            failed = True; break
        ticks = [t for t in (ticks or []) if t.time <= close_utc]
        if len(ticks) < 1000:
            got += [(t, page) for t in ticks]; break
        last = ticks[-1].time
        keep = [t for t in ticks if t.time < last]
        if not keep:                       # 1000 prints inside one second
            print(f"  {s:<22} WARN 1000 ticks in one second at {last}, advancing 1s",
                  flush=True)
            got += [(t, page) for t in ticks]; start = last + timedelta(seconds=1)
        else:
            got += [(t, page) for t in keep]; start = last
    if failed:
        n_fail += 1; continue              # NOT marked done: a rerun retries it
    for t, pg in got:
        a = t.tickAttribLast
        w.writerow({"src": "IB", "event_symbol": s, "under": u, "expiry": exp,
                    "side": cp, "strike": k,
                    "trade_utc": t.time.astimezone(timezone.utc).isoformat(),
                    "price": t.price, "size": t.size, "exchange_code": t.exchange,
                    "exchange_sale_conditions": t.specialConditions,
                    "past_limit": getattr(a, "pastLimit", ""),
                    "unreported": getattr(a, "unreported", ""), "page": pg})
    fh.flush(); dfh.write(s + "\n"); dfh.flush()
    n_ok += 1; n_rows += len(got)
    if i % 25 == 0 or got:
        print(f"  [{i}/{len(syms)}] {s:<22} {len(got):>5} prints  total {n_rows}"
              f"  {time.time()-t_start:.0f}s", flush=True)

print(f"\n  DONE {DAY}: {n_ok} contracts read, {n_fail} failed, {n_rows} prints"
      f" -> {OUT.name}", flush=True)
ib.disconnect()
