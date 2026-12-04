"""The put ladder, measured LIVE on names about to report.

Built 2026-10-30 after GOOG and INTC both showed the same thing: a range of
dormant far-OTM put strikes going from no volume to heavy volume in the session
before the release. GOOG's ladder returned 8.5x, INTC's 12.7x.

The question that decides whether that means anything is whether it is RARE.

CORRECTED 2026-10-30: an earlier version of this note said that cannot be
answered retrospectively because expired contracts are not served. That is
WRONG. The ~9-month retention limit applies to HOURLY candles; DAILY candles on
expired option contracts reach back years - 280 name-quarters from 2023-01 were
collected across 20 large caps. See hedge_test.py. Retrospective measurement
needs two corrections this file does not make: equity closes are split-adjusted
while option strikes are not, and splits cannot be read off an adjusted price
series. This scanner remains forward-looking because it measures LIVE chains on
names about to report, which is still the cleanest control.

WHAT IS MEASURED, per name, on each session:
    n_strikes   OTM put strikes (below MNY x spot) trading MIN_VOL+ contracts
    n_new       how many of those traded NOTHING the session before
    premium     total dollars across them
    max_voi     the highest volume/open-interest ratio among them
    ladder_voi  volume-weighted vol/OI across the ladder

EARNINGS DATE is estimated as last 8-K 2.02 + that name's own median cadence.
It is wrong by about a fortnight on any single name, and a KNOWN BUG makes it
worse: an estimate that has just passed gets advanced a full quarter. INTC was
reported as 84 days away on the evening it reported. This file does NOT advance
a recently-passed estimate - a date in the last 10 days is treated as IMMINENT,
which is the whole point here.

Writes ladder_YYYY-MM-DD.csv. Resolve later by joining the subsequent move.

Usage:  python3.12 study/spoor/ladder.py [days_ahead]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, json, pathlib, sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.instruments import get_option_chain
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(__file__).parent; D = H / "data"
MNY, MIN_VOL, CHUNK, TIMEOUT = 1.00, 100, 90, 6.0
# MNY 0.95 -> 1.00 on 2026-10-30. ANY put below spot is out of the money, and
# 0.95 was cutting the top of the ladder - exactly where the money was. GOOG's
# 315, 312 and 308 strikes sit at -2.3% to -4.6% of spot and returned 5.5x to
# 7.3x; all three were excluded. The ladder in both names spanned the WHOLE OTM
# range (INTC -2.3% to -24%, GOOG -2.3% to -17.8%), not just the far end.
AHEAD = int(sys.argv[1]) if len(sys.argv) > 1 else 4
TODAY = date.today()


def due():
    """names whose next 2.02 is estimated within AHEAD days, or just passed"""
    fil = json.loads((D / "filings.json").read_text())
    eq = json.loads((D / "equity_daily.json").read_text())
    out = []
    for s, rows in fil.items():
        ds = sorted({r[2] for r in rows if len(r) >= 3 and r[2]
                     and str(r[0]).startswith("8-K") and "2.02" in str(r[1] or "")})
        if len(ds) < 3:
            continue
        dd = [date.fromisoformat(x) for x in ds]
        g = sorted(x for x in ((dd[i+1]-dd[i]).days for i in range(len(dd)-1))
                   if 40 <= x <= 140)
        if not g:
            continue
        cad = g[len(g)//2]
        nxt = dd[-1] + timedelta(days=cad)
        # DO NOT advance a recently-passed estimate. That bug reported INTC as
        # 84 days out on the evening it reported.
        while (nxt - TODAY).days < -10:
            nxt += timedelta(days=cad)
        if not (-10 <= (nxt - TODAY).days <= AHEAD):
            continue
        px = {k: (v[0] if isinstance(v, list) else v)
              for k, v in (eq.get(s) or {}).items()
              if len(k) == 10 and (v[0] if isinstance(v, list) else v)}
        if not px:
            continue
        last = max(px)
        # the WHOLE close series, not one number: spot moves between sessions,
        # so "below spot" has to be judged against THAT session's own close.
        out.append(dict(sym=s, est=nxt.isoformat(), spot=px[last], asof=last,
                        px=px, days=(nxt - TODAY).days))
    out.sort(key=lambda r: (r["days"], -r["spot"]))
    return out


async def main():
    tgt = due()
    print(f"  {len(tgt)} names with an estimated report within {AHEAD} days "
          f"(or in the last 10)\n", flush=True)
    s = await fdj.get_session()
    rows = []
    for i, t in enumerate(tgt, 1):
        try:
            ch = await get_option_chain(s, t["sym"])
        except Exception:
            continue
        cons = []
        for e in sorted(ch)[:3]:
            for o in ch[e]:
                if str(o.option_type).upper().startswith("P") and o.streamer_symbol:
                    # subscribe to everything plausibly below spot over the
                    # window; the OTM test is applied per session below, not
                    # here, because spot moves day to day.
                    k = float(o.strike_price)
                    if k < t["spot"] * 1.10:
                        cons.append((o.streamer_symbol, k, str(e)))
        if not cons:
            continue
        start = datetime.now(timezone.utc) - timedelta(days=8)
        seen = defaultdict(dict)
        for j in range(0, len(cons), CHUNK):
            b = cons[j:j+CHUNK]; m = {c[0]: c for c in b}
            try:
                async with DXLinkStreamer(s) as st:
                    await st.subscribe_candle([c[0] for c in b], "1d", start_time=start)
                    it = st.listen(Candle).__aiter__()
                    try:
                        while True:
                            k = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                            if k.volume is None:
                                continue
                            es = k.event_symbol.split("{")[0]
                            if es not in m:
                                continue
                            dt = datetime.fromtimestamp(k.time/1000, tz=timezone.utc).date().isoformat()
                            seen[dt][es] = (float(k.volume), float(k.open_interest or 0),
                                            float(k.close or 0), m[es][1], m[es][2])
                    except Exception:
                        pass
            except Exception:
                pass
        ds = sorted(seen)
        if len(ds) < 2:
            continue
        # SPOT MOVES. Judge each session's OTM set against that session's own
        # close; fall back to the nearest earlier close we hold. INTC moved
        # 3.6% between 10-28 and 10-29, which flips strikes in and out of the
        # money across the very comparison this is making.
        def spot_on(day):
            ks = [k for k in t["px"] if k <= day]
            return t["px"][max(ks)] if ks else t["spot"]
        s_cur, s_prv = spot_on(ds[-1]), spot_on(ds[-2])
        cur, prv = seen[ds[-1]], seen[ds[-2]]
        act = {e: v for e, v in cur.items()
               if v[0] >= MIN_VOL and v[2] > 0 and v[3] < s_cur * MNY}
        if not act:
            continue
        # "new" compares the SAME contracts across the two sessions, and only
        # those that were out of the money on BOTH - a strike that merely
        # crossed spot because the stock moved is not a strike that woke up.
        new = sum(1 for e, v in act.items()
                  if prv.get(e, (0,))[0] < MIN_VOL/4 and v[3] < s_prv * MNY)
        prem = sum(v[0]*v[2]*100 for v in act.values())
        vois = [(v[0]/max(v[1], 1.0), v[0]) for v in act.values()]
        mx = max(r for r, _ in vois)
        lv = sum(r*w for r, w in vois)/sum(w for _, w in vois)
        rows.append(dict(scan=ds[-1], sym=t["sym"], est_earnings=t["est"],
                         days_to=t["days"], spot=round(s_cur, 2),
                         spot_prev=round(s_prv, 2),
                         mny_min=round(min(v[3] for v in act.values())/s_cur, 3),
                         n_strikes=len(act), n_new=new, premium=round(prem),
                         max_voi=round(mx, 1), ladder_voi=round(lv, 2),
                         prev_session=ds[-2]))
        if i % 15 == 0:
            print(f"    [{i}/{len(tgt)}] {len(rows)} measured", flush=True)
    if not rows:
        print("  nothing measured"); return
    rows.sort(key=lambda r: -r["ladder_voi"])
    out = H / f"ladder_{TODAY.isoformat()}.csv"
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print(f"\n  wrote {out.name}: {len(rows)} names")


if __name__ == "__main__":
    asyncio.run(main())
