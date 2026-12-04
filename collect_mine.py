"""Bulk collection for a proper mining sample. Resumable, writes incrementally.

The user: "We need some data mining process on large sample, not trying this
and that." Today's testing was ad-hoc - roughly twenty hypotheses against ~80
positives, which exhausts the family-wise error budget and makes any p=0.04
meaningless. A mining process needs a big sample and an out-of-sample holdout;
then mining is legitimate because only the holdout score counts.

WHAT THIS COLLECTS, one 20-session pre-window per ROW of the target list:

  POS   every dated material gap - events_any.json (362 events, 171 names) plus
        the verified tradeable M&A list. Collected PER EVENT, not per name: the
        existing panels hold one window per name, which is why the sample has
        been stuck near 80.
  FAKE  random (name, date) pairs from names that have a strike grid and deep
        price history, with every date within +/-40 sessions of ANY known event
        for that name excluded, so a fake is not a positive in disguise.

TWO LESSONS FROM TODAY BUILT IN:

  INCREMENTAL WRITES. An earlier 2-hour collection wrote only at the end and
  was killed, producing nothing. This appends after every window and can be
  re-run to resume - it skips (sym, anchor, group) already present.

  PHANTOM GUARD. DXFeed returns a candle for ANY syntactically valid option
  symbol, including tickers that do not exist, carrying a close and a NULL
  volume. Only a non-null volume proves a trade. Filtering on close alone
  produced 18,210 junk rows today.

Writes panel_mine.csv.

Usage:  python3.12 study/spoor/collect_mine.py [n_fakes]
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
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
D = H / "data"
OUT = H / "panel_mine.csv"
DAYS, CHUNK, N_EXP = 32, 100, 3
TIMEOUT = 1.5
# CHUNK 35 / timeout 4.0 cost 15.5s per 100 symbols because every chunk with no
# data waits out the full timeout, and a strike grid is mostly empty symbols.
# CHUNK 100 / timeout 1.5 does the same work in 2.6s and returns MORE candles
# (1283 vs 1250). Measured 2026-10-25. The old 35 ceiling was over-cautious.
LO, HI = 0.92, 1.40   # trimmed: the feature buckets start at 0.95
EVENT_GUARD = 40          # calendar days around any known event, for fakes
FIELDS = ["group", "sym", "anchor", "items", "contract", "expiry", "strike",
          "date", "sessions_before", "close", "volume", "open_interest",
          "spot", "moneyness", "dte"]


def third_friday(y, m):
    d = date(y, m, 1)
    while d.weekday() != 4:
        d += timedelta(days=1)
    return d + timedelta(days=14)


def monthlies_after(d, n):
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
            async with DXLinkStreamer(session) as st:
                await st.subscribe_candle(
                    syms[i:i + CHUNK], "1d",
                    start_time=datetime.combine(start, datetime.min.time(),
                                                tzinfo=timezone.utc))
                it = st.listen(Candle).__aiter__()
                try:
                    while True:
                        c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                        if c.volume is None or c.close is None:   # PHANTOM GUARD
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


async def main():
    n_fake = int(sys.argv[1]) if len(sys.argv) > 1 else 1200
    conv = json.loads((D / "strike_conv.json").read_text())

    def step(s):
        c = conv.get(s)
        v = c.get("step") if isinstance(c, dict) else c
        return float(v) if v else None

    px = {}
    for fn in ("hist_big.json", "ma_px_big.json", "px_v2.json",
               "hist_snapshot.json"):
        f = D / fn
        if f.exists():
            for k, v in json.loads(f.read_text()).items():
                if v:
                    px.setdefault(k, {}).update(
                        dict(v) if isinstance(v, list) else v)

    # equity_daily.json covers the whole live universe; it stores
    # [close, volume, high, low, open] per date - keep the close.
    eqf = D / "equity_daily.json"
    if eqf.exists():
        for k, v in json.loads(eqf.read_text()).items():
            if v:
                px.setdefault(k, {}).update(
                    {d: (c[0] if isinstance(c, list) else c) for d, c in v.items()})

    ea = json.loads((D / "events_any.json").read_text())
    tr = json.loads((H / "events_tradeable.json").read_text())
    # POS = non-earnings gap events inside the LIVE scan universe. 2.02 is
    # earnings: the control, not a signal. Restricting to the live universe
    # keeps the fit and the deployment on the same pool.
    live = set(json.loads((H / "universe_optionable.json").read_text()))
    targets = []
    for r in ea:
        if "2.02" in (r.get("items") or []): continue
        if r["sym"] not in live: continue
        targets.append(("POS", r["sym"], r["date"],
                        "|".join(r.get("items") or [])))
    for s, v in tr.items():
        targets.append(("POS", s, v["date"], "merger"))

    # every known event date per name, so fakes avoid them
    known = defaultdict(list)
    for r in ea:
        known[r["sym"]].append(date.fromisoformat(r["date"]))
    for s, v in tr.items():
        known[s].append(date.fromisoformat(v["date"]))

    pool = [s for s in px if step(s) and len(px[s]) > 400]
    random.seed(17)
    fakes, tries = [], 0
    while len(fakes) < n_fake and tries < n_fake * 40:
        tries += 1
        s = random.choice(pool)
        ds = sorted(px[s])
        cand = date.fromisoformat(random.choice(ds[60:-10]))
        if any(abs((cand - k).days) <= EVENT_GUARD for k in known.get(s, ())):
            continue
        fakes.append(("FAKE", s, cand.isoformat(), ""))
    targets += fakes

    done = set()
    if OUT.exists():
        with OUT.open() as f:
            for r in csv.DictReader(f):
                done.add((r["group"], r["sym"], r["anchor"]))
    todo = [t for t in targets if (t[0], t[1], t[2]) not in done
            and step(t[1]) and px.get(t[1])]
    print(f"targets {len(targets)}   already done {len(done)}   to collect "
          f"{len(todo)}", flush=True)
    print(f"  POS {sum(1 for t in todo if t[0]=='POS')}   "
          f"FAKE {sum(1 for t in todo if t[0]=='FAKE')}\n", flush=True)

    s = await fdj.get_session()
    new = not OUT.exists()
    fh = OUT.open("a", newline="")
    w = csv.DictWriter(fh, fieldnames=FIELDS)
    if new:
        w.writeheader()
    tot = 0
    for i, (grp, sym, anchor_s, items) in enumerate(todo, 1):
        anchor = date.fromisoformat(anchor_s)
        ser = {date.fromisoformat(k): v for k, v in px[sym].items()}
        # STRICTLY BEFORE the anchor. Using the anchor-date price centres the
        # strike grid on a price that ALREADY CONTAINS the announcement gap -
        # positives then carry grids sitting 31.6% above their pre-event spot
        # against 12.1% for fakes, and a model reads that offset as the gap.
        # Measured 2026-10-25: it produced a spurious test AUC of 0.854.
        ks = sorted(k for k in ser if k < anchor)
        if not ks or (anchor - ks[-1]).days > 7:
            continue
        spot = ser[ks[-1]]
        stp = step(sym)
        strikes, k = [], int(spot * LO / stp) * stp
        while k <= spot * HI:
            if k > 0:
                strikes.append(round(k, 2))
            k += stp
        pairs = [(f".{sym}{e:%y%m%d}C{kk:g}", e, kk)
                 for e in monthlies_after(anchor, N_EXP) for kk in strikes]
        data = await candles(s, [p[0] for p in pairs],
                             anchor - timedelta(days=DAYS))
        meta = {p[0]: (p[1], p[2]) for p in pairs}
        lo = anchor - timedelta(days=DAYS)
        sess = sorted({d for rws in data.values() for d, *_ in rws
                       if lo <= d <= anchor})
        if not sess:
            continue
        z = len(sess) - 1
        rank = {d: z - i2 for i2, d in enumerate(sess)}
        rank = {d: r for d, r in rank.items() if 0 <= r <= 20}
        rows = []
        for con, rws in data.items():
            exp, strike = meta[con]
            for d, close, v, o in rws:
                if d not in rank:
                    continue
                sp = ser.get(d) or spot
                rows.append({
                    "group": grp, "sym": sym, "anchor": anchor_s,
                    "items": items, "contract": con,
                    "expiry": exp.isoformat(), "strike": strike,
                    "date": d.isoformat(), "sessions_before": rank[d],
                    "close": close, "volume": v, "open_interest": o,
                    "spot": round(sp, 4),
                    "moneyness": round(strike / sp, 4) if sp else "",
                    "dte": (exp - d).days})
        w.writerows(rows)
        fh.flush()
        tot += len(rows)
        if i % 25 == 0 or i == len(todo):
            print(f"  [{i}/{len(todo)}] {grp} {sym} {anchor_s}  "
                  f"rows this session {tot:,}", flush=True)
    fh.close()
    print(f"\n  appended {tot:,} rows to {OUT.name}")


if __name__ == "__main__":
    asyncio.run(main())
