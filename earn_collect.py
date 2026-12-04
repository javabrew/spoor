"""Collect 5-minute option bars for the RANDOM EARNINGS sample.

Same machinery as parts.py, different source. parts.py drew from broad_gaps.json
- i.e. from events that had ALREADY moved 10%. This draws from earn_sample.csv,
which was selected off the SEC earnings calendar with no knowledge of the
outcome, so the resulting panel contains the false-positive arm that every
previous panel lacked.

Three things carry over from parts.py because each was paid for:
  - the UNDERLYING is subscribed at the same interval (side="EQ" rows), so
    moneyness can be judged against spot AT THE TIME of each bar;
  - CHUNK is 100, because the streamer throws above it and a bare except once
    swallowed every failure while the run reported success;
  - a wall-clock BUDGET per chunk, because live streams never go quiet during
    market hours.

EXPIRIES COVER WEEKLIES AND MONTHLIES. See monthlies() - taking only the next
four Fridays returned nothing at all for the eight sampled names that list no
weekly options.

The strike grid is centred on PREV_CLOSE - the close before the reaction
session - not on any post-release price.

grp is "EARN" (or "CTRL") for every row. The realised move is carried in `gap` for scoring
only; it played no part in selection.

Usage:  python3.12 study/spoor/earn_collect.py [start] [count]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, json, pathlib, sys, time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
START = int(sys.argv[1]) if len(sys.argv) > 1 else 0
COUNT = int(sys.argv[2]) if len(sys.argv) > 2 else 999
# "ctrl" collects the NON-MOVERS into their own panel. Same collector, same
# expiry rule, same strike grid - the control arm has to be measured by
# identical machinery or the comparison is between methods, not samples.
WHICH = sys.argv[3] if len(sys.argv) > 3 else "mover"
SRC = H / ("earn_ctrl.csv" if WHICH == "ctrl" else "earn_sample.csv")
OUT = H / ("panel_ctrl5.csv" if WHICH == "ctrl" else "panel_earn5.csv")
IVAL, DAYS = "5m", 24
CHUNK, TIMEOUT, BUDGET = 100, 1.5, 70.0
FIELDS = ["grp", "sym", "anchor", "pre_end", "gap", "side", "contract",
          "expiry", "strike", "ts", "date", "close", "volume", "bid_volume",
          "ask_volume", "open_interest", "iv", "vwap"]


def step_for(s):
    if s < 25:
        return 0.5
    if s < 100:
        return 1.0
    if s < 250:
        return 2.5
    if s < 600:
        return 5.0
    return 10.0


def fridays(d, n=4):
    out, x = [], d + timedelta(days=1)
    while len(out) < n:
        if x.weekday() == 4:
            out.append(x)
        x += timedelta(days=1)
    return out


def monthlies(d, n=2):
    """the next n standard monthly expiries - the THIRD Friday of the month.

    WITHOUT THESE, EIGHT OF FIFTY CASES RETURNED NO OPTIONS AT ALL. EFX, HAS,
    WGO, ALLE, BMI, EGBN, OII and POOL list monthly expiries only, and the next
    four Fridays after a 2026-10-20 anchor are 10-23, 10-30, 11-06 and 11-13 -
    every one a weekly those names do not have. A 2026-10-23 anchor happened to
    reach 11-20, the November monthly, which is the only reason its cases
    returned data. parts.py carries the same defect, which quietly biased parts
    1 and 2 toward weekly-listed large caps.
    """
    out, y, m = [], d.year, d.month
    while len(out) < n:
        x = date(y, m, 1)
        x += timedelta(days=(4 - x.weekday()) % 7 + 14)      # 3rd Friday
        if x > d:
            out.append(x)
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return out


async def pull(s, syms, start):
    got, errs = defaultdict(list), 0
    for i in range(0, len(syms), CHUNK):
        t0 = time.time()
        try:
            async with DXLinkStreamer(s) as st:
                await st.subscribe_candle(
                    syms[i:i + CHUNK], IVAL,
                    start_time=datetime.combine(start, datetime.min.time(),
                                                tzinfo=timezone.utc))
                it = st.listen(Candle).__aiter__()
                try:
                    while time.time() - t0 < BUDGET:
                        c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                        if c.volume is None or c.close is None:
                            continue
                        got[c.event_symbol.split("{")[0]].append(c)
                except Exception:
                    pass
        except Exception as e:
            errs += 1
            print(f"      chunk at {i} FAILED: {type(e).__name__}", flush=True)
    return got, errs


async def main():
    with SRC.open() as f:
        sel = list(csv.DictReader(f))[START:START + COUNT]
    done = set()
    if OUT.exists():
        with OUT.open() as f:
            for r in csv.DictReader(f):
                done.add((r["sym"], r["anchor"]))
    todo = [t for t in sel if (t["sym"], t["anchor"]) not in done]
    print(f"  {len(sel)} sampled events, {len(sel)-len(todo)} already stored, "
          f"{len(todo)} to collect", flush=True)
    s = await fdj.get_session()
    new = not OUT.exists()
    fh = OUT.open("a", newline="")
    w = csv.DictWriter(fh, fieldnames=FIELDS)
    if new:
        w.writeheader()
    tot, empty, cerr, t0 = 0, 0, 0, time.time()
    for i, t in enumerate(todo, 1):
        sym, anchor = t["sym"], date.fromisoformat(t["anchor"])
        spot = float(t["prev_close"])
        stp = step_for(spot)
        ks, k = [], int(spot * 0.80 / stp) * stp
        while k <= spot * 1.15:
            ks.append(round(k, 2))
            k += stp
        exps = sorted(set(fridays(anchor)) | set(monthlies(anchor)))
        syms = ([sym]
                + [f".{sym}{e:%y%m%d}P{kk:g}" for e in exps for kk in ks if kk < spot * 1.06]
                + [f".{sym}{e:%y%m%d}C{kk:g}" for e in exps for kk in ks if kk > spot * 0.94])
        data, errs = await pull(s, syms, anchor - timedelta(days=DAYS))
        cerr += errs
        n = 0
        for cn, bars in data.items():
            isq = (cn == sym)
            if not isq:
                body = cn[1 + len(sym):]
                exp, sd, kk = body[:6], body[6], float(body[7:])
            for c in bars:
                dt = datetime.fromtimestamp(c.time / 1000, tz=timezone.utc)
                if dt.date() > anchor:
                    continue
                w.writerow(dict(
                    grp=t.get("grp", "EARN"), sym=sym, anchor=t["anchor"],
                    pre_end=t["pre_end"], gap=t["move_pct"],
                    side="EQ" if isq else sd, contract=cn,
                    expiry="" if isq else exp, strike=0.0 if isq else kk,
                    ts=dt.isoformat(), date=dt.date().isoformat(),
                    close=c.close, volume=c.volume, bid_volume=c.bid_volume,
                    ask_volume=c.ask_volume,
                    open_interest=0 if isq else c.open_interest,
                    iv=c.imp_volatility, vwap=c.vwap))
                n += 1
        if n == 0:
            empty += 1
        fh.flush()
        tot += n
        el = time.time() - t0
        print(f"  [{i}/{len(todo)}] {sym:<6}{anchor} rel {t['when']} "
              f"{float(t['move_pct']):>+6.1f}% ${spot:>8.2f}  {len(syms):>4} syms"
              f"  {n:>6} bars  tot {tot:,}  ETA {el/i*(len(todo)-i)/60:.0f}m",
              flush=True)
    fh.close()
    print(f"\n  done: {tot:,} bars, {empty} empty, {cerr} chunk failures",
          flush=True)


asyncio.run(main())
