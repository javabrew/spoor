"""The name's OWN prior quarters - separating a hedging programme from information.

The user: "we need a way to separate protective put buying from speculative
statistically."

The strongest available separator, and the only one that needs neither trade
side nor order structure: RECURRENCE. A protective programme repeats. If a
name's holders hedge into earnings, the same pre-event put buying appears in
Q1, Q2 and Q3. Information happens once. So the question is not "is there put
buying" - there always is - but "is there put buying THIS NAME DOES NOT
NORMALLY SHOW".

That makes the baseline the name's own previous reports rather than a control
group, which also sidesteps the thin-name problem: a quiet mid-cap has no
stable cross-sectional peer, but it does have its own last four quarters, and
every one of them is an earnings run-up, so the comparison is like for like.

For each case and control, this pulls the SAME pre-event window around that
name's previous PRIORN reports and stores it with a quarter index. 0 is the
event being studied, -1 the quarter before, and so on. The features then get
computed per quarter and compared within the name.

Writes priorq.csv.  Usage: python3.12 study/spoor/priorq.py [prior_n]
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
from zoneinfo import ZoneInfo

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
ET = ZoneInfo("America/New_York")
PRIORN = int(sys.argv[1]) if len(sys.argv) > 1 else 3
CHUNK, TIMEOUT, BUDGET = 100, 1.5, 15.0
NSESS = 11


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


def targets():
    cal = json.loads((H / "data" / "earn_cal.json").read_text())
    px = json.loads((H / "broad_daily.json").read_text())
    sess = sorted({d for v in px.values() for d in v})
    idx = {d: i for i, d in enumerate(sess)}
    want = []
    for f, tag in (("cand25.csv", "CASE"), ("ctrl_cases.csv", "CTRL")):
        p = H / f
        if not p.exists():
            continue
        seen = set()
        for r in csv.DictReader(open(p)):
            k = (r["sym"], r["anchor"])
            if k in seen:
                continue
            seen.add(k)
            want.append((r["sym"], r["anchor"], tag))
    out = []
    for sym, anchor, tag in want:
        v = cal.get(sym)
        if not isinstance(v, dict):
            continue
        p = px.get(sym) or {}
        dates = sorted({d for d, _ in v.get("ev", [])})
        prior = [d for d in dates if d < anchor][-PRIORN:]
        for q, fdate in enumerate(prior, start=-len(prior)):
            cand = [d for d in sess if d > fdate]
            if not cand:
                continue
            a = cand[0]
            i = idx.get(a)
            if i is None or i < NSESS + 1:
                continue
            pe = sess[i - 1]
            if pe not in p or p[pe] <= 0:
                continue
            out.append(dict(sym=sym, event_anchor=anchor, tag=tag, q=q,
                            anchor=a, pre_end=pe, spot=round(p[pe], 2),
                            span=[sess[j] for j in range(i - NSESS, i)]))
    return out


async def pull(s, syms, start):
    got = defaultdict(list)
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
            pass
    return got


async def main():
    tg = targets()
    print(f"  {len(tg)} prior-quarter windows to pull "
          f"({len({t['sym'] for t in tg})} names, up to {PRIORN} quarters each)",
          flush=True)
    s = await fdj.get_session()
    fh = (H / "priorq.csv").open("w", newline="")
    w = csv.DictWriter(fh, fieldnames=[
        "sym", "event_anchor", "tag", "q", "anchor", "pre_end", "spot",
        "expiry", "side", "strike", "date", "close", "volume",
        "open_interest", "iv"])
    w.writeheader()
    tot, t0 = 0, time.time()
    for n, c in enumerate(tg, 1):
        anchor = date.fromisoformat(c["anchor"])
        spot = c["spot"]; stp = step_for(spot)
        ks, k = [], int(spot * 0.75 / stp) * stp
        while k <= spot * 1.25:
            ks.append(round(k, 2)); k += stp
        exps = sorted(set(fridays(anchor)) | set(monthlies(anchor)))[:2]
        syms = [f".{c['sym']}{e:%y%m%d}{sd}{kk:g}"
                for e in exps for sd in "PC" for kk in ks]
        data = await pull(s, syms, date.fromisoformat(c["span"][0]) - timedelta(days=4))
        span = set(c["span"])
        rows = 0
        for cn, bars in data.items():
            body = cn[1 + len(c["sym"]):]
            ex, sd, kk = body[:6], body[6], float(body[7:])
            for b in bars:
                d = datetime.fromtimestamp(b.time / 1000, tz=timezone.utc).date().isoformat()
                if d not in span:
                    continue
                w.writerow(dict(sym=c["sym"], event_anchor=c["event_anchor"],
                                tag=c["tag"], q=c["q"], anchor=c["anchor"],
                                pre_end=c["pre_end"], spot=spot, expiry=ex,
                                side=sd, strike=kk, date=d, close=b.close,
                                volume=b.volume,
                                open_interest=b.open_interest or 0,
                                iv=b.imp_volatility or ""))
                rows += 1
        fh.flush(); tot += rows
        if n % 20 == 0:
            el = time.time() - t0
            print(f"    [{n}/{len(tg)}] {tot:,} rows  "
                  f"ETA {el/n*(len(tg)-n)/60:.0f}m", flush=True)
    fh.close()
    print(f"\n  wrote priorq.csv: {tot:,} contract-days", flush=True)


asyncio.run(main())
