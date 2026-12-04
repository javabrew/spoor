"""Collect SAME-DAY FALSE POSITIVES to compare against the real ones.

The user: "We need to collect positives and compare them with fakes. And find
the properties that differ."

WHY THIS IS A DIFFERENT QUESTION FROM EVERYTHING TESTED SO FAR. Every test in
this project compared an event window against the SAME NAME 364 days earlier.
That answers "is this window unusual for this name" - and the answer is barely:
pre-announcement windows fire at 55%, controls at 36%. But that was never the
decision being made. The real decision is "among today's 68 fires, which one is
the deal?" - a comparison of names against EACH OTHER on the SAME DAY. It has
never been tested.

So the control here is not the same name a year ago. It is a DIFFERENT name over
the IDENTICAL 20 sessions, which holds the market, the sector moves, the vol
regime and the macro calendar fixed by construction.

  anchor      the real event's announcement date, so windows align exactly
  candidates  names with price history and a learned strike grid, price-matched
              to the positive within +/-50%, and NOT themselves in the event
              list - a fake must have no deal behind it
  window      labelled "fake"; whichever of them fire are the false positives

PHANTOM GUARD: DXFeed returns a candle for ANY valid-looking option symbol,
including tickers that do not exist, with volume=None. Only a non-null volume
proves a trade. Filtering on close alone produced 18,210 junk rows earlier
today.

Writes panel_fakes.csv.

Usage:  python3.12 study/spoor/collect_fakes.py [n_per_event]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio
import csv
import json
import pathlib
import random
import statistics as st
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
D = H / "data"
OUT = H / "panel_fakes.csv"
DAYS, CHUNK = 32, 35
N_EXP = 3          # 3 expiries is enough for a sessions 1-3 moneyness test
LO, HI = 0.98, 1.45   # OTM only - that is what the moneyness test needs
MNY_LO, MNY_HI, PX_MAX = 1.00, 1.30, 2.00
SIG_N, BASE_N, SPIKE_MIN, VOI_MIN = 3, 7, 3.0, 0.5
FIELDS = ["sym", "anchor", "match_for", "window", "contract", "expiry",
          "strike", "date", "sessions_before", "close", "volume",
          "open_interest", "spot", "moneyness", "dte"]


def third_friday(y, m):
    d = date(y, m, 1)
    while d.weekday() != 4:
        d += timedelta(days=1)
    return d + timedelta(days=14)


def monthlies_after(d, n=6):
    out, y, m = [], d.year, d.month
    while len(out) < n:
        e = third_friday(y, m)
        if e > d:
            out.append(e)
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return out


async def candles(session, syms, start):
    got = defaultdict(list)
    for i in range(0, len(syms), CHUNK):
        try:
            async with DXLinkStreamer(session) as stm:
                await stm.subscribe_candle(
                    syms[i:i + CHUNK], "1d",
                    start_time=datetime.combine(start, datetime.min.time(),
                                                tzinfo=timezone.utc))
                it = stm.listen(Candle).__aiter__()
                try:
                    while True:
                        c = await asyncio.wait_for(it.__anext__(), timeout=4)
                        # PHANTOM GUARD - a candle alone proves nothing
                        if c.volume is None or c.close is None:
                            continue
                        d = datetime.fromtimestamp(c.time / 1000,
                                                   tz=timezone.utc).date()
                        got[c.event_symbol.split("{")[0]].append(
                            (d, float(c.close), float(c.volume),
                             float(c.open_interest or 0)))
                except Exception:
                    pass
        except Exception:
            continue
    return got


def fired(byday, byoi):
    """Did this window fire anywhere in sessions 1-10? Same rule as the tests."""
    for s in range(1, 11):
        hist = list(range(s, s + SIG_N + BASE_N))
        if hist[-1] > 20:
            continue
        sig = [byday.get(x, 0.0) for x in hist[:SIG_N]]
        base = [byday.get(x, 0.0) for x in hist[SIG_N:]]
        b = st.mean(base) if base else 0.0
        sp = (st.mean(sig) / b) if b > 0 else (float("inf") if sum(sig) > 0 else 0.0)
        pk = max([byoi.get(x, 0.0) for x in hist], default=0.0)
        voi = (sum(sig) / pk) if pk > 0 else 0.0
        if sp >= SPIKE_MIN and voi >= VOI_MIN:
            return True
    return False


async def main():
    per = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    ev = json.loads((H / "events_tradeable.json").read_text())
    conv = json.loads((D / "strike_conv.json").read_text())

    def step(s):
        c = conv.get(s)
        v = c.get("step") if isinstance(c, dict) else c
        return float(v) if v else None

    px = {}
    for fn in ("hist_big.json", "ma_px_big.json", "px_v2.json"):
        f = D / fn
        if f.exists():
            for k, v in json.loads(f.read_text()).items():
                if v:
                    px.setdefault(k, {}).update(
                        dict(v) if isinstance(v, list) else v)

    # which real events actually fired - those are the positives to match
    pos = []
    vol = defaultdict(lambda: defaultdict(float))
    oi = defaultdict(lambda: defaultdict(float))
    for r in csv.DictReader((H / "panel_full.csv").open()):
        if r["window"] != "pre" or r["sym"] not in ev:
            continue
        try:
            s = int(r["sessions_before"]); d = int(r["dte"])
            m = float(r["moneyness"]); p = float(r["close"] or 0)
            v = float(r["volume"] or 0); o = float(r["open_interest"] or 0)
        except (TypeError, ValueError):
            continue
        if not (1 <= s <= 20) or d <= 0 or not (MNY_LO <= m < MNY_HI):
            continue
        if p <= 0 or p > PX_MAX:
            continue
        vol[r["sym"]][s] += v
        oi[r["sym"]][s] = max(oi[r["sym"]][s], o)
    for sym in vol:
        if fired(vol[sym], oi[sym]):
            pos.append(sym)
    print(f"{len(pos)} positives to match: {' '.join(sorted(pos))}\n")

    # candidate pool: has prices, has a grid, is NOT an event
    pool = [s for s in px if step(s) and s not in ev]
    print(f"candidate pool {len(pool)} names\n")
    random.seed(11)
    s = await fdj.get_session()
    rows, used = [], 0

    for sym in sorted(pos):
        anchor = date.fromisoformat(ev[sym]["date"])
        ser0 = {date.fromisoformat(k): v for k, v in px.get(sym, {}).items()}
        ks0 = sorted(k for k in ser0 if k <= anchor)
        target = ser0[ks0[-1]] if ks0 else None
        cands = []
        for c in pool:
            sc = {date.fromisoformat(k): v for k, v in px[c].items()}
            kk = sorted(k for k in sc if k <= anchor)
            if not kk or (anchor - kk[-1]).days > 7:
                continue
            p = sc[kk[-1]]
            if target and not (0.5 * target <= p <= 1.5 * target):
                continue
            cands.append((c, p, sc))
        random.shuffle(cands)
        got = 0
        for c, spot, sc in cands:
            if got >= per:
                break
            stp = step(c)
            strikes = []
            k = int(spot * LO / stp) * stp
            while k <= spot * HI:
                if k > 0:
                    strikes.append(round(k, 2))
                k += stp
            pairs = [(f".{c}{e:%y%m%d}C{kk:g}", e, kk)
                     for e in monthlies_after(anchor, N_EXP) for kk in strikes]
            data = await candles(s, [p[0] for p in pairs],
                                 anchor - timedelta(days=DAYS))
            if not data:
                continue
            meta = {p[0]: (p[1], p[2]) for p in pairs}
            lo = anchor - timedelta(days=DAYS)
            sess = sorted({d for rws in data.values() for d, *_ in rws
                           if lo <= d <= anchor})
            if not sess:
                continue
            z = len(sess) - 1
            rank = {d: z - i for i, d in enumerate(sess)}
            rank = {d: r for d, r in rank.items() if 0 <= r <= 20}
            for con, rws in data.items():
                exp, strike = meta[con]
                for d, close, v, o in rws:
                    if d not in rank:
                        continue
                    sp_ = sc.get(d) or spot
                    rows.append({
                        "sym": c, "anchor": anchor.isoformat(),
                        "match_for": sym, "window": "fake", "contract": con,
                        "expiry": exp.isoformat(), "strike": strike,
                        "date": d.isoformat(), "sessions_before": rank[d],
                        "close": close, "volume": v, "open_interest": o,
                        "spot": round(sp_, 4),
                        "moneyness": round(strike / sp_, 4) if sp_ else "",
                        "dte": (exp - d).days})
            got += 1
            used += 1
        print(f"  {sym:<7}{anchor}  {got} fakes collected   "
              f"rows {len(rows):>8,}", flush=True)

    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"\n  wrote {len(rows):,} rows to {OUT.name}")
    print(f"  {used} fake name-windows across {len(pos)} event dates")


if __name__ == "__main__":
    asyncio.run(main())
