"""Collect BOTH WINGS with SIGNED volume for the AMBUSH 2x2.

The daily candle carries bid_volume (seller-initiated) and ask_volume
(buyer-initiated), plus imp_volatility and vwap - verified populated back to at
least 2024-02. Every earlier panel in this project stored only
close/volume/open_interest and discarded them, which is why no existing data
can answer whether puts were BOUGHT or SOLD.

That distinction is the whole point: a volatility buyer, a hedger and an
informed short all light up put strikes. Only the informed short is lifting
offers on one wing while the other wing stays quiet or gets sold. GOOG proves
the need - its pre-crash put ladder was at the 99th percentile on breadth but
net SOLD (-5% imbalance, -13% on the eve), whereas INTC was net BOUGHT (+10%).

Geometry as established: every Friday expiry to 45 DTE, 45 calendar days back,
spot = last close STRICTLY BEFORE the anchor (using the anchor-date price
centres the grid on a price that already contains the gap - that bug produced a
spurious AUC of 0.854 on 2026-10-25). Puts 0.60-1.05 of spot, calls 0.95-1.40,
so each wing covers a comparable distance out of the money.

Incremental and resumable. Writes panel_signed.csv.

Usage:  python3.12 study/spoor/collect_signed.py [draw.json] [out.csv]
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
DRAW = H / (sys.argv[1] if len(sys.argv) > 1 else "signed_draw.json")
OUT = H / (sys.argv[2] if len(sys.argv) > 2 else "panel_signed.csv")
MAX_DTE, DAYS = 45, 45
P_LO, P_HI = 0.60, 1.05
C_LO, C_HI = 0.95, 1.40
CHUNK, TIMEOUT, BUDGET = 100, 1.5, 40.0
FIELDS = ["grp", "sym", "anchor", "gap", "side", "contract", "expiry", "strike",
          "date", "sessions_before", "close", "vwap", "volume", "bid_volume",
          "ask_volume", "open_interest", "iv", "spot", "moneyness", "dte"]


def fridays(d, n=MAX_DTE):
    out, x = [], d + timedelta(days=1)
    while (x - d).days <= n:
        if x.weekday() == 4:
            out.append(x)
        x += timedelta(days=1)
    return out


async def candles(session, syms, start):
    got, tod, errs = defaultdict(list), date.today(), 0
    for i in range(0, len(syms), CHUNK):
        t0 = time.time()
        try:
            async with DXLinkStreamer(session) as st:
                await st.subscribe_candle(
                    syms[i:i + CHUNK], "1d",
                    start_time=datetime.combine(start, datetime.min.time(),
                                                tzinfo=timezone.utc))
                it = st.listen(Candle).__aiter__()
                try:
                    while time.time() - t0 < BUDGET:
                        c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                        if c.volume is None or c.close is None:   # PHANTOM GUARD
                            continue
                        d = datetime.fromtimestamp(c.time / 1000,
                                                   tz=timezone.utc).date()
                        if d >= tod:
                            continue
                        got[c.event_symbol.split("{")[0]].append(
                            (d, float(c.close), float(c.volume),
                             float(c.bid_volume or 0), float(c.ask_volume or 0),
                             float(c.open_interest or 0),
                             float(c.imp_volatility or 0),
                             float(c.vwap or 0)))
                except Exception:
                    pass
        except Exception:
            errs += 1
    return got, errs


async def main():
    draw = json.loads(DRAW.read_text())
    conv = json.loads((D / "strike_conv.json").read_text())
    eq = json.loads((D / "equity_daily.json").read_text())

    def step(s):
        c = conv.get(s)
        v = c.get("step") if isinstance(c, dict) else c
        return float(v) if v else None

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
                done.add((r["grp"], r["sym"], r["anchor"]))
    todo = [t for t in draw if (t["grp"], t["sym"], t["anchor"]) not in done
            and step(t["sym"]) and px.get(t["sym"])]
    print(f"  draw {len(draw)}  done {len(done)}  to collect {len(todo)}",
          flush=True)
    for g in ("AMBUSH_UP", "AMBUSH_DOWN", "CTRL"):
        print(f"    {g:<12} {sum(1 for t in todo if t['grp']==g)}", flush=True)

    s = await fdj.get_session()
    new = not OUT.exists()
    fh = OUT.open("a", newline="")
    w = csv.DictWriter(fh, fieldnames=FIELDS)
    if new:
        w.writeheader()

    tot, empty, t_start = 0, 0, time.time()
    for i, t in enumerate(todo, 1):
        sym, anchor = t["sym"], date.fromisoformat(t["anchor"])
        ser = px[sym]
        stp = step(sym)
        ks = sorted(k for k in ser if k < anchor)          # STRICTLY BEFORE
        if not ks or (anchor - ks[-1]).days > 7:
            continue
        spot = ser[ks[-1]]
        pairs = []
        for e in fridays(anchor):
            k = int(spot * P_LO / stp) * stp
            while k <= spot * P_HI:
                if k > 0:
                    pairs.append((f".{sym}{e:%y%m%d}P{round(k,2):g}", "P", e,
                                  round(k, 2)))
                k += stp
            k = int(spot * C_LO / stp) * stp
            while k <= spot * C_HI:
                if k > 0:
                    pairs.append((f".{sym}{e:%y%m%d}C{round(k,2):g}", "C", e,
                                  round(k, 2)))
                k += stp
        data, _ = await candles(s, [p[0] for p in pairs],
                                anchor - timedelta(days=DAYS))
        meta = {p[0]: (p[1], p[2], p[3]) for p in pairs}
        lo = anchor - timedelta(days=DAYS)
        sess = sorted({d for rws in data.values() for d, *_ in rws
                       if lo <= d <= anchor})
        if not sess:
            empty += 1
            continue
        idx = {d: n for n, d in enumerate(reversed(sess))}
        n = 0
        for cn, rws in data.items():
            side, e, kk = meta[cn]
            for d, c, v, bv, av, oi, iv, vw in rws:
                if not (lo <= d <= anchor):
                    continue
                sp = ser.get(d) or spot
                w.writerow(dict(grp=t["grp"], sym=sym, anchor=t["anchor"],
                                gap=t["gap"], side=side, contract=cn,
                                expiry=e.isoformat(), strike=kk,
                                date=d.isoformat(), sessions_before=idx[d],
                                close=c, vwap=vw, volume=v, bid_volume=bv,
                                ask_volume=av, open_interest=oi, iv=iv,
                                spot=sp, moneyness=round(kk / sp, 4) if sp else "",
                                dte=(e - d).days))
                n += 1
        fh.flush()
        tot += n
        if i % 20 == 0:
            el = time.time() - t_start
            eta = el / i * (len(todo) - i) / 60
            print(f"  [{i}/{len(todo)}] {t['grp']:<12} {sym:<6} {anchor}  "
                  f"{n:>5} rows  total {tot:,}  ETA {eta:.0f} min", flush=True)
    fh.close()
    print(f"\n  wrote {OUT.name}  {tot:,} rows   empty {empty}", flush=True)


asyncio.run(main())
