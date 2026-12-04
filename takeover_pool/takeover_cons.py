"""FROZEN_takeover_calls.md - collector + one-shot score.
python3.12 takeover_calls.py --plan      build cases + symbol list, print counts (no option data)
python3.12 takeover_calls.py --collect   pull dxFeed daily option candles (resumable, appends)
python3.12 takeover_calls.py --score     the frozen score, run once
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, json, math, pathlib, sys, time
from datetime import date, datetime, timedelta, timezone
import numpy as np, pandas as pd
sys.path.insert(0, FERDINAND_HOME)

H = pathlib.Path(SPOOR_HOME)
CASES = H / "takeover_cases.csv"; SYMS = H / "takeover_syms.csv"; CANDLES = H / "takeover_candles.csv"


async def candles(symbols, start, idle=3.0, cap=40.0):
    import ferdinand_journal as fdj
    from tastytrade.dxfeed import Candle
    from tastytrade.streamer import DXLinkStreamer
    sess = await fdj.get_session(); got = []
    async with DXLinkStreamer(sess) as st:
        await st.subscribe_candle(symbols, "1d", start_time=datetime.combine(start, datetime.min.time(), tzinfo=timezone.utc))
        it = st.listen(Candle).__aiter__(); t0 = time.time()
        try:
            while time.time() - t0 < cap:
                c = await asyncio.wait_for(it.__anext__(), timeout=idle)
                if c.volume is None and c.open_interest is None and not c.close: continue
                d = datetime.fromtimestamp(c.time / 1000, tz=timezone.utc).date().isoformat()
                got.append((c.event_symbol.split("{")[0], d, c.close, c.volume, c.vwap, c.open_interest))
        except Exception:
            pass
    return got


def fridays(a, b):
    d = a + timedelta(days=(4 - a.weekday()) % 7)
    while d <= b:
        yield d; d += timedelta(days=7)


def plan():
    va = json.load(open(H / "events_verified.json")); ea = json.load(open(H / "events_all.json"))
    deals, dropped = [], []
    for s, v in va.items():
        if s == "_note": continue
        px = ea.get(s, {}).get("px")
        (deals if px else dropped).append(dict(kind="DEAL", sym=s, T=v["date"], spot=px))
    print(f"deals with px {len(deals)}, dropped (no px) {len(dropped)}: {[d['sym'] for d in dropped]}")
    # session calendar + innocent spots from dxFeed stock candles
    pool = [r for r in json.load(open(H / "ma_candidates.json"))
            if not r.get("skip") and r.get("float") and 250e6 <= r["float"] <= 10e9 and not r.get("sale_filing")
            and not r.get("sale_ever_before")]
    tick = {}
    for r in pool:
        t = (r.get("tickers") or [r.get("ticker")])[0] if (r.get("tickers") or r.get("ticker")) else None
        if t: tick[t] = r
    rows = asyncio.run(candles(["SPY"] + list(tick), date(2022, 12, 1), idle=5, cap=120))
    px = pd.DataFrame(rows, columns=["sym", "date", "close", "vol", "vwap", "oi"])
    cal = sorted(px[px.sym == "SPY"].date.unique())
    inn, nopx = [], []
    for t, r in tick.items():
        p = px[(px.sym == t) & px.close.notna()].set_index("date").close
        if p.empty: nopx.append(t); continue
        a = r["date"]; i0 = next((i for i, d in enumerate(cal) if d > a), None)
        if i0 is None: continue
        for k in (40, 120, 200):
            if i0 + k < len(cal):
                wd = cal[i0 + k]
                if wd >= "2023-01-03" and wd in p.index:
                    inn.append(dict(kind="INNOCENT", sym=t, T=cal[i0 + k + 1] if i0 + k + 1 < len(cal) else wd, spot=float(p[wd]), wend=wd))
    print(f"innocent companies {len(tick)}, no stock price {len(nopx)}, innocent windows {len(inn)}")
    for d in deals:
        i = next((i for i, x in enumerate(cal) if x >= d["T"]), None)
        d["wend"] = cal[i - 1] if i else None
    c = pd.DataFrame(deals + inn); c = c[c.wend.notna()]
    c["wstart"] = [cal[max(cal.index(w) - 4, 0)] for w in c.wend]
    c.to_csv(CASES, index=False)
    syms = set()
    for r in c.itertuples():
        w0, w1 = date.fromisoformat(r.wstart), date.fromisoformat(r.wend)
        exps = [f for f in fridays(w0, w1 + timedelta(days=60)) if (15 <= f.day <= 21) or f <= w1 + timedelta(days=21)]
        ks = set()
        for step in (1.0, 2.5, 5.0):
            k = math.ceil(r.spot * 1.08 / step) * step
            while k <= r.spot * 1.45: ks.add(round(k, 2)); k += step
        for e in exps:
            for k in ks: syms.add((r.sym, f".{r.sym}{e:%y%m%d}C{k:g}", r.wstart))
    s = pd.DataFrame(sorted(syms), columns=["sym", "symbol", "wstart"])
    s = s.groupby("symbol").agg(sym=("sym", "first"), wstart=("wstart", "min")).reset_index()
    s.to_csv(SYMS, index=False)
    print(f"cases {len(c)} ({c.kind.value_counts().to_dict()}); option symbols {len(s)} -> ~{len(s)//40} chunks")


def collect():
    s = pd.read_csv(SYMS); done = set()
    if CANDLES.exists(): done = set(pd.read_csv(CANDLES, usecols=["symbol"]).symbol.unique()) | set(
        pd.read_csv(H / "takeover_syms_empty.txt", header=None)[0]) if (H / "takeover_syms_empty.txt").exists() else set()
    s = s[~s.symbol.isin(done)]
    new = not CANDLES.exists(); fo = open(CANDLES, "a", newline=""); w = csv.writer(fo)
    if new: w.writerow(["symbol", "date", "close", "volume", "vwap", "open_interest"])
    fe = open(H / "takeover_syms_empty.txt", "a")
    s["start"] = pd.to_datetime(s.wstart) - pd.Timedelta(days=45)
    s = s.sort_values("start"); items = list(s.itertuples())
    for i in range(0, len(items), 40):
        ch = items[i:i + 40]
        try:
            rows = asyncio.run(candles([x.symbol for x in ch], min(x.start for x in ch).date()))
        except Exception as e:
            print("chunk error", e, flush=True); continue
        hit = {r[0] for r in rows}
        for r in rows: w.writerow(r)
        for x in ch:
            if x.symbol not in hit: fe.write(x.symbol + "\n")
        fo.flush(); fe.flush()
        if (i // 40) % 25 == 0: print(f"  {i + len(ch)}/{len(items)} symbols, with data so far in chunk {len(hit)}", flush=True)
    print("collect done", flush=True)


def score():
    c = pd.read_csv(CASES); k = pd.read_csv(CANDLES).drop_duplicates(["symbol", "date"])
    k["sym"] = k.symbol.str.extract(r"^\.([A-Z.]+?)\d{6}C")[0]
    k["exp"] = pd.to_datetime(k.symbol.str.extract(r"(\d{6})C")[0], format="%y%m%d")
    k["strike"] = k.symbol.str.extract(r"C([\d.]+)$")[0].astype(float)
    G = {s: g.sort_values("date") for s, g in k.groupby("symbol")}
    by_sym = {s: g.symbol.unique() for s, g in k.groupby("sym")}
    res = []
    for r in c.itertuples():
        fires = []
        for sy in by_sym.get(r.sym, []):
            g = G[sy]; e = g.exp.iloc[0]; K = g.strike.iloc[0]
            if not (1.10 <= K / r.spot <= 1.40): continue
            oi = g[g.open_interest.notna()][["date", "open_interest"]].values
            win = g[(g.date >= r.wstart) & (g.date <= r.wend) & (g.volume.fillna(0) > 0)]
            for x in win.itertuples():
                if (e - pd.Timestamp(x.date)).days > 60: continue
                if not (x.volume >= 100 and x.volume * (x.vwap or x.close or 0) * 100 >= 25000): continue
                own = [v for d, v in oi if d == x.date]; prev = [v for d, v in oi if d < x.date][-5:]
                if not own or max(own + prev) > 50: continue
                nxt = [v for d, v in oi if d > x.date]
                if nxt and nxt[0] - own[0] < 0.5 * x.volume: continue
                fires.append((sy, x.date))
        res.append(dict(kind=r.kind, sym=r.sym, T=r.T, fire=bool(fires), days=len({d for _, d in fires}),
                        contracts=";".join(sorted({s for s, _ in fires}))))
    R = pd.DataFrame(res); R.to_csv(H / "takeover_scored_conservative.csv", index=False)
    rng = np.random.default_rng(20261123)
    def rate(x): return x.fire.mean()
    D, I = R[R.kind == "DEAL"], R[R.kind == "INNOCENT"]
    tpr, fpr = rate(D), rate(I)
    bs = []
    for _ in range(5000):
        d = D.sample(len(D), replace=True, random_state=rng.integers(1e9))
        comp = I.sym.unique(); pick = rng.choice(comp, len(comp))
        i = pd.concat([I[I.sym == s] for s in pick]) if len(comp) < 400 else I.sample(len(I), replace=True)
        bs.append((rate(d), rate(i)))
    bs = np.array(bs)
    print(f"DEALS     fires {D.fire.sum()}/{len(D)} = TPR {tpr:.1%}  95% [{np.percentile(bs[:,0],2.5):.1%}, {np.percentile(bs[:,0],97.5):.1%}]")
    print(f"INNOCENT  fires {I.fire.sum()}/{len(I)} = FPR {fpr:.1%}  95% [{np.percentile(bs[:,1],2.5):.1%}, {np.percentile(bs[:,1],97.5):.1%}]")
    ratio = tpr / fpr if fpr > 0 else float("inf")
    print(f"ratio TPR/FPR = {ratio:.1f}x   PASS needs FPR <= 2% AND ratio >= 13  ->  {'PASS' if (fpr <= 0.02 and ratio >= 13) else 'FAIL'}")
    print("SECONDARY (2+ days): deals", (D.days >= 2).sum(), "/", len(D), " innocent", (I.days >= 2).sum(), "/", len(I))
    print("deal fires:", D[D.fire][["sym", "T", "contracts"]].to_string(index=False))


if __name__ == "__main__":
    {"--plan": plan, "--collect": collect, "--score": score}[sys.argv[1]]()
