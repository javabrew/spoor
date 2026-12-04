"""Per-contract daily detail for the mid-band surprise candidates.

The user proposed five metrics and asked for a directional filter built from
them. None are computable from surprise.csv, which stored only aggregates
(iv, prem_per_day, oi_max). They need per-contract daily rows.

  OI STICKY RATIO   dOI / volume        opened and HELD, not churned
  OI VELOCITY       rate of OI build    a deadline forces a shape
  LOW VOL/OI        volume vs standing  quiet accumulation, not a loud burst
  IV DRIFT          IV path             absorbed quietly, or maker defending
  DEEP OTM SHARE    puts vs calls       nobody SELLS a 20% OTM put for pennies

STRIKES GO TO +/-30%, not the +/-10% surprise.py used - the deep-OTM band is
the whole point of the first metric and the old pull could not see it.

15 pre-event sessions, so velocity and drift have a path to measure rather than
two endpoints. Two expiries (nearest Friday + nearest monthly), because taking
one missed every monthly-only name.

Writes cand43.csv: one row per contract per session.
Usage: python3.12 study/spoor/cand43.py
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
OUT = H / "ctrl_detail.csv"
CHUNK, TIMEOUT, BUDGET = 100, 1.5, 20.0
NSESS = 15


def step_for(s):
    return 0.5 if s < 25 else 1.0 if s < 100 else 2.5 if s < 250 else 5.0 if s < 600 else 10.0


def fridays(d, n=2):
    out, x = [], d + timedelta(days=1)
    while len(out) < n:
        if x.weekday() == 4:
            out.append(x)
        x += timedelta(days=1)
    return out


def monthlies(d, n=1):
    out, y, m = [], d.year, d.month
    while len(out) < n:
        x = date(y, m, 1)
        x += timedelta(days=(4 - x.weekday()) % 7 + 14)
        if x > d:
            out.append(x)
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return out


def picks():
    """the matched controls. ctrl_cases.csv has no `surprise` column - an
    earlier sed-patched version of this file assumed it did and died."""
    px = json.loads((H / "broad_daily.json").read_text())
    sess = sorted({d for v in px.values() for d in v})
    idx = {d: i for i, d in enumerate(sess)}
    out, seen = [], set()
    for r in csv.DictReader(open(H / "ctrl_cases.csv")):
        if r["sym"] == "sym":            # appended runs repeat the header
            continue
        k = (r["sym"], r["anchor"])
        if k in seen:
            continue
        seen.add(k)
        i = idx.get(r["anchor"])
        if i is None or i < NSESS:
            continue
        out.append(dict(sym=r["sym"], anchor=r["anchor"], gap=float(r["gap"]),
                        iv=float(r["iv"]), surprise=0.0,
                        spot=float(r["spot"]), pre_end=sess[i - 1],
                        span=[sess[j] for j in range(i - NSESS, i)]))
    return out


async def pull(s, syms, start):
    got, errs = defaultdict(list), 0
    for i in range(0, len(syms), CHUNK):
        t0 = time.time()
        try:
            async with DXLinkStreamer(s) as st:
                await st.subscribe_candle(
                    syms[i:i + CHUNK], "1d",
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
        except Exception:
            errs += 1
    return got, errs


async def main():
    cs = picks()
    print(f"  {len(cs)} CONTROLS: same universe, |gap| < 5%",
          flush=True)
    s = await fdj.get_session()
    fh = OUT.open("w", newline="")
    w = csv.DictWriter(fh, fieldnames=[
        "sym", "anchor", "gap", "iv_case", "surprise", "spot", "pre_end",
        "expiry", "side", "strike", "date", "close", "volume",
        "open_interest", "iv"])
    w.writeheader()
    tot, t0 = 0, time.time()
    for n, c in enumerate(cs, 1):
        anchor = date.fromisoformat(c["anchor"])
        spot = c["spot"]; stp = step_for(spot)
        ks, k = [], int(spot * 0.70 / stp) * stp
        while k <= spot * 1.30:
            ks.append(round(k, 2)); k += stp
        exps = sorted(set(fridays(anchor)) | set(monthlies(anchor)))
        syms = [f".{c['sym']}{e:%y%m%d}{sd}{kk:g}"
                for e in exps for sd in "PC" for kk in ks]
        start = date.fromisoformat(c["span"][0]) - timedelta(days=4)
        data, _ = await pull(s, syms, start)
        rows = 0
        span = set(c["span"]) | {c["pre_end"], c["anchor"]}
        for cn, bars in data.items():
            body = cn[1 + len(c["sym"]):]
            ex, sd, kk = body[:6], body[6], float(body[7:])
            for b in bars:
                d = datetime.fromtimestamp(b.time / 1000, tz=timezone.utc).date().isoformat()
                if d not in span:
                    continue
                w.writerow(dict(sym=c["sym"], anchor=c["anchor"], gap=c["gap"],
                                iv_case=c["iv"], surprise=c["surprise"],
                                spot=spot, pre_end=c["pre_end"], expiry=ex,
                                side=sd, strike=kk, date=d, close=b.close,
                                volume=b.volume,
                                open_interest=b.open_interest or 0,
                                iv=b.imp_volatility or ""))
                rows += 1
        fh.flush(); tot += rows
        el = time.time() - t0
        print(f"  [{n}/{len(cs)}] {c['sym']:<6}{c['anchor']} {c['gap']:>+6.1f}% "
              f"{len(syms):>4} syms {rows:>5} rows  tot {tot:,}  "
              f"ETA {el/n*(len(cs)-n)/60:.0f}m", flush=True)
    fh.close()
    print(f"\n  wrote {OUT.name}: {tot:,} contract-days", flush=True)


asyncio.run(main())
