"""Collect the option panel around ALL 123 cleanly dated announcements.

The user: "Well, do all names then. But CLEAN." Dates come from
events_nonma_collect.json - 105 dated by the item-1.01 + merger-filing + price-gap
rule with explicit exclusions, unioned with the 52 independently verified
ones, and a verified date always overrides the heuristic. 90 of the 123 are
collectable; the other 33 have no listed options or no price series.

Why a second collector rather than re-running the first: the original panel was
built around event dates found by scanning price history for each name's biggest
gap. For 42 of 92 names that gap was an earnings reaction, and only 16 of 92
were dated within 5 days of the real announcement. Everything measured on it is
void.

TWO CHANGES beyond the dates:

  CTRL_LAG 120 -> 364.  A control window 120 days earlier lands mid-quarter by
  construction, so 48% of pre-windows sat within 10 days of an earnings release
  against 3% of controls. Any "an event is imminent" detector separates those
  two for free, which is exactly the artifact that inflated the session-1
  result. 364 calendar days = 52 weeks = 4 quarters puts the control at the same
  point in the earnings cycle, one year earlier, on the same weekday.

  strike_conv entries may be a dict {"step": ...} from the original build or a
  bare float from prep.py. Both are accepted. A name with NO convention is
  SKIPPED, never defaulted to a step of 5 - that default requested symbols
  which do not exist, returned empty, and read as "no activity".

Writes panel_v2.csv

Usage:  python3.12 study/spoor/collect2.py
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
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
D = H / "data"
OUT = H / "panel_nonma.csv"
DAYS, AFTER, CHUNK = 32, 8, 35
# 364 calendar days = 52 weeks = exactly 4 quarters, so the control
# window sits at the SAME point in the earnings cycle and on the same
# weekday. 120 days put it mid-quarter, which is why 48% of pre-windows
# were within 10 days of an earnings release against 3% of controls -
# any 'an event is imminent' detector then separates them for free.
# 252 was Claude's first fix and was wrong too: CTRL_LAG is in CALENDAR
# days, and 252 calendar days is 2.77 quarters, i.e. mid-quarter again.
CTRL_LAG = 364
LO, HI = 0.85, 1.60

FIELDS = ["sym", "event_date", "window", "contract", "expiry", "strike",
          "date", "sessions_before", "close", "volume", "open_interest",
          "spot", "moneyness", "dte"]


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


_CONV = None


def step_for(sym):
    global _CONV
    if _CONV is None:
        _CONV = json.loads((D / "strike_conv.json").read_text())
    c = _CONV.get(sym)
    if c is None:
        return None
    if isinstance(c, dict):
        return float(c["step"]) if c.get("step") else None
    try:
        return float(c) or None
    except (TypeError, ValueError):
        return None


def symbols_for(sym, price, when):
    step = step_for(sym)
    if not step:
        return []
    ks, k = [], int(price * LO / step) * step
    while k <= price * HI:
        if k > 0:
            ks.append(round(k, 2))
        k += step
    return [(f".{sym}{e:%y%m%d}C{k:g}", e, k)
            for e in monthlies_after(when, 6) for k in ks]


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
                        c = await asyncio.wait_for(it.__anext__(), timeout=4)
                        if c.volume is None or c.close is None:
                            continue
                        dd = datetime.fromtimestamp(c.time / 1000,
                                                    tz=timezone.utc).date()
                        got[c.event_symbol.split("{")[0]].append(
                            (dd, float(c.close), float(c.volume),
                             float(c.open_interest or 0)))
                except Exception:
                    pass
        except Exception:
            continue
    return got


async def main():
    # events_nonma_collect.json is a LIST of {sym,date,cat,gap,px}, not the
    # {sym: {...}} map events_final.json uses.
    ev = {e["sym"] + "|" + e["date"]: {"date": e["date"], "sym": e["sym"]}
          for e in json.loads((H / "events_nonma_collect.json").read_text())}
    # MERGE all three price sources. px_v2.json holds only the 52 verified
    # names, so loading it alone silently skipped 71 collectable events for
    # "no prices" - the run covered 40 names instead of 90. ma_px_big has the
    # acquisition targets, hist_big the S&P universe, px_v2 the prep additions.
    px = {}
    for fn in ("hist_big.json", "ma_px_big.json", "px_v2.json"):
        f = D / fn
        if f.exists():
            for k, v in json.loads(f.read_text()).items():
                if v:
                    px.setdefault(k, {}).update(v)
    # second-pass mode: skip names already collected into an existing panel
    have = set()
    if len(sys.argv) > 1:
        import csv as _csv
        src = H / sys.argv[1]
        if src.exists():
            have = {r["sym"] for r in _csv.DictReader(src.open())}
            print(f"second pass: {len(have)} names already in {sys.argv[1]}, "
                  f"collecting the rest")
    s = await fdj.get_session()
    rows, done, skipped = [], 0, []

    for key, meta_ev in sorted(ev.items(), key=lambda kv: kv[1]["date"]):
        sym = meta_ev["sym"]
        if sym in have:
            continue
        if not step_for(sym):
            skipped.append(f"{sym}(no strike grid)")
            continue
        ser = {date.fromisoformat(k): v for k, v in px.get(sym, {}).items()}
        if not ser:
            skipped.append(f"{sym}(no prices)")
            continue
        anchor0 = date.fromisoformat(meta_ev["date"])
        for window, anchor in (("pre", anchor0),
                               ("ctrl", anchor0 - timedelta(days=CTRL_LAG))):
            ks = sorted(k for k in ser if k <= anchor)
            if not ks:
                continue
            spot0 = ser[ks[-1]]
            syms = symbols_for(sym, spot0, anchor)
            data = await candles(s, [t[0] for t in syms],
                                 anchor - timedelta(days=DAYS))
            meta = {t[0]: (t[1], t[2]) for t in syms}
            lo, hi = anchor - timedelta(days=DAYS), anchor + timedelta(days=AFTER)
            sess = sorted({d for rws in data.values() for d, *_ in rws
                           if lo <= d <= hi})
            zero = max([d for d in sess if d <= anchor], default=None)
            if zero is None:
                continue
            z = sess.index(zero)
            rank = {d: z - i for i, d in enumerate(sess)}
            rank = {d: r for d, r in rank.items() if -5 <= r <= 20}
            for con, rws in data.items():
                exp, strike = meta[con]
                for d, close, vol, oi in rws:
                    if d not in rank:
                        continue
                    sp = ser.get(d) or spot0
                    rows.append({
                        "sym": sym, "event_date": meta_ev["date"],
                        "window": window, "contract": con,
                        "expiry": exp.isoformat(), "strike": strike,
                        "date": d.isoformat(), "sessions_before": rank[d],
                        "close": close, "volume": vol, "open_interest": oi,
                        "spot": round(sp, 4),
                        "moneyness": round(strike / sp, 4) if sp else "",
                        "dte": (exp - d).days})
        done += 1
        print(f"  [{done}] {sym:<7}{meta_ev['date']:<12} rows {len(rows):>8,}",
              flush=True)

    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"\n  wrote {len(rows):,} rows to {OUT}")
    print(f"  {len({r['sym'] for r in rows})} names, "
          f"{len({r['contract'] for r in rows}):,} contracts")
    if skipped:
        print(f"  skipped: {' '.join(skipped)}")


if __name__ == "__main__":
    asyncio.run(main())
