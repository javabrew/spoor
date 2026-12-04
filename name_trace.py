"""The outright-trace filter + week-1 vs week-2, for ANY name.

Generalises the GOOG pipeline. Collects 1-minute both-wing option data around a
gap day, applies the seven-clause filter, then compares week -1 against week -2
within the name - no external control needed, which is the point of the design.

CAUTION built in: 10 of the 16 down gaps found since 2026-10-01 land on
2026-10-30 (AMD, ARM, GOOG, INTC, MRVL, MU, NOW, ORCL, QCOM, SMCI). That is ONE
market event with ten tickers, not ten events. Names gapping on a shared day
are flagged CLUSTERED and must not be counted as independent.

Usage:  python3.12 study/spoor/name_trace.py SYM YYYY-MM-DD [step]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, pathlib, statistics as st, sys, time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
SYM = sys.argv[1]
GAP = date.fromisoformat(sys.argv[2])
IV = sys.argv[4] if len(sys.argv) > 4 else "1m"
# 1m retention is ~1 month, 5m ~3 months. Mixing resolutions would make the
# week-1/week-2 ratios incomparable across events, so every event in a
# comparison must use the SAME interval.
CHUNK, TIMEOUT, BUDGET = 40, 2.0, 90.0
MINV = 100
CLUSTER = {date(2026, 10, 30)}


def step_for(s):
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


async def pull(s, syms, start, iv="1m"):
    got = defaultdict(list)
    for i in range(0, len(syms), CHUNK):
        t0 = time.time()
        try:
            async with DXLinkStreamer(s) as st:
                await st.subscribe_candle(syms[i:i + CHUNK], iv,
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
            continue
    return got


async def main():
    s = await fdj.get_session()
    dly = await pull(s, [SYM], GAP - timedelta(days=60), "1d")
    px = {}
    for c in dly.get(SYM, []):
        if c.close and float(c.close) > 0:
            px[datetime.fromtimestamp(c.time / 1000, tz=timezone.utc).date()] = float(c.close)
    pre = [d for d in sorted(px) if d < GAP]
    if not pre:
        print("  no prior closes")
        return
    spot = px[pre[-1]]
    stp = float(sys.argv[3]) if len(sys.argv) > 3 else step_for(spot)
    gpc = (px.get(GAP, spot) / spot - 1) * 100
    flag = "  *** CLUSTERED market day - not independent ***" if GAP in CLUSTER else ""
    print(f"  {SYM}  gap day {GAP}  prior close {spot:.2f}  "
          f"gap {gpc:+.1f}%  step {stp}{flag}")

    ks, k = [], int(spot * 0.80 / stp) * stp
    while k <= spot * 1.15:
        ks.append(round(k, 2))
        k += stp
    exps = fridays(GAP)
    syms = ([f".{SYM}{e:%y%m%d}P{kk:g}" for e in exps for kk in ks if kk < spot * 1.06]
            + [f".{SYM}{e:%y%m%d}C{kk:g}" for e in exps for kk in ks if kk > spot * 0.94])
    print(f"  {len(syms)} symbols, {IV} from {GAP - timedelta(days=24)}", flush=True)
    data = await pull(s, syms, GAP - timedelta(days=24), IV)

    ET = timezone(timedelta(hours=-4))
    minute = defaultdict(list)
    oi = defaultdict(dict)
    for cn, bars in data.items():
        side = "P" if "P" in cn[len(SYM) + 7:] else "C"
        body = cn[1 + len(SYM):]
        exp = body[:6]
        kk = float(body[7:])
        for c in bars:
            dt = datetime.fromtimestamp(c.time / 1000, tz=timezone.utc).astimezone(ET)
            d = dt.date()
            if c.open_interest:
                oi[(side, exp, kk)][d] = float(c.open_interest)
            v = float(c.volume or 0)
            bv = float(c.bid_volume or 0); av = float(c.ask_volume or 0)
            if v <= 0 or not c.close or av + bv <= 0 or d >= GAP:
                continue
            minute[(dt, exp, side)].append((kk, v, (av - bv) / (av + bv), float(c.close)))

    per = defaultdict(int)
    vol = defaultdict(float)
    for (dt, exp, side), legs in minute.items():
        d = dt.date()
        sp = px.get(max([x for x in px if x < d], default=None), spot)
        for kk, v, imb, c in legs:
            if side == "P" and kk < sp:
                vol[d] += v
            if side != "P" or v < MINV or imb < 0.50 or kk >= sp:
                continue
            if [1 for k2, v2, i2, _ in legs
                if k2 != kk and i2 < -0.30 and min(v, v2) / max(v, v2) > 0.5]:
                continue
            ser = oi.get((side, exp, kk), {})
            ds = sorted(ser)
            nx = [x for x in ds if x > d]; pv = [x for x in ds if x <= d]
            if not (nx and pv) or ser[nx[0]] - ser[pv[-1]] <= 0:
                continue
            per[d] += 1

    sess = sorted(d for d in vol if vol[d] > 0)
    if len(sess) < 8:
        print(f"  only {len(sess)} sessions with put volume - not enough")
        return
    print(f"\n    {'date':<12}{'traces':>8}{'put vol':>10}{'per 10k':>9}")
    print("    " + "-" * 40)
    for d in sess:
        print(f"    {str(d):<12}{per[d]:>8}{vol[d]:>10,.0f}{per[d]/vol[d]*10000:>9.2f}")
    w1, w2 = sess[-5:], sess[-10:-5]
    def agg(w):
        n = sum(per[d] for d in w); v = sum(vol[d] for d in w)
        return n, v, (n / v * 10000 if v else 0)
    a = agg(w1); b = agg(w2)
    print(f"\n    week -1 ({w1[0]}..{w1[-1]})  traces {a[0]:>3}  "
          f"vol {a[1]:>9,.0f}  per 10k {a[2]:>6.2f}")
    print(f"    week -2 ({w2[0]}..{w2[-1]})  traces {b[0]:>3}  "
          f"vol {b[1]:>9,.0f}  per 10k {b[2]:>6.2f}")
    if b[2] > 0:
        print(f"    RATIO week-1 / week-2 = {a[2]/b[2]:.2f}x")
    else:
        print(f"    RATIO = infinite (week -2 had zero traces)")
    print(f"  RESULT {SYM} {GAP} {IV} {gpc:+.1f}% ratio="
          f"{(a[2]/b[2] if b[2]>0 else float('inf')):.3f}")


asyncio.run(main())
