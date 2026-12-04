"""How far OTM should the trade be? Real prints, not theory.

The user: "actually far OTM if they are cheap will be more rewarding right after
the announcement. Delta will beat lost theta and vega."

That is about EXECUTION, not detection. The claim is that on a gap the gamma
gain on a cheap far strike beats the theta and vega paid for it. The counter is
that a 15% OTM put still expires worthless on a 10% move, so there should be an
optimum near the size of the move you expect.

Entry  = last pre-release 5-minute close of the contract nearest TGT% OTM,
         first expiry AFTER the reaction session
Exit   = that contract's LAST ACTUAL PRINT on the reaction session
NEVER INTRINSIC - a holder closes into the post-announcement market, which still
carries premium. Marking at intrinsic has been wrong three times in this project.

Also reports NO-EXIT cases: far strikes that never printed again on the reaction
session. You cannot sell what does not trade, and that is an execution cost the
return series silently hides.

Finally, blended expectancy at the frozen spec's 73% hit rate, weighted by the
measured base rate (16.5% move >=10%), which is the only number that matters.

Usage:  python3.12 study/spoor/otm_curve.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, math, pathlib, statistics as st
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(SPOOR_HOME)
ET = timezone(timedelta(hours=-4))
TARGETS = (2, 5, 8, 12, 16, 20, 25)


def build(src):
    ev = defaultdict(lambda: {"o": defaultdict(dict), "eq": {}, "pre": "",
                              "gap": 0.0, "anc": ""})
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
            e["eq"][ts] = c; continue
        if r["side"] not in ("P", "C"):
            continue
        k = (r["side"], r["expiry"], float(r["strike"])); d = r["date"]
        prev = e["o"][k].get(d)
        if prev is None or ts > prev[0]:
            e["o"][k][d] = (ts, c)
    return ev


def curve(ev, tgt):
    rows, noexit = [], 0
    for (sym, anc), e in ev.items():
        pb = [t for t in e["eq"] if t.date() <= date.fromisoformat(e["pre"])]
        if not pb:
            continue
        spot = e["eq"][max(pb)]

        def ed(x):
            return date(2000 + int(x[:2]), int(x[2:4]), int(x[4:6]))
        fwd = sorted({k[1] for k in e["o"] if ed(k[1]) > date.fromisoformat(anc)})
        if not fwd:
            continue
        exp = fwd[0]
        out = {}
        for side, sgn in (("C", 1), ("P", -1)):
            want = spot * (1 + sgn * tgt / 100)
            # all strikes on the right side, with an ENTRY price
            cs = [k for k in e["o"] if k[0] == side and k[1] == exp
                  and (k[2] > spot if side == "C" else k[2] < spot)
                  and e["pre"] in e["o"][k]]
            if not cs:
                continue
            k = min(cs, key=lambda z: abs(z[2] - want))
            entry = e["o"][k][e["pre"]][1]
            if entry <= 0.02:
                continue
            if anc not in e["o"][k]:
                noexit += 1
                continue
            out[side] = e["o"][k][anc][1] / entry - 1
        if "C" in out and "P" in out:
            rows.append((e["gap"], out["C"], out["P"]))
    return rows, noexit


M = build(H / "panel_earn5.csv")
K = build(H / "panel_ctrl5.csv")
P_MOVE = 0.165
print(f"  entry at the last pre-release print, exit at the reaction session's")
print(f"  LAST ACTUAL PRINT. first expiry after the event.\n")
print(f"  {'OTM':>5}{'n':>5}{'no-exit':>9}  {'MOVERS':>26}   {'CONTROLS':>22}")
print(f"  {'':>5}{'':>5}{'':>9}{'correct':>13}{'wrong':>13}"
      f"{'correct':>12}{'wrong':>11}")
tab = {}
for tgt in TARGETS:
    rm, nem = curve(M, tgt)
    rk, nek = curve(K, tgt)
    if len(rm) < 10:
        continue
    cw = st.median([c if g > 0 else p for g, c, p in rm])
    ww = st.median([p if g > 0 else c for g, c, p in rm])
    ck = st.median([c if g > 0 else p for g, c, p in rk]) if rk else None
    wk_ = st.median([p if g > 0 else c for g, c, p in rk]) if rk else None
    tab[tgt] = (cw, ww, ck, wk_)
    print(f"  {tgt:>4}%{len(rm):>5}{nem:>5}/{nek:<3}{100*cw:>12.0f}%"
          f"{100*ww:>12.0f}%{100*(ck or 0):>11.0f}%{100*(wk_ or 0):>10.0f}%")

print(f"\n  BLENDED EXPECTANCY per trade, at the frozen spec's 73% direction")
print(f"  hit rate, weighted by the TRUE base rate (16.5% move >=10%):")
print(f"  {'OTM':>5}{'ungated':>11}{'IV>=0.80 gate (P(move)=0.77)':>32}")
for tgt, (cw, ww, ck, wk_) in tab.items():
    if ck is None:
        continue
    h = 0.73
    mv = h * cw + (1 - h) * ww
    fl = h * ck + (1 - h) * wk_
    un = P_MOVE * mv + (1 - P_MOVE) * fl
    gt = 0.77 * mv + 0.23 * fl
    print(f"  {tgt:>4}%{100*un:>10.0f}%{100*gt:>31.0f}%")
print(f"\n  no-exit = contract never printed again on the reaction session,")
print(f"  i.e. nothing to sell into. movers/controls.")
