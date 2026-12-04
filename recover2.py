"""FAILED ATTEMPT, kept as a record so it is not repeated. Do not run.

Goal: recover the 39 verified events that produced no panel rows, by probing
the historical candle feed for real strikes instead of asking for a live option
chain (get_option_chain returns 0 expiries for all of them).

WHY IT FAILED, and the trap to remember:

  DXFEED RETURNS A CANDLE FOR ANY SYNTACTICALLY VALID OPTION SYMBOL.

  .ZZZZ240621C50 - a ticker that does not exist - returns one candle, with a
  close and with volume=None and open_interest=None. So does .SIRI240621C27.25,
  a strike off the real grid. The probe therefore "found" 100% real strikes for
  every name (NATH 102/102, DDS 119/119) and learned nothing; the step it
  "learned" was always the probe step it was handed.

  The collection that followed wrote 18,210 rows of which ZERO had volume and
  ZERO had open interest. Deleted.

  The project already knew "absence of a candle means did not trade, never
  zero". This is the inverse and it is sharper: PRESENCE OF A CANDLE MEANS
  NOTHING. Only a non-null volume proves a contract traded. collect.py and
  collect3.py were correct to filter `if c.volume is None: continue`, and
  collect3.py returning 0 rows for these 39 names was the right answer, not a
  bug.

CONCLUSION: the 39 events are genuinely unrecoverable. Their options either do
not exist or never traded, which is the same thing for a volume-based
detector. The tested sample is 47 of 123 and that is the ceiling.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))

import re
import asyncio
import csv
import json
import pathlib
import statistics
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
D = H / "data"
OUT = H / "panel_recovered.csv"
DAYS, AFTER, CHUNK, CTRL_LAG = 32, 8, 35, 364
PROBE_LO, PROBE_HI = 0.90, 1.40     # narrow: the signal band is 1.00-1.30
COLL_LO, COLL_HI = 0.85, 1.60       # same as collect3, for payoff measurement
FIELDS = ["sym", "event_date", "window", "contract", "expiry", "strike",
          "date", "sessions_before", "close", "volume", "open_interest",
          "spot", "moneyness", "dte"]

TARGETS = ["SIRI", "TEAD", "VISN", "BGC", "SQNS", "HUCK",
           "BATL", "AIRI", "LSTA", "HSCS", "JTAI", "SONM", "PED", "MHLA",
           "BNKK", "PTHS", "CRBD", "SMTI", "BOW", "FNWD", "EFSI", "NATH", "DDS"]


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


def grid(spot, lo, hi, step):
    ks, k = [], int(spot * lo / step) * step
    while k <= spot * hi:
        if k > 0:
            ks.append(round(k, 2))
        k += step
    return ks


async def candles(session, syms, start):
    """contract -> [(date, close, volume, oi)]. Absence means DID NOT TRADE."""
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
                        if c.close is None:
                            continue
                        d = datetime.fromtimestamp(c.time / 1000,
                                                   tz=timezone.utc).date()
                        got[c.event_symbol.split("{")[0]].append(
                            (d, float(c.close), float(c.volume or 0),
                             float(c.open_interest or 0)))
                except Exception:
                    pass
        except Exception:
            continue
    return got


async def learn_step(session, sym, anchor, spot):
    """Probe one expiry on a fine grid; the modal gap between strikes that
    return candles IS the grid. 0.5 divides every US strike grid, so the probe
    set is a superset and a missing symbol just returns nothing."""
    fine = 0.5 if spot < 200 else 2.5
    exp = monthlies_after(anchor, 2)[-1]
    ks = grid(spot, PROBE_LO, PROBE_HI, fine)
    syms = [f".{sym}{exp:%y%m%d}C{k:g}" for k in ks]
    got = await candles(session, syms, anchor - timedelta(days=20))
    # was `s.split("C")[-1]` - works for calls, raises on puts, where
    # ".INTC261120P101".split("C")[-1] is "261120P101". 2026-10-27.
    real = sorted(float(re.search(r"\d{6}[CP]([\d.]+)$", s).group(1))
                  for s in got if re.search(r"\d{6}[CP]([\d.]+)$", s))
    if len(real) < 3:
        return None, len(ks), len(real)
    diffs = [round(b - a, 4) for a, b in zip(real, real[1:]) if b > a]
    try:
        step = statistics.mode(diffs)
    except statistics.StatisticsError:
        step = min(diffs)
    return (step or None), len(ks), len(real)


async def main():
    ev = {k: v for k, v in
          json.loads((H / "events_final.json").read_text()).items()
          if not k.startswith("_")}
    px = {}
    for fn in ("hist_big.json", "ma_px_big.json", "px_v2.json"):
        f = D / fn
        if f.exists():
            for k, v in json.loads(f.read_text()).items():
                if v:
                    px.setdefault(k, {}).update(
                        dict(v) if isinstance(v, list) else v)
    conv = json.loads((D / "strike_conv.json").read_text())
    s = await fdj.get_session()
    rows, learned, failed = [], {}, []

    for sym in TARGETS:
        if sym not in ev:
            failed.append(f"{sym}(not an event)")
            continue
        ser = {date.fromisoformat(k): v for k, v in px.get(sym, {}).items()}
        anchor0 = date.fromisoformat(ev[sym]["date"])
        ks0 = sorted(k for k in ser if k <= anchor0)
        if not ks0:
            failed.append(f"{sym}(no spot)")
            continue
        spot0 = ser[ks0[-1]]
        step, n_probe, n_real = await learn_step(s, sym, anchor0, spot0)
        if not step:
            failed.append(f"{sym}(probe found {n_real} strikes)")
            print(f"  {sym:<7}probe {n_probe} syms -> {n_real} real, no step",
                  flush=True)
            continue
        learned[sym] = step
        n0 = len(rows)
        for window, anchor in (("pre", anchor0),
                               ("ctrl", anchor0 - timedelta(days=CTRL_LAG))):
            kw = sorted(k for k in ser if k <= anchor)
            if not kw:
                continue
            spot = ser[kw[-1]]
            pairs = [(f".{sym}{e:%y%m%d}C{k:g}", e, k)
                     for e in monthlies_after(anchor, 6)
                     for k in grid(spot, COLL_LO, COLL_HI, step)]
            data = await candles(s, [p[0] for p in pairs],
                                 anchor - timedelta(days=DAYS))
            meta = {p[0]: (p[1], p[2]) for p in pairs}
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
                    sp = ser.get(d) or spot
                    rows.append({
                        "sym": sym, "event_date": ev[sym]["date"],
                        "window": window, "contract": con,
                        "expiry": exp.isoformat(), "strike": strike,
                        "date": d.isoformat(), "sessions_before": rank[d],
                        "close": close, "volume": vol, "open_interest": oi,
                        "spot": round(sp, 4),
                        "moneyness": round(strike / sp, 4) if sp else "",
                        "dte": (exp - d).days})
        print(f"  {sym:<7}step {step:<5g} probe {n_real}/{n_probe} real   "
              f"rows {len(rows)-n0:>6}   total {len(rows):>7,}", flush=True)

    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    syms = {r["sym"] for r in rows}
    both = {r["sym"] for r in rows if r["window"] == "pre"} & \
           {r["sym"] for r in rows if r["window"] == "ctrl"}
    print(f"\n  wrote {len(rows):,} rows to {OUT.name}")
    print(f"  {len(syms)} names, {len(both)} with BOTH windows: {' '.join(sorted(both))}")
    for k, v in learned.items():
        c = conv.get(k)
        if c is None or (isinstance(c, dict) and not c.get("step")):
            conv[k] = v
    (D / "strike_conv.json").write_text(json.dumps(conv, indent=0))
    print(f"  learned steps merged into strike_conv.json")
    if failed:
        print(f"  failed: {' '.join(failed)}")


if __name__ == "__main__":
    asyncio.run(main())
