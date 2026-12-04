"""Daily OI for every contract in batch 1's strike band.

Needed because dOI = OI(d+1) - OI(d) is the only way to tell an OPENING trade
from a CLOSING one, and a close carries no view about what is coming. KEYS was
the only wrong UP call in the 15-case test and it was a CLOSE.

Runs on dxFeed, a different connection from the IB tick collector, so the two
do not contend. Daily candle retention is years, so this is not time-pressured.

GUARDS, all learned the hard way:
  - volume is None or close is None  -> PHANTOM candle, discard
  - open_interest <= 0               -> MISSING, not zero. Stored as blank.
  - OI lags one session: the build from a trade on d is OI(d+1) - OI(d)
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, json, pathlib, sys, time
from collections import defaultdict
from datetime import datetime, date, timedelta, timezone
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
OUT = H / "batch1_oi.csv"
CHUNK, TIMEOUT, BUDGET = 100, 2.0, 45.0

targets = json.loads((H / "targets.json").read_text())
conv = json.loads((H / "data" / "strike_conv.json").read_text())

def step(s):
    c = conv.get(s)
    v = c.get("step") if isinstance(c, dict) else c
    try: return float(v)
    except (TypeError, ValueError): return 5.0

def band(sym, spot):
    st = step(sym) or 5.0
    lo, hi = 0.8 * spot, 1.2 * spot
    k, out = st * round(lo / st), []
    while k <= hi:
        if k > 0: out.append(round(k, 2))
        k += st
    return out

async def main():
    sess = await fdj.get_session()
    f = open(OUT, "w", newline="")
    w = csv.writer(f)
    w.writerow(["sym","anchor","contract","expiry","strike","side","date",
                "volume","open_interest","close"])
    f.flush()
    done = 0
    for t in targets:
        sym, anch, spot = t["sym"], t["anchor"], t["spot"]
        exps = sorted({e for e in t.get("expiries", [])}) if t.get("expiries") else []
        if not exps:
            # the two nearest monthlies after the anchor, matching the tick pull
            a = date.fromisoformat(anch); exps = []
            for m in (0, 1, 2):
                y, mo = a.year, a.month + m
                while mo > 12: y, mo = y + 1, mo - 12
                d = date(y, mo, 1)
                while d.weekday() != 4: d += timedelta(days=1)
                third = d + timedelta(days=14)
                if third > a: exps.append(third)
            exps = exps[:2]
        else:
            exps = [date.fromisoformat(e) for e in exps]
        syms = []
        for e in exps:
            for k in band(sym, spot):
                for sd in ("C", "P"):
                    syms.append((f".{sym}{e:%y%m%d}{sd}{k:g}", e, k, sd))
        start = date.fromisoformat(t["spans"][0]) - timedelta(days=5)
        got = defaultdict(list)
        for i in range(0, len(syms), CHUNK):
            chunk = syms[i:i + CHUNK]
            t0 = time.time()
            try:
                async with DXLinkStreamer(sess) as st:
                    await st.subscribe_candle([c[0] for c in chunk], "1d",
                        start_time=datetime.combine(start, datetime.min.time(),
                                                    tzinfo=timezone.utc))
                    it = st.listen(Candle).__aiter__()
                    try:
                        while time.time() - t0 < BUDGET:
                            c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                            if c.volume is None or c.close is None:
                                continue                      # PHANTOM GUARD
                            d = datetime.fromtimestamp(c.time/1000, tz=timezone.utc).date()
                            got[c.event_symbol.split("{")[0]].append(
                                (d, float(c.volume), c.open_interest, float(c.close)))
                    except Exception:
                        pass
            except Exception:
                pass
        n = 0
        meta = {c[0]: c for c in syms}
        for key, rows in got.items():
            m = meta.get(key)
            if not m: continue
            _, e, k, sd = m
            for d, vol, oi, cl in sorted(rows):
                oiv = float(oi) if oi is not None and float(oi) > 0 else ""
                w.writerow([sym, anch, key, e.isoformat(), k, sd, d.isoformat(),
                            vol, oiv, cl]); n += 1
        f.flush(); done += 1
        print("  %-6s %s  %d contracts queried, %d candle rows  (%d/%d cases)" % (
            sym, anch, len(syms), n, done, len(targets)), flush=True)
    print("OI COLLECTION COMPLETE -> %s" % OUT, flush=True)

asyncio.run(main())
