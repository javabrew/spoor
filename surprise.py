"""Find the SURPRISES: earnings gaps the options did not price at all.

The user: "IDEALLY we need to find stocks with low or reasonable IV which still
gap 10%+ after announcement. That is the Spoor's job - find the informed
contribution when very few have an idea of what's to come." Then: "1) find such
low IV and big gap historically 2) find a pattern - we cannot test it
mechanically when we don't know what the pattern is."

So this builds the case list only. No scoring, no hypothesis. The pattern gets
LOOKED at afterwards, by eye, which is what tape.py exists for.

WHY LOW IV IS THE RIGHT HUNTING GROUND, measured 2026-11-01:
  P(move >=10%)  given IV < 0.40 is 1.4%, given IV >= 0.75 it is 65%.
  So the market is usually RIGHT. The cases where it was wrong are the ones
  where few people knew - thin pre-event tape, no crowd to hide inside, and a
  cheap option. Correct-leg payoff below 0.55 IV was +230% against +201% above
  0.75.

RANKING IS BY SURPRISE, NOT BY IV. Raw IV confounds the stock's own
volatility with the event's. What matters is how far the move exceeded what the
options priced:

    implied_move = IV x sqrt(DTE / 365)          the expiry's own expectation
    SURPRISE     = |gap| / implied_move          3.0 means 3x what was priced

DAILY option candles reach back years, so IV is measurable far beyond the
3-month 5-minute horizon. The tape to LOOK at is the limit, not the IV reading.

Writes surprise.csv, ranked. Usage: python3.12 study/spoor/surprise.py [gap_pct]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, json, math, pathlib, statistics as st, sys, time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
ET = ZoneInfo("America/New_York")
GAP = float(sys.argv[1]) if len(sys.argv) > 1 else 10.0
LO, HI, EXCL = "2026-01-20", "2026-10-30", "2026-10-27"
PX_MIN = 15.0
CHUNK, TIMEOUT, BUDGET = 100, 1.5, 12.0


def step_for(s):
    return 0.5 if s < 25 else 1.0 if s < 100 else 2.5 if s < 250 else 5.0 if s < 600 else 10.0


def fridays(d, n=4):
    out, x = [], d + timedelta(days=1)
    while len(out) < n:
        if x.weekday() == 4:
            out.append(x)
        x += timedelta(days=1)
    return out


def monthlies(d, n=2):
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


def candidates():
    cal = json.loads((H / "data" / "earn_cal.json").read_text())
    px = json.loads((H / "broad_daily.json").read_text())
    sess = sorted({d for v in px.values() for d in v})
    idx = {d: i for i, d in enumerate(sess)}
    out = []
    for sym, v in cal.items():
        if not isinstance(v, dict) or not v.get("ev") or sym not in px:
            continue
        p = px[sym]
        for fdate, acc in v["ev"]:
            if not (LO <= fdate <= HI) or not acc:
                continue
            a = datetime.fromisoformat(acc.replace("Z", "+00:00")).astimezone(ET)
            ad = a.date().isoformat()
            ac = (a.hour, a.minute) >= (16, 0)
            cand = [d for d in sess if (d > ad if ac else d >= ad)]
            if not cand:
                continue
            anchor = cand[0]
            i = idx[anchor]
            if i < 6 or anchor >= EXCL or anchor not in p:
                continue
            pe = sess[i - 1]
            if pe not in p or p[pe] < PX_MIN:
                continue
            mv = (p[anchor] / p[pe] - 1) * 100
            if abs(mv) < GAP:
                continue
            out.append(dict(sym=sym, anchor=anchor, pre_end=pe,
                            spot=round(p[pe], 2), gap=round(mv, 2),
                            ivdays=[sess[j] for j in range(i - 6, i)]))
    # one case per company: the biggest move
    best = {}
    for r in out:
        k = r["sym"]
        if k not in best or abs(r["gap"]) > abs(best[k]["gap"]):
            best[k] = r
    return sorted(best.values(), key=lambda r: r["anchor"])


async def pull(s, syms, start):
    got, errs = defaultdict(list), 0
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
        except Exception as e:
            errs += 1
    return got, errs


async def main():
    cs = candidates()
    print(f"  {len(cs)} earnings movers >={GAP:.0f}% at >=${PX_MIN:.0f}, "
          f"{LO}..{EXCL}, one per company", flush=True)
    s = await fdj.get_session()
    rows, t0 = [], time.time()
    for n, c in enumerate(cs, 1):
        anchor = date.fromisoformat(c["anchor"])
        # HALF the normal increment. The step_for() grid missed 332 of 695
        # cases because a name's real strikes did not sit on it - same class of
        # error as taking only one expiry. get_option_chain cannot help here:
        # it needs a LIVE chain and these expiries are long gone. A finer grid
        # catches both the standard increment and the finer one, and symbols
        # that do not exist cost nothing but return nothing.
        spot = c["spot"]; stp = step_for(spot) / 2.0
        ks, k = [], int(spot * 0.90 / stp) * stp
        while k <= spot * 1.10:
            ks.append(round(k, 2)); k += stp
        # TWO expiries, not one. Taking only the nearest Friday reintroduced
        # the monthly-only defect: names with no weeklies returned nothing and
        # the first run priced just 18 of 75 cases. Keep the nearest Friday AND
        # the nearest third-Friday monthly, then use whichever actually traded.
        exps = sorted(set(fridays(anchor, 2)) | set(monthlies(anchor, 1)))[:2]
        syms = [f".{c['sym']}{e:%y%m%d}{sd}{kk:g}"
                for e in exps for sd in "PC" for kk in ks]
        data, _ = await pull(s, syms, anchor - timedelta(days=12))
        byexp = defaultdict(list)
        prem = defaultdict(float)      # $ of option premium per pre-event day
        oimax = 0.0
        for cn, bars in data.items():
            body = cn[1 + len(c["sym"]):]
            ex = body[:6]
            for b in bars:
                d = datetime.fromtimestamp(b.time / 1000, tz=timezone.utc).date()
                if d.isoformat() not in c["ivdays"]:
                    continue
                iv = float(b.imp_volatility)
                if 0.03 < iv < 6:
                    byexp[ex].append(iv)
                try:
                    v = float(b.volume or 0); cl = float(b.close or 0)
                    prem[d.isoformat()] += v * cl * 100
                    oimax = max(oimax, float(b.open_interest or 0))
                except (TypeError, ValueError):
                    pass
        usable = sorted(e for e in byexp if len(byexp[e]) >= 4)
        if not usable:
            continue
        ex = usable[0]
        ivs = byexp[ex]
        iv = st.median(ivs)
        exp = date(2000 + int(ex[:2]), int(ex[2:4]), int(ex[4:6]))
        dte = max((exp - date.fromisoformat(c["pre_end"])).days, 1)
        implied = iv * math.sqrt(dte / 365.0) * 100
        dp = sorted(prem.values())
        rows.append(dict(sym=c["sym"], anchor=c["anchor"], spot=spot,
                         gap=c["gap"], iv=round(iv, 3), dte=dte,
                         implied_move=round(implied, 2),
                         surprise=round(abs(c["gap"]) / implied, 2),
                         prem_per_day=round(dp[len(dp)//2]) if dp else 0,
                         oi_max=round(oimax), n_iv=len(ivs)))
        if n % 25 == 0:
            el = time.time() - t0
            print(f"    [{n}/{len(cs)}] {len(rows)} priced  "
                  f"ETA {el/n*(len(cs)-n)/60:.0f}m", flush=True)
    rows.sort(key=lambda r: -r["surprise"])
    out = H / "surprise.csv"
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(f"\n  wrote {out.name}: {len(rows)} cases with an IV reading")
    print(f"  surprise >=3x: {sum(1 for r in rows if r['surprise']>=3)}   "
          f">=2x: {sum(1 for r in rows if r['surprise']>=2)}")


asyncio.run(main())
