"""OCTOBER OPTION PRINTS from IB, for the playground big movers.

WHY. V9 (FROZEN_dormant_long.md AMENDMENTS 14/15/22/27) proves whether an order
OPENED a position, by asking whether any assignment of open/close labels to the
session's prints can reach the published dOI with that order closing. It needs
PRINT-LEVEL data. playground_orders.csv holds ORDERS - n_prints is recorded but
the prints themselves were aggregated away - so V9 has never been computable on
the October corpus, only on the forward tape from 2026-11-10.

IB CAN SERVE THEM. Verified 2026-11-15: ENPH 2026-11-20 C40 returned 35 ticks
across the full 2026-10-20 session, four weeks back.

THE DEADLINE, and it has already bitten once. An expiry becomes unqualifiable about
a week after it passes: SNDK 2026-11-13 C120 now returns "No security definition
has been found", so every order on the 11-13 expiry is PERMANENTLY LOST. The
2026-11-20 expiry carries most of this worklist and dies around 2026-11-27, which
is why it is pulled first.

SCOPE: scheduled playground cases with |gap| >= 10%, market cap < $100B (the user,
2026-11-15: "That is fine < 100B"), single-leg calls >= $1,000 and >= 2 lots.
828 contract-sessions, 33 cases, 20 UP10 and 13 DOWN10 - against the 3-up/1-down
in the sealed fire set.

V9 NEEDS EVERY PRINT IN THE SESSION, not only the qualifying order, because the
constraint is on the whole session's labelling. So this pulls the full session for
each contract that had a qualifying order.

Resumable: one row per print, appended; a (contract, session) already on file is
skipped.

Usage:  python3.12 optprint_pull.py [clientId]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, signal, sys
from datetime import datetime, timedelta

H = pathlib.Path(SPOOR_HOME)
WL = H / "OPTPRINT_worklist.json"
OUT = H / "IB_optprint_pertrade_oct26.csv"
CID = int(sys.argv[1]) if len(sys.argv) > 1 else 916
# 20 HOURS, not 4. The first run died silently at 750 of 2,155 sessions because
# signal.alarm(14400) fired - SIGALRM's default action terminates the process and
# prints NOTHING, so the log just stopped mid-progress with no traceback. Measured
# rate is 187 contract-sessions/hour, so 2,155 needs ~11.5 hours.
signal.alarm(72000)

from ib_insync import IB, Option

COLS = ["sym", "expiry", "strike", "side", "session", "tick_utc",
        "price", "size", "exch", "cond"]

def page(ib, con, start, end, cap=12):
    """Walk forward from `start`; reqHistoricalTicks caps at 1,000 per call."""
    got, cur = [], start
    for _ in range(cap):
        try:
            t = ib.reqHistoricalTicks(con, cur, "", 1000, "TRADES", useRth=False)
        except Exception:
            break
        if not t:
            break
        got += t
        last = max(x.time for x in t)
        if last >= end or last <= cur:
            break
        cur = last
        ib.sleep(0.08)
    seen, out = set(), []
    for x in got:
        k = (x.time, x.price, x.size)
        if k in seen or not (start <= x.time <= end):
            continue
        seen.add(k); out.append(x)
    return out

def main():
    work = json.load(WL.open())
    # 2026-11-20 FIRST - that expiry stops resolving about 2026-11-27
    work.sort(key=lambda w: (w["expiry"], w["sym"], w["session"]))
    have = set()
    if OUT.exists():
        for r in csv.DictReader(OUT.open()):
            have.add((r["sym"], r["expiry"], r["strike"], r["side"], r["session"]))
    print("  %d contract-sessions on the worklist, %d already on file"
          % (len(work), len(have)), flush=True)
    newf = not OUT.exists()
    fh = OUT.open("a", newline=""); w = csv.writer(fh)
    if newf: w.writerow(COLS)
    ib = IB()
    ib.connect("127.0.0.1", 7497, clientId=CID, readonly=True, timeout=40)
    print("  connected: %s" % ib.isConnected(), flush=True)
    done = skip = empty = fail = rows = 0
    conc = {}
    for i, it in enumerate(work, 1):
        key = (it["sym"], it["expiry"], "%s" % it["strike"], it["side"], it["session"])
        if key in have:
            skip += 1; continue
        ck = (it["sym"], it["expiry"], it["strike"], it["side"])
        if ck not in conc:
            o = Option(it["sym"], it["expiry"].replace("-", ""), it["strike"],
                       it["side"], "SMART", currency="USD", multiplier="100")
            q = ib.qualifyContracts(o)
            conc[ck] = q[0] if q else None
        con = conc[ck]
        if con is None:
            fail += 1
            if fail <= 6:
                print("    UNQUALIFIABLE %s %s %s %s - expiry has aged out"
                      % (it["sym"], it["expiry"], it["side"], it["strike"]), flush=True)
            continue
        s = datetime.fromisoformat(it["session"] + "T13:00:00+00:00")
        e = s + timedelta(hours=8)
        t = page(ib, con, s, e)
        if not t:
            empty += 1
        for x in t:
            w.writerow([it["sym"], it["expiry"], it["strike"], it["side"], it["session"],
                        x.time.isoformat(), x.price, x.size,
                        getattr(x, "exchange", ""), getattr(x, "specialConditions", "")])
            rows += 1
        have.add(key); done += 1
        if i % 25 == 0 or i == len(work):
            fh.flush()
            print("    %d/%d  pulled %d  skipped %d  empty %d  unqualifiable %d  rows %d"
                  % (i, len(work), done, skip, empty, fail, rows), flush=True)
    fh.close(); ib.disconnect()
    print("  -> %s  (%d prints)" % (OUT.name, rows))

if __name__ == "__main__":
    main()
