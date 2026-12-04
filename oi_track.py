"""DAILY OPEN INTEREST PER CONTRACT - the record that says whether a position
is still there.

The user, 2026-11-12: *"We will have to KNOW if they stay open when I trade."*

WHY THIS DID NOT EXIST AND SHOULD HAVE. Everything in this theme keyed on
dOI = OI(d+1) - OI(d), which says open interest rose on ONE day. It does not
say the position survived to the anchor. The playground's OI series only holds
dates where one of our captured orders happened to trade that contract, so for
a contract that traded once the series is a single point and any survival test
on it is vacuous - measured 2026-11-12: KNSA C65 read "start 12, peak 12, last
12" while that day's order recorded dOI +268.

THE CASE THAT MAKES IT NON-OPTIONAL. LUNR 2026-11-10: 23 orders, $58,615, every
one lifting the offer over four and a half hours, in a 7% ITM call two sessions
before a +17.8% gap. Price, size, timing and aggressor all read perfectly.
Open interest went 1,079 -> 629. It was a position being CLOSED.

THREE JOBS, ONE TOOL:
  --watch     daily sweep over the whole WATCH_forward strike window. This is
              QUARRY's missing stage-2 field. Run every evening; without it
              stage 5 cannot run at all.
  --case      backfill a specific (sym, anchor) case's contracts, for research
  --track     the live question: for contracts already logged, is the OI still
              there? Prints HELD / BLEEDING / GONE per contract.

OI lags one session: the build from trading on day d appears in the OI dated
d+1, published before the d+1 open. open_interest <= 0 is MISSING and is stored
blank, never as zero ([[oi-zeros-are-missing]]).

Append-only. oi_daily.csv is never rewritten.

Usage:
    python3.12 oi_track.py --watch
    python3.12 oi_track.py --case SYM ANCHOR
    python3.12 oi_track.py --track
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
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
STORE = H / "oi_daily.csv"
COLS = ["pulled", "contract", "under", "expiry", "strike", "side",
        "date", "volume", "open_interest", "close"]
CHUNK, TIMEOUT, BUDGET, QUIET = 120, 5.0, 70.0, 3
BAND = 0.20


def existing():
    seen = set()
    if STORE.exists():
        for r in csv.DictReader(open(STORE)):
            seen.add((r["contract"], r["date"]))
    return seen


def parse(sym):
    t = sym[1 + len(sym.split("2")[0]) - 1:]
    body = sym[1:]
    i = 0
    while i < len(body) and not body[i].isdigit(): i += 1
    und, rest = body[:i], body[i:]
    ymd, side, strike = rest[:6], rest[6], rest[7:]
    return und, "20%s-%s-%s" % (ymd[:2], ymd[2:4], ymd[4:6]), side, float(strike)


async def pull(syms, start):
    got = defaultdict(dict)
    sess = await fdj.get_session()
    for i in range(0, len(syms), CHUNK):
        chunk = syms[i:i + CHUNK]; t0 = time.time()
        try:
            async with DXLinkStreamer(sess) as st:
                await st.subscribe_candle(chunk, "1d",
                    start_time=datetime.combine(start, datetime.min.time(),
                                                tzinfo=timezone.utc))
                it = st.listen(Candle).__aiter__()
                quiet, anyrow = 0, False
                while time.time() - t0 < BUDGET:
                    try:
                        c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                    except asyncio.TimeoutError:
                        quiet += 1
                        if anyrow and quiet >= QUIET: break
                        continue
                    except StopAsyncIteration: break
                    quiet = 0
                    if c.volume is None or c.close is None: continue   # phantom
                    anyrow = True
                    d = datetime.fromtimestamp(c.time / 1000, tz=timezone.utc).date().isoformat()
                    oi = c.open_interest
                    got[c.event_symbol.split("{")[0]][d] = (
                        float(c.volume),
                        float(oi) if oi is not None and float(oi) > 0 else None,
                        float(c.close))
        except Exception as e:
            print("    chunk error: %s" % str(e)[:60], flush=True)
        print("    %d/%d symbols" % (min(i + CHUNK, len(syms)), len(syms)), flush=True)
    return got


def store(got):
    seen = existing()
    new = not STORE.exists()
    fh = open(STORE, "a", newline=""); w = csv.DictWriter(fh, fieldnames=COLS)
    if new: w.writeheader()
    today = date.today().isoformat(); n = 0
    for sym, ser in got.items():
        try: und, exp, side, strike = parse(sym)
        except Exception: continue
        for d, (v, oi, cl) in sorted(ser.items()):
            if (sym, d) in seen: continue
            w.writerow({"pulled": today, "contract": sym, "under": und,
                        "expiry": exp, "strike": strike, "side": side,
                        "date": d, "volume": v,
                        "open_interest": "" if oi is None else oi, "close": cl})
            n += 1
    fh.close()
    print("  stored %d new contract-days -> %s" % (n, STORE.name))


def strikes_for(px):
    step = 0.5 if px < 25 else 1.0 if px < 100 else 2.5 if px < 250 else 5.0 if px < 600 else 10.0
    lo, hi, out = px * (1 - BAND), px * (1 + BAND), []
    k = round(lo / step) * step
    while k <= hi:
        out.append(round(k, 2) if step < 1 else round(k)); k += step
    return out


def watch_syms():
    """The whole watched strike window. STRIKES ARE PINNED per name the first
    time we see it and never re-derived - re-deriving from the latest close is
    how LUNR's $11 call fell out of coverage as the stock rose."""
    pin = H / "oi_pinned.json"
    P = json.loads(pin.read_text()) if pin.exists() else {}
    daily = json.load(open(H / "broad_daily.json"))
    out = []
    for line in open(H / "WATCH_forward.txt"):
        s = line.split("#")[0].strip()
        if not s: continue
        if s not in P:
            ser = daily.get(s)
            if not ser: continue
            px = float(ser[max(ser)])
            exps = []
            d = date.today() + timedelta(days=1)
            while len(exps) < 3:
                if d.weekday() == 4: exps.append(d.strftime("%y%m%d"))
                d += timedelta(days=1)
            for mo in (0, 1):
                y, m = date.today().year, date.today().month + mo
                y, m = (y + 1, m - 12) if m > 12 else (y, m)
                t = date(y, m, 1); t += timedelta(days=(4 - t.weekday()) % 7 + 14)
                if t > date.today() and t.strftime("%y%m%d") not in exps:
                    exps.append(t.strftime("%y%m%d"))
            P[s] = {"strikes": strikes_for(px), "expiries": sorted(exps), "pinned": date.today().isoformat()}
            print("  pinned %s: %d strikes x %d expiries at spot %.2f"
                  % (s, len(P[s]["strikes"]), len(P[s]["expiries"]), px))
        for e in P[s]["expiries"]:
            for k in P[s]["strikes"]:
                for sd in ("C", "P"):
                    out.append(".%s%s%s%g" % (s, e, sd, k))
    pin.write_text(json.dumps(P, indent=1))
    return out


def track():
    """Is the open interest still there?"""
    if not STORE.exists(): print("  nothing stored yet"); return
    ser = defaultdict(dict)
    for r in csv.DictReader(open(STORE)):
        if r["open_interest"]: ser[r["contract"]][r["date"]] = float(r["open_interest"])
    print("  %-22s %9s %9s %9s %9s  %s" % ("contract", "first", "peak", "latest", "held%", "verdict"))
    for sym in sorted(ser):
        s = ser[sym]; ds = sorted(s)
        if len(ds) < 2: continue
        first, peak, last = s[ds[0]], max(s.values()), s[ds[-1]]
        if peak < 50: continue
        held = 100 * last / peak
        print("  %-22s %9.0f %9.0f %9.0f %8.0f%%  %s"
              % (sym, first, peak, last, held,
                 "HELD" if held >= 90 else "BLEEDING" if held >= 70 else "GONE"))


def main():
    if "--track" in sys.argv: return track()
    if "--case" in sys.argv:
        i = sys.argv.index("--case"); sym, anch = sys.argv[i+1], sys.argv[i+2]
        rows = [r for r in csv.DictReader(open(H / "playground_orders.csv"))
                if r["sym"] == sym and r["anchor"] == anch]
        cs = sorted({(r["expiry"], r["strike"], r["side"]) for r in rows})
        syms = [".%s%s%s%g" % (sym, e[2:4]+e[5:7]+e[8:10], sd, float(k)) for e, k, sd in cs]
        start = date.fromisoformat(min(r["date"] for r in rows)) - timedelta(days=10)
    else:
        syms = watch_syms()
        start = date.today() - timedelta(days=30)
    syms = sorted(set(syms))
    print("  %d contracts, from %s" % (len(syms), start))
    store(asyncio.run(pull(syms, start)))


if __name__ == "__main__":
    main()
