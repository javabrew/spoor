"""Price 2025 earnings movers for the frozen combination test.

The 2026 high-IV pool is exhausted - deeptest.csv took all 135. The
confirmation sample is calendar 2025: a different year, so no name, date or
regime is shared with training.

Prices each mover's near-money IV and option premium per day with the same
machinery surprise.py used, then keeps those at IV >= 0.75 and >=$50k/day.

Usage:  python3.12 study/spoor/combo_pick.py [n_draw]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, json, pathlib, random, statistics as st, sys, time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
ET = ZoneInfo("America/New_York")
NDRAW = int(sys.argv[1]) if len(sys.argv) > 1 else 400
# SKIP continues a previous pass instead of re-pricing the same names.
SKIP = int(sys.argv[2]) if len(sys.argv) > 2 else 0
LO, HI = "2025-02-01", "2025-12-31"
CHUNK, TIMEOUT, BUDGET = 100, 1.5, 12.0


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


def movers():
    cal = json.loads((H / "data" / "earn_cal.json").read_text())
    px = json.loads((H / "broad_daily.json").read_text())
    sess = sorted({d for v in px.values() for d in v})
    idx = {d: i for i, d in enumerate(sess)}
    byc = defaultdict(list)
    for sym, v in cal.items():
        if not isinstance(v, dict) or not v.get("ev") or sym not in px:
            continue
        p = px[sym]
        for fdate, acc in v["ev"]:
            if not (LO <= fdate <= HI) or not acc:
                continue
            a = datetime.fromisoformat(acc.replace("Z", "+00:00")).astimezone(ET)
            ad = a.date().isoformat()
            c = [d for d in sess
                 if (d > ad if (a.hour, a.minute) >= (16, 0) else d >= ad)]
            if not c:
                continue
            anchor = c[0]; i = idx[anchor]
            if i < 16 or anchor not in p:
                continue
            pe = sess[i - 1]
            if pe not in p or p[pe] < 15.0:
                continue
            mv = (p[anchor] / p[pe] - 1) * 100
            if abs(mv) < 10:
                continue
            byc[sym].append(dict(sym=sym, anchor=anchor, pre_end=pe,
                                 spot=round(p[pe], 2), gap=round(mv, 2),
                                 ivdays=[sess[j] for j in range(i - 6, i)]))
    return [max(v, key=lambda r: abs(r["gap"])) for v in byc.values()]


async def pull(s, syms, start):
    got = defaultdict(list)
    for i in range(0, len(syms), CHUNK):
        t0 = time.time()
        try:
            async with DXLinkStreamer(s) as st_:
                await st_.subscribe_candle(
                    syms[i:i + CHUNK], "1d",
                    start_time=datetime.combine(start, datetime.min.time(),
                                                tzinfo=timezone.utc))
                it = st_.listen(Candle).__aiter__()
                try:
                    while time.time() - t0 < BUDGET:
                        c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                        if c.volume is None or c.imp_volatility is None:
                            continue
                        got[c.event_symbol.split("{")[0]].append(c)
                except Exception:
                    pass
        except Exception:
            pass
    return got


async def main():
    cs = movers()
    rnd = random.Random(2025); rnd.shuffle(cs)
    cs = cs[SKIP:SKIP + NDRAW]
    print(f"  pricing {len(cs)} of the 2025 movers", flush=True)
    s = await fdj.get_session()
    rows, t0 = [], time.time()
    for n, c in enumerate(cs, 1):
        anchor = date.fromisoformat(c["anchor"])
        spot = c["spot"]; stp = step_for(spot)
        ks, k = [], int(spot * 0.90 / stp) * stp
        while k <= spot * 1.10:
            ks.append(round(k, 2)); k += stp
        exps = sorted(set(fridays(anchor)) | set(monthlies(anchor)))[:2]
        syms = [f".{c['sym']}{e:%y%m%d}{sd}{kk:g}"
                for e in exps for sd in "PC" for kk in ks]
        data = await pull(s, syms, anchor - timedelta(days=12))
        byexp = defaultdict(list); prem = defaultdict(float)
        for cn, bars in data.items():
            ex = cn[1 + len(c["sym"]):][:6]
            for b in bars:
                d = datetime.fromtimestamp(b.time / 1000, tz=timezone.utc).date().isoformat()
                if d not in c["ivdays"]:
                    continue
                iv = float(b.imp_volatility)
                if 0.03 < iv < 6:
                    byexp[ex].append(iv)
                try:
                    prem[d] += float(b.volume or 0) * float(b.close or 0) * 100
                except (TypeError, ValueError):
                    pass
        ok = sorted(e for e in byexp if len(byexp[e]) >= 4)
        if not ok:
            continue
        dp = sorted(prem.values())
        rows.append(dict(sym=c["sym"], anchor=c["anchor"], spot=spot,
                         gap=c["gap"], iv=round(st.median(byexp[ok[0]]), 3),
                         prem_per_day=round(dp[len(dp)//2]) if dp else 0))
        if n % 50 == 0:
            el = time.time() - t0
            print(f"    [{n}/{len(cs)}] {len(rows)} priced  "
                  f"ETA {el/n*(len(cs)-n)/60:.0f}m", flush=True)
    keep = [r for r in rows if r["iv"] >= 0.75 and r["prem_per_day"] >= 50000]
    out = H / "combo_cases.csv"
    new = not out.exists()
    with out.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        if new:
            w.writeheader()
        w.writerows(keep)
    dn = sum(1 for r in keep if r["gap"] < 0)
    print(f"\n  {len(rows)} priced of {len(cs)}")
    print(f"  IV>=0.75 and >=$50k/day: {len(keep)}  ({dn} down / {len(keep)-dn} up)")
    print(f"  wrote {out.name}")


asyncio.run(main())
