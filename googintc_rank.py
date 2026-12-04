"""Were GOOG and INTC, one day before the crash, SCREAMING put buys?

Answered as a PERCENTILE against 90 real down-event windows and 79 quiet ones
(panel_down.csv), measured with identical geometry - strikes 0.60-1.10 of the
last close STRICTLY BEFORE the anchor, 3 monthlies after it, 32 days back,
MIN_VOL 100, new if the prior session traded < 25, OTM judged against each
session's own close.

Anchors are the GAP days, so session 1 is the day before:
    GOOG  reported after the close 2026-10-28, crashed 2026-10-29
    INTC  reported after the close 2026-10-29, crashed 2026-10-30

RAW STRIKE COUNTS FAVOUR BIG NAMES - GOOG's band holds ~64 strikes at a 2.5
step, a $10 small-cap ~10 at 0.5 - so normalised and scale-free measures are
reported alongside, and they are the fair ones for "was it obvious".

Usage:  python3.12 study/spoor/googintc_rank.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, json, pathlib, statistics as st, sys, time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(__file__).parent
D = H / "data"
MIN_VOL, NEW_VOL, LOOK = 100.0, 25.0, 5
LO, HI, DAYS, CHUNK, TIMEOUT, BUDGET = 0.60, 1.10, 32, 100, 1.5, 25.0
CASES = [("GOOG", "2026-10-29", 2.5), ("INTC", "2026-10-30", 1.0)]


def third_friday(y, m):
    d = date(y, m, 1)
    while d.weekday() != 4:
        d += timedelta(days=1)
    return d + timedelta(days=14)


def monthlies_after(d, n=3):
    out, y, m = [], d.year, d.month
    while len(out) < n:
        e = third_friday(y, m)
        if e > d:
            out.append(e)
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return out


async def candles(s, syms, start):
    got = defaultdict(list)
    tod = date.today()
    for i in range(0, len(syms), CHUNK):
        t0 = time.time()
        try:
            async with DXLinkStreamer(s) as stx:
                await stx.subscribe_candle(
                    syms[i:i + CHUNK], "1d",
                    start_time=datetime.combine(start, datetime.min.time(),
                                                tzinfo=timezone.utc))
                it = stx.listen(Candle).__aiter__()
                try:
                    while time.time() - t0 < BUDGET:
                        c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                        if c.volume is None or c.close is None:
                            continue
                        d = datetime.fromtimestamp(c.time / 1000,
                                                   tz=timezone.utc).date()
                        if d >= tod:
                            continue
                        got[c.event_symbol.split("{")[0]].append(
                            (d, float(c.close), float(c.volume),
                             float(c.open_interest or 0)))
                except Exception:
                    pass
        except Exception:
            continue
    return got


def score(sess, s):
    cur, prv = sess.get(s), sess.get(s + 1)
    if not cur or not prv:
        return None
    sp_c = st.median([t[3] for t in cur])
    sp_p = st.median([t[3] for t in prv])
    pv = {}
    for k, v, c, _ in prv:
        pv[k] = max(pv.get(k, 0.0), v)
    act = new = 0
    prem = 0.0
    vois = []
    for k, v, c, oi in cur:
        if k >= sp_c or v < MIN_VOL or c <= 0:
            continue
        act += 1
        prem += v * c * 100
        if oi > 0:
            vois.append(v / oi)
        if pv.get(k, 0.0) < NEW_VOL and k < sp_p:
            new += 1
    return dict(act=act, new=new, prem=prem, mvoi=max(vois, default=0.0))


def panel_scores():
    rows = list(csv.DictReader(open(H / "panel_down.csv")))
    win = defaultdict(lambda: defaultdict(list))
    univ = defaultdict(set)
    for r in rows:
        try:
            s = int(r["sessions_before"]); k = float(r["strike"])
            v = float(r["volume"] or 0); c = float(r["close"] or 0)
            sp = float(r["spot"] or 0); oi = float(r["open_interest"] or 0)
        except (TypeError, ValueError):
            continue
        if sp <= 0:
            continue
        key = (r["grp"], r["sym"], r["anchor"])
        win[key][s].append((k, v, c, sp, oi))
        if v > 0:
            univ[key].add(k)
    out = []
    for key, sess in win.items():
        ss = {s: [(k, v, c, sp, oi) for k, v, c, sp, oi in rws]
              for s, rws in sess.items()}
        best = None
        for s in range(1, LOOK + 1):
            cur, prv = ss.get(s), ss.get(s + 1)
            if not cur or not prv:
                continue
            L = score({s: [(k, v, c, sp) for k, v, c, sp, oi in cur],
                       s + 1: [(k, v, c, sp) for k, v, c, sp, oi in prv]}, s)
            # redo with oi for mvoi
            sp_c = st.median([t[3] for t in cur])
            vois = [v / oi for k, v, c, sp, oi in cur
                    if oi > 0 and v >= MIN_VOL and k < sp_c and c > 0]
            if L:
                L["mvoi"] = max(vois, default=0.0)
            if L and (best is None or L["new"] > best["new"]):
                best = L
        if best is None:
            continue
        nu = max(1, len(univ[key]))
        best.update(grp=key[0], sym=key[1], share=best["new"] / nu, nu=nu)
        out.append(best)
    return out


async def main():
    ps = panel_scores()
    P = [x for x in ps if x["grp"] == "DOWN"]
    C = [x for x in ps if x["grp"] == "CTRL"]
    print(f"  reference: {len(P)} real crash windows, {len(C)} quiet windows\n")

    s = await fdj.get_session()
    res = {}
    for sym, anc, stp in CASES:
        anchor = date.fromisoformat(anc)
        # spot series: equity_daily if present, else DXFeed
        eq = json.loads((D / "equity_daily.json").read_text()).get(sym) or {}
        ser = {}
        for k, x in eq.items():
            if len(k) != 10:
                continue
            c = x[0] if isinstance(x, list) else x
            if c:
                ser[date.fromisoformat(k)] = float(c)
        if not ser:
            g = await candles(s, [sym], anchor - timedelta(days=90))
            ser = {d: c for d, c, _v, _o in g.get(sym, [])}
        ks = sorted(k for k in ser if k < anchor)
        spot = ser[ks[-1]]
        strikes, k = [], int(spot * LO / stp) * stp
        while k <= spot * HI:
            if k > 0:
                strikes.append(round(k, 2))
            k += stp
        pairs = [(f".{sym}{e:%y%m%d}P{kk:g}", kk)
                 for e in monthlies_after(anchor) for kk in strikes]
        data = await candles(s, [p[0] for p in pairs], anchor - timedelta(days=DAYS))
        meta = dict(pairs)
        lo = anchor - timedelta(days=DAYS)
        sess_d = sorted({d for rws in data.values() for d, *_ in rws
                         if lo <= d <= anchor})
        idx = {d: n for n, d in enumerate(reversed(sess_d))}
        bys = defaultdict(list)
        univ = set()
        for cn, rws in data.items():
            for d, c, v, oi in rws:
                if not (lo <= d <= anchor):
                    continue
                sp = ser.get(d) or spot
                bys[idx[d]].append((meta[cn], v, c, sp, oi))
                if v > 0:
                    univ.add(meta[cn])
        best, at1 = None, None
        for ss in range(1, LOOK + 1):
            cur, prv = bys.get(ss), bys.get(ss + 1)
            if not cur or not prv:
                continue
            L = score({ss: [(k, v, c, sp) for k, v, c, sp, oi in cur],
                       ss + 1: [(k, v, c, sp) for k, v, c, sp, oi in prv]}, ss)
            if L:
                sp_c = st.median([t[3] for t in cur])
                L["mvoi"] = max([v / oi for k, v, c, sp, oi in cur
                                 if oi > 0 and v >= MIN_VOL and k < sp_c and c > 0],
                                default=0.0)
            if ss == 1:
                at1 = L
            if L and (best is None or L["new"] > best["new"]):
                best = L
        nu = max(1, len(univ))
        gapm = (ser.get(anchor, spot) / spot - 1) * 100 if anchor in ser else None
        res[sym] = dict(spot=spot, gap=gapm, nu=nu, best=best, at1=at1,
                        sessions=len(sess_d))
        g = f"{gapm:+.1f}%" if gapm is not None else "n/a"
        print(f"  {sym}  day before = {ks[-1]}  spot ${spot:.2f}   "
              f"gap day {anc} {g}")
        print(f"       strikes probed {len(strikes)}  with volume {nu}  "
              f"sessions {len(sess_d)}")
        for lbl, L in (("1 DAY BEFORE", at1), ("best of 5 sessions", best)):
            if not L:
                print(f"       {lbl:<20} no data")
                continue
            print(f"       {lbl:<20} new {L['new']:>3}  active {L['act']:>3}  "
                  f"prem ${L['prem']:>12,.0f}  max vol/OI {L['mvoi']:>6.1f}  "
                  f"new/traded {L['new']/nu:.2f}")
        print()

    def pct(vals, v):
        vals = sorted(vals)
        return 100.0 * sum(1 for x in vals if x < v) / len(vals)

    print("  PERCENTILE against the reference windows")
    print(f"    {'':<6}{'feature':<14}{'value':>12}"
          f"{'%ile vs CRASHES':>18}{'%ile vs QUIET':>16}")
    print("    " + "-" * 66)
    for sym in res:
        for which, lbl in (("at1", "1 day before"), ("best", "best of 5")):
            L = res[sym][which]
            if not L:
                continue
            nu = res[sym]["nu"]
            for f, name, val in (("new", "new strikes", L["new"]),
                                 ("share", "new / traded", L["new"] / nu),
                                 ("prem", "premium $", L["prem"]),
                                 ("mvoi", "max vol/OI", L["mvoi"])):
                pv = [x[f] for x in P]
                cv = [x[f] for x in C]
                sv = f"{val:,.2f}" if f in ("share", "mvoi") else f"{val:,.0f}"
                print(f"    {sym if (which=='at1' and f=='new') else '':<6}"
                      f"{name+' ('+lbl+')':<30}"[:30]
                      + f"{sv:>12}{pct(pv,val):>17.0f}%{pct(cv,val):>15.0f}%")
            print()


asyncio.run(main())
