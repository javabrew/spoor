"""1-MINUTE STOCK BARS from IB, 10 trading days before each anchor.

WHY 1-MINUTE AND NOT TICKS. The user, 2026-11-15: "stocks needed, 1 min resolution
only 10 days before event". One request per name covers the whole window instead of
~20 paged tick calls, and the minute is fine enough for what the stock leg is for:
spot AT THE TIME for moneyness ([[feedback-spot-at-the-time]]), and telling an
informed option buy from a reaction to a stock move that already happened
([[option-flow-is-reactive]]).

WHY IB AND NOT dxFEED. dxFeed's 1-minute Candle caps at 8,001 BARS PER REQUEST,
about 20.5 trading days, and asking for longer returns the newest 8,000 again
(tns_under.py). October 2026 sits right at that edge and drifts out daily. IB serves
1-minute bars months back and stocks never expire, so there is no contract to age out.

WHAT THIS CANNOT DO. Bars carry no bid/ask, so trades cannot be signed against the
quote. Signing must use the TICK RULE - compare each bar's close to the previous -
which the user accepted: "Re stocks price only OK". That is weaker than Lee-Ready
and it is a stated limitation, not an oversight.

SCOPE: every scheduled playground case with market cap < $100B that has a qualifying
call order - all outcome bands, because the FLAT cases are the control arm and
without them the movers have nothing to be compared against.

Resumable: one row per (sym, minute); a symbol already covering its window is skipped.

Usage:  python3.12 stock_1min_pull.py [clientId] [days_before]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, signal, sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

H = pathlib.Path(SPOOR_HOME)
OUT = H / "IB_eqbar_1min_oct26.csv"
CID = int(sys.argv[1]) if len(sys.argv) > 1 else 918
DAYS = int(sys.argv[2]) if len(sys.argv) > 2 else 10
signal.alarm(7200)

from ib_insync import IB, Stock

COLS = ["sym", "anchor", "minute_utc", "open", "high", "low", "close", "volume",
        "wap", "count"]

def targets():
    """(sym, anchor) for scheduled, sub-$100B cases with a qualifying call order."""
    MC = json.load((H / "mcap.json").open()); B = 1e9
    def f(r, k):
        try: return float(r.get(k, ""))
        except Exception: return None
    out = {}
    for r in csv.DictReader((H / "playground_orders.csv").open()):
        if r.get("scheduled") != "yes":
            continue
        m = MC.get(r["sym"])
        if m is None or m >= 100 * B:
            continue
        if r.get("side") != "C" or r.get("leg_type") != "SINGLE":
            continue
        if (f(r, "premium") or 0) < 1000 or (f(r, "lots") or 0) < 2:
            continue
        out[(r["sym"], r["anchor"])] = f(r, "gap")
    return out

def main():
    tg = targets()
    print("  %d (sym, anchor) targets, %d distinct symbols"
          % (len(tg), len({s for s, _ in tg})), flush=True)
    have = defaultdict(int)
    if OUT.exists():
        for r in csv.DictReader(OUT.open()):
            have[(r["sym"], r["anchor"])] += 1
    print("  %d already have bars on file" % len(have), flush=True)
    newf = not OUT.exists()
    fh = OUT.open("a", newline=""); w = csv.writer(fh)
    if newf: w.writerow(COLS)
    ib = IB()
    ib.connect("127.0.0.1", 7497, clientId=CID, readonly=True, timeout=40)
    print("  connected: %s" % ib.isConnected(), flush=True)
    rows = done = skip = fail = 0
    for i, ((sym, anchor), gap) in enumerate(sorted(tg.items()), 1):
        if have.get((sym, anchor), 0) > 100:
            skip += 1; continue
        q = ib.qualifyContracts(Stock(sym, "SMART", "USD"))
        if not q:
            fail += 1; print("    %-6s NOT QUALIFIED" % sym, flush=True); continue
        # end at the anchor's close; DAYS trading days back
        end = datetime.fromisoformat(anchor + "T21:00:00+00:00")
        try:
            bars = ib.reqHistoricalData(
                q[0], endDateTime=end, durationStr="%d D" % (DAYS + 4),
                barSizeSetting="1 min", whatToShow="TRADES",
                useRTH=True, formatDate=2)
        except Exception as e:
            fail += 1; print("    %-6s ERROR %s" % (sym, str(e)[:50]), flush=True); continue
        for b in bars:
            t = b.date
            if isinstance(t, str):
                continue
            w.writerow([sym, anchor, t.isoformat(), b.open, b.high, b.low, b.close,
                        b.volume, getattr(b, "average", ""), getattr(b, "barCount", "")])
            rows += 1
        done += 1
        fh.flush()
        if i % 10 == 0 or i == len(tg):
            print("    %d/%d  pulled %d  skipped %d  failed %d  rows %d"
                  % (i, len(tg), done, skip, fail, rows), flush=True)
        ib.sleep(0.3)
    fh.close(); ib.disconnect()
    print("  -> %s  (%d bars)" % (OUT.name, rows))

if __name__ == "__main__":
    main()
