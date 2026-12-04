"""100 PUT TRADES: how many win, and how big. The realised distribution.

The user: "So from 100 puts how many wins (and of what size) would I get?"

Not an expectancy. The actual spread of outcomes, scaled to 100 trades.

The trade: when the frozen T-2 window signal says DOWN (net puts bought > 0),
buy the ~8% OTM put - the distance that measured best - in the first expiry
after the reaction session. Entry at the last pre-release print, exit at the
reaction session's LAST ACTUAL PRINT.

Two populations, because it changes everything:
  UNGATED      every reporter.        P(move >=10%) = 0.165
  IV >= 0.80   high-IV reporters.     P(move >=10%) = 0.77

Movers and controls are sampled separately, so each population is built by
WEIGHTING the two observed distributions to the base rate above - the raw
counts cannot be pooled, they are a 50/50 design.

The honest caveats are printed with the answer, not after it.

Usage:  python3.12 study/spoor/hundred_puts.py [otm_pct]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, math, pathlib, statistics as st, sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(SPOOR_HOME)
ET = timezone(timedelta(hours=-4))
TGT = float(sys.argv[1]) if len(sys.argv) > 1 else 8.0
# "put" = act when the signal says DOWN; "call" = act when it says UP
SIDE = sys.argv[2].lower() if len(sys.argv) > 2 else "put"


def build(src):
    ev = defaultdict(lambda: {"o": defaultdict(dict), "eq": ([], []), "b": [],
                              "iv": defaultdict(list), "pre": "", "gap": 0.0,
                              "anc": ""})
    for r in csv.DictReader(open(src)):
        e = ev[(r["sym"], r["anchor"])]
        e["pre"] = r["pre_end"]; e["gap"] = float(r["gap"]); e["anc"] = r["anchor"]
        try:
            ts = datetime.fromisoformat(r["ts"]).astimezone(ET)
            c = float(r["close"] or 0)
        except (TypeError, ValueError):
            continue
        if c <= 0:
            continue
        if r["side"] == "EQ":
            e["eq"][0].append(ts); e["eq"][1].append(c); continue
        if r["side"] not in ("P", "C"):
            continue
        try:
            k = float(r["strike"]); bv = float(r["bid_volume"] or 0)
            av = float(r["ask_volume"] or 0)
        except (TypeError, ValueError):
            continue
        d = r["date"]
        kk = (r["side"], r["expiry"], k)
        prev = e["o"][kk].get(d)
        if prev is None or ts > prev[0]:
            e["o"][kk][d] = (ts, c)
        if av + bv > 0:
            e["b"].append((ts, date.fromisoformat(d), r["side"], k, av, bv, c))
        try:
            iv = float(r["iv"])
        except (TypeError, ValueError):
            iv = None
        if iv and 0.05 < iv < 5 and d <= e["pre"]:
            e["iv"][d].append(iv)
    out = []
    for (sym, anc), e in ev.items():
        z = sorted(zip(*e["eq"])) if e["eq"][0] else []
        t, cl = [a for a, _ in z], [b for _, b in z]
        if not t:
            continue
        pre = date.fromisoformat(e["pre"])
        days = sorted({d for _, d, _, _, _, _, _ in e["b"] if d <= pre})
        if len(days) < 2:
            continue
        t1, t2 = days[-1], days[-2]
        net = tot = 0.0
        for ts, d, side, k, av, bv, c in e["b"]:
            if not ((d == t2 and ts.hour >= 15) or (d == t1 and ts.hour < 10)):
                continue
            i = bisect.bisect_right(t, ts) - 1
            if i < 0 or (ts - t[i]).total_seconds() > 3 * 3600:
                continue
            sp = cl[i]
            m = (sp - k) / sp if side == "P" else (k - sp) / sp
            if m <= 0:
                continue
            aq, bq = av * c * 100, bv * c * 100
            net += (aq - bq) * (1 if side == "P" else -1)
            tot += aq + bq
        if tot <= 0 or net == 0:
            continue
        if (net > 0) != (SIDE == "put"):   # tilt>0 says DOWN -> put; <0 -> call
            continue
        pb = [x for x in t if x.date() <= pre]
        if not pb:
            continue
        spot = cl[t.index(max(pb))]

        def ed(x):
            return date(2000 + int(x[:2]), int(x[2:4]), int(x[4:6]))
        fwd = sorted({k[1] for k in e["o"] if ed(k[1]) > date.fromisoformat(anc)})
        if not fwd:
            continue
        exp = fwd[0]
        sd = "P" if SIDE == "put" else "C"
        want = spot * (1 - TGT / 100) if sd == "P" else spot * (1 + TGT / 100)
        cs = [k for k in e["o"] if k[0] == sd and k[1] == exp
              and (k[2] < spot if sd == "P" else k[2] > spot)
              and e["pre"] in e["o"][k]]
        if not cs:
            continue
        k = min(cs, key=lambda z: abs(z[2] - want))
        entry = e["o"][k][e["pre"]][1]
        if entry <= 0.02:
            continue
        exit_ = e["o"][k][anc][1] if anc in e["o"][k] else None
        ivs = [st.median(e["iv"][d]) for d in sorted(e["iv"])[-5:] if e["iv"][d]]
        out.append(dict(sym=sym, gap=e["gap"], entry=entry, exit=exit_,
                        ret=(exit_ / entry - 1) if exit_ is not None else None,
                        iv=st.median(ivs) if ivs else None, noexit=exit_ is None))
    return out


M = build(H / "panel_earn5.csv")
K = build(H / "panel_ctrl5.csv")
BINS = ((-1.01, -0.90, "total loss  -90% or worse"),
        (-0.90, -0.50, "big loss    -90 to -50%"),
        (-0.50, 0.0, "small loss  -50 to 0%"),
        (0.0, 1.0, "small win    0 to +100%"),
        (1.0, 3.0, "good win    +100 to +300%"),
        (3.0, 9.0, "big win     +300 to +900%"),
        (9.0, 1e9, "huge win    +900% or more"))


def dist(rows):
    ok = [r for r in rows if r["ret"] is not None]
    cnt = []
    for lo, hi, nm in BINS:
        s = [r["ret"] for r in ok if lo <= r["ret"] < hi]
        cnt.append((nm, len(s), st.median(s) if s else None))
    return cnt, len(ok), sum(1 for r in rows if r["noexit"])


print(f"  TRADE: signal says {'DOWN -> buy the' if SIDE=='put' else 'UP -> buy the'} "
      f"{TGT:.0f}% OTM {SIDE}, first expiry")
print(f"  after the event. Exit at the reaction session's last actual print.\n")
for lbl, rows in (("MOVERS (>=10%)", M), ("CONTROLS (<5%)", K)):
    cnt, n, ne = dist(rows)
    print(f"  {lbl}: {n} signalled put trades priced"
          f"{f', {ne} with NO EXIT PRINT' if ne else ''}")
    for nm, c, md in cnt:
        bar = "#" * c
        print(f"     {nm:<28}{c:>3}  {(f'{100*md:+6.0f}%' if md is not None else '      '):>8}  {bar}")
    print()

for gname, pmove in (("UNGATED  (P(move)=0.165)", 0.165),
                     ("IV>=0.80 (P(move)=0.77)", 0.77)):
    cm, nm_, _ = dist(M); ck, nk_, _ = dist(K)
    if not nm_ or not nk_:
        continue
    print(f"  === 100 PUT TRADES, {gname} ===")
    tot_ret = 0.0
    for i in range(len(BINS)):
        nm = BINS[i][2]
        share = pmove * cm[i][1] / nm_ + (1 - pmove) * ck[i][1] / nk_
        med = cm[i][2] if cm[i][2] is not None else ck[i][2]
        if ck[i][2] is not None and cm[i][2] is not None:
            wm = pmove * cm[i][1] / nm_; wk = (1 - pmove) * ck[i][1] / nk_
            med = (wm * cm[i][2] + wk * ck[i][2]) / (wm + wk) if wm + wk else None
        n100 = share * 100
        if n100 >= 0.5:
            print(f"     {nm:<28}{n100:>5.0f}  "
                  f"{(f'{100*med:+6.0f}%' if med is not None else '      '):>8}"
                  f"  {'#' * int(round(n100))}")
        if med is not None:
            tot_ret += n100 * med
    wins = sum(pmove * cm[i][1] / nm_ + (1 - pmove) * ck[i][1] / nk_
               for i in range(3, 7)) * 100
    print(f"     {'':<28}{'':>5}")
    print(f"     WINNERS {wins:.0f} of 100     net on 100 equal stakes: "
          f"{tot_ret:+.0f} units  ({tot_ret/100:+.0%} per trade)\n")
print(f"  NOT INCLUDED: bid/ask, paid twice, 5-10% on a high-IV OTM option.")
print(f"  The 100-trade mix is the two observed distributions REWEIGHTED to the")
print(f"  base rate - it is not 100 observed trades. Counts behind it are small.")
