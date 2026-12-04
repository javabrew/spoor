"""SCHEDULED + GAPPED panel, BOTH HALVES, EVERY FIELD. Collect once.

The user, 2026-11-03: "Don't have me to collect this again" / "Why dont you
just keep ALL fields for god sake."

So: every attribute the DXFeed Candle event carries, taken from
Candle.model_fields at runtime so nothing can be dropped by judgement - if the
feed gains a field we store it. Previous panels kept close/volume/open_interest
and discarded bid_volume/ask_volume, which is the single reason no existing data
can answer whether a position was BOUGHT or WRITTEN. Three other fields were
being dropped too; `count` is the important one, because volume/count is the
average clip size and that is a DIRECT one-actor measure - the thing we lacked
when the build-share concentration clause turned out inert at 86%.

ONE PASS, BOTH HALVES. anchor-60d .. anchor+25d in a single subscription per
contract. Pull time is dominated by subscription setup, not bars, so a wider
span costs very little over the pre-event-only pull and removes any need for a
second post-event collection. The post half is what the labelling devices need.

GEOMETRY as established: every Friday expiry to 60 DTE (60 not 45, so contracts
survive the post-event window), puts 0.60-1.05 of spot, calls 0.95-1.40, and
spot = last close STRICTLY BEFORE the anchor (using the anchor's own price
centres the grid on a price that already contains the gap - that bug produced a
spurious AUC of 0.854).

Incremental and resumable: re-running skips cases already in the output.

Usage:  python3.12 study/spoor/collect_sched.py [draw.json] [out.csv]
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
D = H / "data"
DRAW = H / (sys.argv[1] if len(sys.argv) > 1 else "sched_draw.json")
OUT = H / (sys.argv[2] if len(sys.argv) > 2 else "panel_sched.csv")
MAX_DTE = 60
BACK, FWD = 60, 25            # calendar days before / after the anchor
P_LO, P_HI = 0.60, 1.05
C_LO, C_HI = 0.95, 1.40
CHUNK, TIMEOUT, BUDGET = 100, 1.5, 55.0

CANDLE_FIELDS = [f for f in Candle.model_fields if f != "event_symbol"]
CASE_FIELDS = ["grp", "sym", "anchor", "gap", "side", "contract", "expiry",
               "strike", "date", "sessions_before", "half", "spot",
               "moneyness", "dte"]
FIELDS = CASE_FIELDS + CANDLE_FIELDS


def fridays(d, n=MAX_DTE):
    out, x = [], d + timedelta(days=1)
    while (x - d).days <= n:
        if x.weekday() == 4:
            out.append(x)
        x += timedelta(days=1)
    return out


async def _chunk(session, part, start, got):
    """One chunk. The caller wraps this in a HARD timeout: the streamer can
    hang on connection setup or inside subscribe_candle, and the listen-loop
    budget guards neither. A stall there cost ~4 hours of wall clock on
    2026-11-03 with the process alive and writing nothing."""
    t0 = time.time()
    async with DXLinkStreamer(session) as st:
        await st.subscribe_candle(
            part, "1d",
            start_time=datetime.combine(start, datetime.min.time(),
                                        tzinfo=timezone.utc))
        it = st.listen(Candle).__aiter__()
        try:
            while time.time() - t0 < BUDGET:
                c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                d = datetime.fromtimestamp(c.time / 1000, tz=timezone.utc).date()
                got[c.event_symbol.split("{")[0]].append((d, c))
        except (asyncio.TimeoutError, StopAsyncIteration):
            pass


async def candles(session, syms, start):
    """Every bar for every symbol, as (date, Candle). Counts chunk failures."""
    got, errs = defaultdict(list), 0
    for i in range(0, len(syms), CHUNK):
        try:
            await asyncio.wait_for(
                _chunk(session, syms[i:i + CHUNK], start, got),
                timeout=BUDGET + 25.0)
        except Exception:
            errs += 1
    return got, errs


async def main():
    draw = json.loads(DRAW.read_text())
    conv = json.loads((D / "strike_conv.json").read_text())

    def step(sym):
        c = conv.get(sym)
        v = c.get("step") if isinstance(c, dict) else c
        try:
            return float(v) if v else None
        except (TypeError, ValueError):
            return None

    eq = json.loads((D / "equity_daily.json").read_text())
    px = {}
    for s, v in eq.items():
        d = {}
        for k, x in v.items():
            if len(k) != 10:
                continue
            c = x[0] if isinstance(x, list) else x
            if c:
                d[date.fromisoformat(k)] = float(c)
        if d:
            px[s] = d

    done = set()
    if OUT.exists():
        with OUT.open() as f:
            for r in csv.DictReader(f):
                done.add((r["sym"], r["anchor"]))
    todo = [t for t in draw if (t["sym"], t["anchor"]) not in done
            and step(t["sym"]) and px.get(t["sym"])]
    print(f"  draw {len(draw)}   already done {len(done)}   to collect {len(todo)}",
          flush=True)
    print(f"  storing {len(FIELDS)} columns: every Candle field plus case metadata",
          flush=True)
    print(f"  span anchor-{BACK}d .. anchor+{FWD}d in ONE pass\n", flush=True)

    s = await fdj.get_session()
    new = not OUT.exists()
    fh = OUT.open("a", newline="")
    w = csv.DictWriter(fh, fieldnames=FIELDS)
    if new:
        w.writeheader()

    tot = empty = cherr = 0
    t_start = time.time()
    for i, t in enumerate(todo, 1):
        sym, anchor = t["sym"], date.fromisoformat(t["anchor"])
        ser = px[sym]
        stp = step(sym)
        ks = sorted(k for k in ser if k < anchor)        # STRICTLY BEFORE
        if not ks or (anchor - ks[-1]).days > 7:
            empty += 1
            continue
        spot = ser[ks[-1]]
        pairs = []
        for e in fridays(anchor):
            k = int(spot * P_LO / stp) * stp
            while k <= spot * P_HI:
                if k > 0:
                    pairs.append((f".{sym}{e:%y%m%d}P{round(k,2):g}", "P", e, round(k, 2)))
                k += stp
            k = int(spot * C_LO / stp) * stp
            while k <= spot * C_HI:
                if k > 0:
                    pairs.append((f".{sym}{e:%y%m%d}C{round(k,2):g}", "C", e, round(k, 2)))
                k += stp
        lo, hi = anchor - timedelta(days=BACK), anchor + timedelta(days=FWD)
        data, errs = await candles(s, [p[0] for p in pairs], lo)
        cherr += errs
        meta = {p[0]: (p[1], p[2], p[3]) for p in pairs}
        pre = sorted({d for rws in data.values() for d, _c in rws if lo <= d < anchor})
        if not pre:
            empty += 1
            continue
        idx = {d: n for n, d in enumerate(reversed(pre))}
        n = 0
        for cn, rws in data.items():
            side, e, kk = meta[cn]
            for d, c in rws:
                if not (lo <= d <= hi):
                    continue
                sp = ser.get(d) or spot
                row = dict(grp=t["grp"], sym=sym, anchor=t["anchor"], gap=t["gap"],
                           side=side, contract=cn, expiry=e.isoformat(),
                           strike=kk, date=d.isoformat(),
                           sessions_before=idx.get(d, ""),
                           half="PRE" if d < anchor else ("ANCHOR" if d == anchor else "POST"),
                           spot=sp, moneyness=round(kk / sp, 4) if sp else "",
                           dte=(e - d).days)
                for f in CANDLE_FIELDS:
                    row[f] = getattr(c, f, "")
                w.writerow(row)
                n += 1
        fh.flush()
        tot += n
        if i % 10 == 0:
            el = time.time() - t_start
            print(f"  [{i}/{len(todo)}] {t['grp']:<14} {sym:<6} {anchor}  "
                  f"{n:>5} rows  total {tot:,}  "
                  f"{el/i:.1f}s/case  ETA {el/i*(len(todo)-i)/3600:.1f} h",
                  flush=True)
    fh.close()
    print(f"\n  wrote {OUT.name}  {tot:,} rows   empty {empty}   CHUNK FAILURES {cherr}",
          flush=True)


asyncio.run(main())
