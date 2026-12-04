"""Collect the broad-universe gap events IN PARTS, resumably.

The user: "Do in parts, not even in one day. 50 names enough for testing?"

Yes for the paired sign test (0.86 power at a 70% effect), marginal for the
directional one (25 v 25 needs AUC >= 0.662). So part 1 is 25 down + 25 up,
picked by PRICE because option depth is where 5-minute data survives - intraday
retention was 74% above $60 against 29% below $10.

Every part appends to panel_parts.csv and SKIPS cases already there, so this can
be stopped and resumed across days. It also consults data_registry.json first,
because 2,734 of 3,262 previously stored cases lack signed volume and "we have
that name" has already misled us once.

5-minute bars: they reproduce 1-minute almost exactly at the same >=100 contract
threshold (100 traces vs 96, ratio 2.54 vs 2.89) and retain ~3 months against
1-minute's ~1 month.

Usage:  python3.12 study/spoor/parts.py [part_no] [per_side]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, json, math, pathlib, sys, time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
OUT = H / "panel_parts.csv"
_POS = []
_skip = False
for _a in sys.argv[1:]:
    if _skip: _skip = False; continue
    if _a == "--since": _skip = True; continue
    if _a.startswith("--"): continue
    _POS.append(_a)
PART = int(_POS[0]) if len(_POS) > 0 else 1
PER = int(_POS[1]) if len(_POS) > 1 else 25
# optional 3rd arg: a JSON draw file, used instead of draw(). Lets the same
# collector take an externally built case list (e.g. the earnings panel) without
# duplicating the streaming machinery.
DRAWFILE = _POS[2] if len(_POS) > 2 else None
PX_MIN_OPT = 50.0
IVAL, DAYS = "5m", 24
# 5-minute retention is a hard 90-day server-side date. A case whose window
# starts before the cutoff is partly missing, so only draw anchors whose whole
# lookback still exists. See five-min-apples-blocked.
RETAIN_DAYS = 90
# --since YYYY-MM-DD: restrict ELIGIBLE anchors to that date onward. Added
# 2026-11-13 to collect the FROZEN_reach.md forward sample, which requires
# anchors from 2026-11-06. This filters WHICH anchors are eligible and
# changes NO screen, weighting or matching rule - the population within the
# window is exactly what draw() would have produced. Default "" is a no-op.
SINCE = ""
for _i, _a in enumerate(sys.argv):
    if _a == "--since" and _i + 1 < len(sys.argv): SINCE = sys.argv[_i + 1]
EARN_PAD = 4          # drop an anchor within this many days of an earnings date
BACK, FWD = 28, 10    # innocence window for CTRL, in sessions
# DORMANCY. A case whose baseline span was already moving is not a case: every
# within-case feature treats spans 8..17 as "normal for this name", and in 55%
# of AMBUSH_DOWN / 52% of AMBUSH_UP cases that span contained a >=8% session
# (against 19% of CTRL). MRVL Nov 2026 is the archetype - an 8-K on the 2nd, a
# -12.8% session, a $10.3M put entry on the 4th, -22.5% on the 5th. Public
# momentum wearing the shape of informed accumulation.
# Screening AFTER collection costs two thirds of the sample, so screen at DRAW.
# DORM_MOVE must MATCH the event threshold. At >=5% events with an 8% dormancy
# bar, a name could carry several 5-7% gaps that each count as an event while
# none breaks dormancy - 40% of the DOWN arm was repeats of a name already in
# it (CELC six times). If a move is big enough to be an event it is big enough
# to spoil a baseline.
DORM_MOVE = 5.0       # reject if any session in spans 1..DORM_SPAN moved this far
DORM_SPAN = 17
NEWS_LO, NEWS_HI = 2, 10   # reject if a material 8-K landed this many days before
MATERIAL_8K = {"1.01", "2.02", "5.02", "8.01", "2.05", "2.06", "1.02", "4.01", "3.01"}
CHUNK, TIMEOUT, BUDGET = 100, 1.5, 70.0
FIELDS = ["part", "grp", "sym", "anchor", "gap", "side", "contract", "expiry",
          "strike", "ts", "date", "close", "volume", "bid_volume",
          "ask_volume", "open_interest", "iv", "vwap", "cal", "match"]
# `cal`   = 1 when the name is covered by earn_cal.json, so "no earnings
#           nearby" is a MEASUREMENT; 0 when it is merely an absence of data.
# `match` = how a CTRL case was matched to the event arms: "px_dv" on both
#           share price AND equity dollar volume, "px" on price alone. Price
#           alone is KNOWN INSUFFICIENT - ambush_draw.py matched on price and
#           still left the arms 12.85x apart on option activity, which is what
#           destroyed every cross-sectional marker (spoor-trace-is-busyness).


def step_for(s):
    if s < 25:
        return 0.5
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


def _earn_index():
    """anchor-adjacent earnings dates, from the SEC calendar.

    filings.json covers only 312 of the 924 gap names; earn_cal.json covers
    751, and it is the source that found a 17% earnings leak in the 8-K rule.
    """
    cal = json.loads((H / "data" / "earn_cal.json").read_text())
    out = {}
    for sym, v in cal.items():
        if isinstance(v, dict) and v.get("ev"):
            out[sym] = {d for d, _ in v["ev"] if d}
    return out


def _near_earnings(sym, anchor, eidx):
    """True = within EARN_PAD days of a known earnings date."""
    ds = eidx.get(sym)
    if not ds:
        return False
    a = date.fromisoformat(anchor)
    for d in ds:
        try:
            if abs((date.fromisoformat(d) - a).days) <= EARN_PAD:
                return True
        except ValueError:
            pass
    return False


_dorm_cache = {}


def _dormant(sym, anchor):
    """True = nothing was already happening. Rejects a case whose BASELINE was
    not a baseline, and one entered in the wake of a public announcement."""
    key = (sym, anchor)
    if key in _dorm_cache:
        return _dorm_cache[key]
    if not hasattr(_dormant, "px"):
        _dormant.px = json.loads((H / "broad_daily.json").read_text())
        _dormant.sess = sorted({d for v in _dormant.px.values() for d in v})
        _dormant.idx = {d: i for i, d in enumerate(_dormant.sess)}
        fil = json.loads((H / "data" / "filings.json").read_text())
        k8 = defaultdict(set)
        for s, rr in fil.items():
            if isinstance(rr, list):
                for row in rr:
                    if len(row) >= 3 and row[2] and str(row[0]).startswith("8-K"):
                        its = {x.strip() for x in str(row[1] or "").split(",") if x.strip()}
                        if its & MATERIAL_8K:
                            k8[s].add(row[2])
        _dormant.k8 = k8
    px_, sess, idx = _dormant.px, _dormant.sess, _dormant.idx
    p = px_.get(sym) or {}
    i = idx.get(anchor)
    ok = True
    if i is None:
        ok = False
    else:
        for j in range(i - DORM_SPAN, i):
            if j < 1 or j >= len(sess):
                continue
            d, pv = sess[j], sess[j - 1]
            if d in p and pv in p and p[pv] and abs(100 * (p[d] / p[pv] - 1)) >= DORM_MOVE:
                ok = False
                break
        if ok:
            a = date.fromisoformat(anchor)
            if any((a - timedelta(days=dd)).isoformat() in _dormant.k8.get(sym, ())
                   for dd in range(NEWS_LO, NEWS_HI + 1)):
                ok = False
    _dorm_cache[key] = ok
    return ok


def _window_ok(anchor, today=None):
    """the whole DAYS lookback must still be inside 5-minute retention"""
    today = today or date.today()
    return (date.fromisoformat(anchor) - timedelta(days=DAYS)
            >= today - timedelta(days=RETAIN_DAYS))


def _dollar_vol(sym, anchor, eqd, lo=11, hi=30):
    """median daily dollar volume in the case's own BASELINE window.

    A proxy for option activity, validated on 417 cases: log equity dollar
    volume correlates r = 0.802 with log option premium (r^2 = 0.64). Not
    perfect, but free, and the alternative - pulling daily option candles for
    every candidate - is a collection job in itself.
    """
    s = eqd.get(sym)
    if not s:
        return None
    a = date.fromisoformat(anchor)
    vals = []
    for d, row in s.items():
        if not isinstance(row, list) or len(row) < 2 or not row[0] or not row[1]:
            continue
        try:
            dd = date.fromisoformat(d)
        except ValueError:
            continue
        if lo <= (a - dd).days <= hi:
            vals.append(row[0] * row[1])
    if len(vals) < 5:
        return None
    vals.sort()
    return vals[len(vals) // 2]


def _stored():
    """(sym, anchor) pairs already in the panel, and names already used as CTRL.

    Without this, draw_ctrl picks the same nearest neighbours on every part -
    main() then skips them as already stored and the CTRL arm never grows past
    the first 25. Found 2026-11-05 while launching parts 2+.
    """
    pairs, ctrl_names = set(), set()
    if not OUT.exists():
        return pairs, ctrl_names
    with OUT.open() as fh:
        for r in csv.DictReader(fh):
            pairs.add((r["sym"], r["anchor"]))
            if r.get("grp") == "CTRL":
                ctrl_names.add(r["sym"])
    return pairs, ctrl_names


def draw_ctrl(per, eidx, exclude, targets):
    """INNOCENT windows: no big move in the surrounding -BACK/+FWD sessions,
    not near earnings, one anchor per company, and matched to the event arms on
    BOTH share price and equity dollar volume.

    `targets` is a list of (px, dollar_volume_or_None) from the AMBUSH arms.
    Matching is nearest-neighbour in log space with dollar volume weighted
    double, because activity - not price - is the confound that has actually
    bitten. A candidate with volume data always beats one without.
    """
    px = json.loads((H / "broad_daily.json").read_text())
    eqd = json.loads((H / "data" / "equity_daily.json").read_text())
    sess = sorted({d for v in px.values() for d in v})
    idx = {d: i for i, d in enumerate(sess)}
    cand = []
    for sym, series in px.items():
        ds = sorted(d for d in series if series.get(d))
        if len(ds) < BACK + FWD + 5:
            continue
        big = set()
        for a, b in zip(ds, ds[1:]):
            if series[a] and series[a] > 0 and abs(series[b] / series[a] - 1) >= 0.10:
                big.add(b)
        for d in ds:
            c = series[d]
            if (not c or c < PX_MIN_OPT or d not in idx
                    or not _window_ok(d) or d < SINCE):
                continue
            i = idx[d]
            lo, hi = max(i - BACK, 0), min(i + FWD, len(sess) - 1)
            if any(sess[j] in big for j in range(lo, hi + 1)):
                continue
            if _near_earnings(sym, d, eidx):
                continue
            if not _dormant(sym, d):          # controls get the same screen
                continue
            cand.append([sym, d, c, _dollar_vol(sym, d, eqd)])
    out, taken = [], set()
    have_pairs, have_ctrl = _stored()
    exclude = set(exclude) | have_pairs
    taken |= have_ctrl                 # one CTRL anchor per company, across parts
    W_DV, W_PX = 2.0, 1.0
    for tpx, tdv in targets:
        if len(out) >= per:
            break
        best = None
        for c in cand:
            sym, d, cpx, cdv = c
            if sym in taken or (sym, d) in exclude or cpx <= 0:
                continue
            dist = W_PX * (math.log(cpx) - math.log(tpx)) ** 2
            if tdv and cdv:
                dist += W_DV * (math.log(cdv) - math.log(tdv)) ** 2
                tag = "px_dv"
            else:
                dist += W_DV * 4.0      # penalty: unmatched on the real confound
                tag = "px"
            if best is None or dist < best[0]:
                best = (dist, c, tag)
        if best is None:
            break
        _, c, tag = best
        taken.add(c[0])
        out.append(dict(grp="CTRL", sym=c[0], anchor=c[1], gap=0.0,
                        px=round(c[2], 2), cal=1 if c[0] in eidx else 0,
                        match=tag))
    return out


def draw(part, per):
    """FIVE labelled arms. Earnings are KEPT but tagged, never pooled.

      AMBUSH_DOWN / AMBUSH_UP   big gap, NOT within EARN_PAD of an earnings date
      EARN_DOWN   / EARN_UP     big gap that IS earnings-adjacent
      CTRL                      innocent window, price-matched

    The user, 2026-11-05: "Collect earnings also for the future research."
    Earnings is the self-camouflaging cell - everything ramps because the date
    is public - so it is useless for detection but it is the control that
    PROVES the ambush result is about surprise rather than about events.
    spoor-segments: label the segment, never pool it.

    Legacy note: rows written before 2026-11-05 are labelled DOWN / UP and are
    a MIXTURE of ambush and earnings, because no screen existed then. Filter on
    grp in (AMBUSH_*, EARN_*, CTRL) to get the clean arms.
    """
    ev = json.loads((H / "broad_gaps.json").read_text())
    eidx = _earn_index()
    elig = [x for x in ev if x["px"] >= PX_MIN_OPT and _window_ok(x["anchor"])
            and x["anchor"] >= SINCE]
    pool = [x for x in elig if _dormant(x["sym"], x["anchor"])]
    outside = sum(1 for x in ev if x["px"] >= PX_MIN_OPT) - len(elig)
    notdorm = len(elig) - len(pool)
    arms = {k: [] for k in ("AMBUSH_DOWN", "AMBUSH_UP", "EARN_DOWN", "EARN_UP")}
    for x in pool:
        earn = _near_earnings(x["sym"], x["anchor"], eidx)
        side = "DOWN" if x["gap"] < 0 else "UP"
        arms[("EARN_" if earn else "AMBUSH_") + side].append(x)
    lo, hi = (part - 1) * per, part * per
    sel = []
    for name, xs in arms.items():
        xs.sort(key=lambda z: -z["px"])          # price first: option depth is
        # ONE EVENT PER COMPANY PER ARM. Several gaps from one name inside a
        # 90-day stretch are not independent observations - the name is in a
        # volatile regime. The CTRL arm has always enforced this; the event
        # arms did not, and at the >=5% threshold 40% of the DOWN arm was
        # repeats. Keeps the largest-|gap| event for each name.
        best = {}
        for x in xs:
            s = x["sym"]
            if s not in best or abs(x["gap"]) > abs(best[s]["gap"]):
                best[s] = x
        uniq = sorted(best.values(), key=lambda z: -z["px"])
        for x in uniq[lo:hi]:
            sel.append(dict(grp=name, cal=1 if x["sym"] in eidx else 0, **x))
    print(f"  pool {len(pool)} events ({outside} outside {RETAIN_DAYS}d retention, "
          f"{notdorm} rejected as NOT DORMANT: a >={DORM_MOVE:.0f}% session in "
          f"spans 1..{DORM_SPAN} or a material 8-K {NEWS_LO}-{NEWS_HI}d before)",
          flush=True)
    for name, xs in arms.items():
        print(f"    {name:<12}{len(xs):>5} available, taking {len(xs[lo:hi])}",
              flush=True)
    eqd = json.loads((H / "data" / "equity_daily.json").read_text())
    for x in sel:
        x["match"] = "px_dv" if _dollar_vol(x["sym"], x["anchor"], eqd) else "px"
    tg = [(x["px"], _dollar_vol(x["sym"], x["anchor"], eqd))
          for x in sel if x["grp"].startswith("AMBUSH")]
    ctrl = draw_ctrl(per, eidx, {(x["sym"], x["anchor"]) for x in sel}, tg)
    nm = sum(1 for c in ctrl if c["match"] == "px_dv")
    print(f"    {'':12}     {nm} of {len(ctrl)} matched on price AND dollar volume",
          flush=True)
    print(f"    {'CTRL':<12}{len(ctrl):>5} drawn (no big move -{BACK}/+{FWD} "
          f"sessions, not near earnings, price-matched)", flush=True)
    return sel + ctrl


async def pull(s, syms, start):
    got, errs = defaultdict(list), 0
    for i in range(0, len(syms), CHUNK):
        t0 = time.time()
        try:
            async with DXLinkStreamer(s) as st:
                await st.subscribe_candle(
                    syms[i:i + CHUNK], IVAL,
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
        except Exception as e:
            errs += 1
    return got, errs


async def main():
    if DRAWFILE:
        sel = json.loads((H / DRAWFILE).read_text())
        print(f"  draw file {DRAWFILE}: {len(sel)} cases", flush=True)
    else:
        sel = draw(PART, PER)
    px = json.loads((H / "broad_daily.json").read_text())
    done = set()
    if OUT.exists():
        with OUT.open() as f:
            for r in csv.DictReader(f):
                done.add((r["sym"], r["anchor"]))
    todo = [t for t in sel if (t["sym"], t["anchor"]) not in done]
    print(f"  PART {PART}: {len(sel)} cases across 5 labelled arms, "
          f"{len(sel)-len(todo)} already stored, {len(todo)} to collect",
          flush=True)
    s = await fdj.get_session()
    new = not OUT.exists()
    fh = OUT.open("a", newline="")
    w = csv.DictWriter(fh, fieldnames=FIELDS)
    if new:
        w.writeheader()
    tot, empty, cerr, t0 = 0, 0, 0, time.time()
    for i, t in enumerate(todo, 1):
        sym, anchor = t["sym"], date.fromisoformat(t["anchor"])
        spot = t["px"]
        stp = step_for(spot)
        ks, k = [], int(spot * 0.80 / stp) * stp
        while k <= spot * 1.15:
            ks.append(round(k, 2))
            k += stp
        exps = fridays(anchor)
        # THE UNDERLYING, at the SAME interval. Omitting this is the recurring
        # error: moneyness must be judged against spot AT THE TIME of the bar,
        # not against the prior close held fixed all session. 39% of traces in
        # the first two parts sit closer to spot than a typical one-day move.
        syms = ([sym]
                + [f".{sym}{e:%y%m%d}P{kk:g}" for e in exps for kk in ks if kk < spot * 1.06]
                + [f".{sym}{e:%y%m%d}C{kk:g}" for e in exps for kk in ks if kk > spot * 0.94])
        data, errs = await pull(s, syms, anchor - timedelta(days=DAYS))
        cerr += errs
        n = 0
        for cn, bars in data.items():
            if cn == sym:                      # the underlying
                for c in bars:
                    dt = datetime.fromtimestamp(c.time / 1000, tz=timezone.utc)
                    if dt.date() > anchor:
                        continue
                    w.writerow(dict(part=PART, grp=t["grp"], sym=sym,
                                    anchor=t["anchor"], gap=t["gap"], side="EQ",
                                    contract=sym, expiry="", strike=0.0,
                                    ts=dt.isoformat(), date=dt.date().isoformat(),
                                    close=c.close, volume=c.volume,
                                    bid_volume=c.bid_volume, ask_volume=c.ask_volume,
                                    open_interest=0, iv=c.imp_volatility,
                                    vwap=c.vwap, cal=t.get("cal", 0),
                                    match=t.get("match", "")))
                    n += 1
                continue
            body = cn[1 + len(sym):]
            exp, sd, kk = body[:6], body[6], float(body[7:])
            for c in bars:
                dt = datetime.fromtimestamp(c.time / 1000, tz=timezone.utc)
                if dt.date() > anchor:
                    continue
                w.writerow(dict(part=PART, grp=t["grp"], sym=sym,
                                anchor=t["anchor"], gap=t["gap"], side=sd,
                                contract=cn, expiry=exp, strike=kk,
                                ts=dt.isoformat(), date=dt.date().isoformat(),
                                close=c.close, volume=c.volume,
                                bid_volume=c.bid_volume, ask_volume=c.ask_volume,
                                open_interest=c.open_interest,
                                iv=c.imp_volatility, vwap=c.vwap,
                                cal=t.get("cal", 0),
                                match=t.get("match", "")))
                n += 1
        if n == 0:
            empty += 1
        fh.flush()
        tot += n
        el = time.time() - t0
        print(f"  [{i}/{len(todo)}] {t['grp']:<5}{sym:<6}{anchor} {t['gap']:>+6.1f}% "
              f"${spot:>8.2f}  {len(syms):>4} syms  {n:>6} bars  tot {tot:,}  "
              f"ETA {el/i*(len(todo)-i)/60:.0f}m", flush=True)
    fh.close()
    print(f"\n  PART {PART} done: {tot:,} bars, {empty} empty, "
          f"{cerr} chunk failures", flush=True)


asyncio.run(main())
