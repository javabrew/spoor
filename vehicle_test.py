"""VEHICLE TEST 2026-11-21: what does each structure earn on the 60 working-set cases?

Entry: close of the session before the anchor (T-1). Exit: close of the anchor session.
Expiry: 2026-11-20 monthly for every case (3-5 weeks after the anchor, Ferdinand-like).
  ATM call       strike nearest spot
  ITM vertical   long nearest 0.94*spot, short nearest 1.02*spot (Ferdinand anchor 120/130 @128)
  stock
Options BOUGHT AT THE ASK, SOLD AT THE BID (dxFeed daily bid/ask candle closes,
price= injected through the INTERVAL argument - see dxfeed-bidask-candles).
Step 1 (this file, --fetch): probe a strike grid and save bid/ask closes to vehicle_quotes.csv
Step 2 (--score): price structures and compare fires vs non-fires.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, sys, time, csv, pathlib
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import numpy as np, pandas as pd
H = pathlib.Path(SPOOR_HOME)
EXP = "2026-11-20"; YYMMDD = "261120"

t = pd.read_csv(H / "WS_trades.csv")
spot = pd.read_csv(H / "WS_spot_1min.csv")
spot["d"] = spot.minute_utc.str[:10]
cases = t.groupby(["sym", "anchor"]).agg(entry=("date", "max")).reset_index()   # last pre-anchor trade date = T-1
last = spot.sort_values("minute_utc").groupby(["sym", "anchor", "d"]).close.last()
cases["s0"] = [last.get((r.sym, r.anchor, r.entry), np.nan) for r in cases.itertuples()]
cases["s1"] = [last.get((r.sym, r.anchor, r.anchor), np.nan) for r in cases.itertuples()]

def grid(s):
    step = 1.0 if s < 50 else 2.5 if s < 200 else 5.0
    lo, hi = s * 0.86, s * 1.08
    k = np.arange(np.floor(lo / step) * step, hi + step, step)
    extra = np.arange(np.floor(lo / 5) * 5, hi + 5, 5.0)
    return sorted(set(np.round(np.concatenate([k, extra]), 2)))
def osym(sym, k):
    ks = ("%g" % k)
    return f".{sym}{YYMMDD}C{ks}"

if "--fetch" in sys.argv:
    sys.path.insert(0, FERDINAND_HOME)
    import ferdinand_journal as fdj
    from tastytrade.dxfeed import Candle
    from tastytrade.streamer import DXLinkStreamer
    want = {}
    for r in cases.itertuples():
        if np.isnan(r.s0): continue
        for k in grid(r.s0): want[osym(r.sym, k)] = (r.sym, r.anchor, k)
    print("symbols to probe:", len(want), flush=True)
    async def pull(sess, syms, iv):
        out = defaultdict(dict); t0 = time.time()
        async with DXLinkStreamer(sess) as st:
            await st.subscribe_candle(syms, iv, start_time=datetime(2026, 10, 1, tzinfo=timezone.utc))
            it = st.listen(Candle).__aiter__()
            try:
                while time.time() - t0 < 40:
                    c = await asyncio.wait_for(it.__anext__(), timeout=8.0)
                    if c.close is None: continue
                    d = datetime.fromtimestamp(c.time / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
                    out[c.event_symbol.split("{")[0]][d] = float(c.close)
            except Exception:
                pass
        return out
    async def main():
        sess = await fdj.get_session()
        syms = list(want); res = {"bid": {}, "ask": {}}
        for i in range(0, len(syms), 40):
            for side in ("bid", "ask"):
                res[side].update(await pull(sess, syms[i:i+40], f"1d,price={side}"))
            print(f"  {min(i+40, len(syms))}/{len(syms)}  have bid for {len(res['bid'])}", flush=True)
        with open(H / "vehicle_quotes.csv", "w", newline="") as fh:
            w = csv.writer(fh); w.writerow(["sym", "anchor", "strike", "date", "bid", "ask"])
            for s, (sym, anc, k) in want.items():
                for d in sorted(set(res["bid"].get(s, {})) | set(res["ask"].get(s, {}))):
                    w.writerow([sym, anc, k, d, res["bid"].get(s, {}).get(d, ""), res["ask"].get(s, {}).get(d, "")])
    asyncio.run(main())

if "--score" in sys.argv:
    q = pd.read_csv(H / "vehicle_quotes.csv")
    q = q[(q.bid > 0) & (q.ask >= q.bid)]
    Q = {(r.sym, r.anchor, r.strike, r.date): (r.bid, r.ask) for r in q.itertuples()}
    sys.argv.append("_")
    import importlib.util
    spec = importlib.util.spec_from_file_location("ds", H / "dormant_sum.py")
    src = open(H / "dormant_sum.py").read().split("t = pd.read_csv")[0]
    ns = {}; exec(src, ns)
    f = ns["fires"](t.drop(columns=["gap", "segment"]), pd.read_csv(H / "WS_oi.csv"))
    seg = t.groupby(["sym", "anchor"])[["gap", "segment"]].first()
    rows = []
    for r in cases.itertuples():
        if np.isnan(r.s0) or np.isnan(r.s1): continue
        ks = sorted({k for (s, a, k, d) in Q if s == r.sym and a == r.anchor
                     and (s, a, k, r.entry) in Q and (s, a, k, r.anchor) in Q})
        if len(ks) < 3: continue
        near = lambda x: min(ks, key=lambda k: abs(k - x))
        katm, kl, kh = near(r.s0), near(0.94 * r.s0), near(1.02 * r.s0)
        if kh <= kl: continue
        g = lambda k, d: Q[(r.sym, r.anchor, k, d)]
        mid = lambda k, d: sum(g(k, d)) / 2
        o = {"sym": r.sym, "anchor": r.anchor, "stock": r.s1 / r.s0 - 1,
             "fire": (r.sym, r.anchor) in f.index, "segment": seg.loc[(r.sym, r.anchor), "segment"],
             "width": kh - kl, "debit_mid": mid(kl, r.entry) - mid(kh, r.entry)}
        o["call_mid"] = mid(katm, r.anchor) / mid(katm, r.entry) - 1
        o["call_x"] = g(katm, r.anchor)[0] / g(katm, r.entry)[1] - 1
        o["vert_mid"] = (mid(kl, r.anchor) - mid(kh, r.anchor)) / o["debit_mid"] - 1
        cost = g(kl, r.entry)[1] - g(kh, r.entry)[0]
        o["vert_x"] = (g(kl, r.anchor)[0] - g(kh, r.anchor)[1]) / cost - 1 if cost > 0 else np.nan
        o["debit_pct_width"] = o["debit_mid"] / o["width"]
        rows.append(o)
    d = pd.DataFrame(rows)
    d.to_csv(H / "vehicle_results.csv", index=False)
    cols = ["stock", "call_mid", "call_x", "vert_mid", "vert_x"]
    pct = lambda x: (100 * x).round(1)
    print(f"priced {len(d)} of 60 cases; vertical debit = {d.debit_pct_width.median():.0%} of width (median)\n")
    print("MEAN return per trade, % (mid = mid-to-mid, x = buy ask / sell bid at the close):")
    print(pct(d.groupby("fire")[cols].mean()).rename(index={True: "fires", False: "non-fires"}).to_string())
    print("\nby outcome band (all priced cases), mean %:")
    print(pct(d.groupby("segment")[cols].mean()).reindex(["UP10","UP_SOME","FLAT","DN_SOME","DOWN10"]).to_string())
    print("\nmedian %, all cases:"); print(pct(d[cols].median()).to_string())
    print("\nfires, each:"); print(d[d.fire][["sym","segment"] + cols].assign(**{c: pct(d[d.fire][c]) for c in cols}).to_string(index=False))
