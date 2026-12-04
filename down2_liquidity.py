"""Is the liquidity floor a meaningful part of the 7x narrowing the ladder needs?

Two questions, and the second is the one that decides it:
  1. Does the ladder's LR really rise with option liquidity? The earlier check
     stratified on WINDOW put volume - which the ladder itself contributes to,
     so conditioning on it can manufacture the pattern. Redone here on the
     DORMANT BASELINE volume (the 10 sessions before the window), which is
     pre-window and untouched by the ladder.
  2. Does restricting to liquid names RAISE or LOWER the crash base rate?
     Liquid option markets mean bigger companies, which crash LESS often. So a
     liquidity filter buys a better LR and may pay for it with a worse base
     rate. Only the product matters.

For (2): DOWN and CTRL were drawn 100/100, so the stratum shares give the
enrichment directly -
     base(stratum) = base_overall x P(stratum|DOWN) / P(stratum|CTRL)
which is a likelihood ratio for LIQUIDITY itself. Precision in a stratum is
then base(stratum) x LR_ladder(stratum), compared against the 4.23% breakeven.

LIMIT: CTRL was PRICE-matched to DOWN, so its liquidity distribution is the
universe conditional on the positives' price range, not the raw universe. The
liquidity LR here is therefore "net of price", which isolates option liquidity
from company size - arguably what we want, but it is not the unconditional
figure.

Usage:  python3.12 study/spoor/down2_liquidity.py [win] [base] [thr]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, random, statistics as st, sys
from collections import defaultdict

H = pathlib.Path(SPOOR_HOME)
WIN = int(sys.argv[1]) if len(sys.argv) > 1 else 7
BASE = int(sys.argv[2]) if len(sys.argv) > 2 else 10
THR = int(sys.argv[3]) if len(sys.argv) > 3 else 2
MIN_TOT, BASE_TOT = 100.0, 25.0
BASE_RATE = 0.0019          # <=-15% gap per name-session
Rd, Rc = 6.592, -0.291      # new-strikes-only payoffs at 5% cost, down_pnl.py
BREAKEVEN = -Rc / (Rd - Rc)

rows = list(csv.DictReader(open(H / "panel_down2.csv")))
win = defaultdict(list)
for r in rows:
    try:
        r["_s"] = int(r["sessions_before"]); r["_k"] = float(r["strike"])
        r["_v"] = float(r["volume"] or 0); r["_c"] = float(r["close"] or 0)
        r["_sp"] = float(r["spot"] or 0); r["_oi"] = float(r["open_interest"] or 0)
        r["_dte"] = int(r["dte"])
    except (TypeError, ValueError):
        continue
    if r["_sp"] > 0:
        win[(r["grp"], r["sym"], r["anchor"])].append(r)


def pick_expiries(rs):
    at0 = {}
    for r in rs:
        if r["_s"] in (0, 1):
            at0.setdefault(r["expiry"], r["_dte"] + r["_s"])
    if not at0:
        for r in rs:
            at0.setdefault(r["expiry"], r["_dte"] + r["_s"])
    order = [(e, d) for e, d in sorted(at0.items(), key=lambda kv: kv[1]) if d >= 1]
    if not order:
        return set()
    keep = [order[0]]
    if order[0][1] <= 5 and len(order) > 1:
        keep.append(order[1])
    return {e for e, _ in keep}


def score(rs):
    exps = pick_expiries(rs)
    if not exps:
        return None
    rs = [r for r in rs if r["expiry"] in exps]
    wv, bv = defaultdict(float), defaultdict(float)
    sp_w, sp_b, base_tape = [], [], 0.0
    for r in rs:
        s = r["_s"]
        if 1 <= s <= WIN:
            wv[r["_k"]] += r["_v"]; sp_w.append(r["_sp"])
        elif WIN < s <= WIN + BASE:
            bv[r["_k"]] += r["_v"]; sp_b.append(r["_sp"])
            base_tape += r["_v"]            # PRE-window liquidity
    if not sp_w or not sp_b:
        return None
    mw, mb = st.median(sp_w), st.median(sp_b)
    act = [k for k, v in wv.items() if v >= MIN_TOT and k < mw]
    new = [k for k in act if bv.get(k, 0.0) < BASE_TOT and k < mb]
    return dict(new=len(new), act=len(act), btape=base_tape)


sc = []
for key, rs in win.items():
    L = score(rs)
    if L:
        L.update(grp=key[0], sym=key[1])
        sc.append(L)
P = [x for x in sc if x["grp"] == "DOWN"]
C = [x for x in sc if x["grp"] == "CTRL"]
print(f"  window {WIN}-to-1, fire at new>={THR}   DOWN {len(P)}  CTRL {len(C)}")
print(f"  breakeven precision {BREAKEVEN*100:.2f}%   market base rate "
      f"{BASE_RATE*100:.2f}%\n")

print("  BASELINE (pre-window) put volume - the clean liquidity measure")
for g, G in (("DOWN", P), ("CTRL", C)):
    v = sorted(x["btape"] for x in G)
    print(f"    {g}  n={len(v):>3}  zero {sum(1 for x in v if x==0):>3}"
          f"  med {v[len(v)//2]:>9,.0f}  q3 {v[3*len(v)//4]:>10,.0f}")

allv = sorted(x["btape"] for x in sc)
cuts = [allv[int(q * len(allv))] for q in (.5, .8)]
names = [f"bottom 50% (<{cuts[0]:,.0f})", f"50-80% ({cuts[0]:,.0f}-{cuts[1]:,.0f})",
         f"top 20% (>{cuts[1]:,.0f})"]


def st_of(v):
    return sum(1 for c in cuts if v > c)


print(f"\n  STRATIFIED ON BASELINE VOLUME")
print(f"    {'stratum':<26}{'DOWN':>5}{'CTRL':>5}{'LR_liq':>8}"
      f"{'base':>8}{'LR_lad':>8}{'precision':>11}{'verdict':>9}")
print("    " + "-" * 80)
tot = []
for d in range(3):
    p = [x for x in P if st_of(x["btape"]) == d]
    c = [x for x in C if st_of(x["btape"]) == d]
    if not p or not c:
        print(f"    {names[d]:<26}{len(p):>5}{len(c):>5}   empty")
        continue
    lr_liq = (len(p) / len(P)) / (len(c) / len(C))
    base_s = BASE_RATE * lr_liq
    rec = sum(1 for x in p if x["new"] >= THR) / len(p)
    fpr = sum(1 for x in c if x["new"] >= THR) / len(c)
    lr_lad = rec / fpr if fpr > 0 else float("inf")
    if lr_lad == float("inf"):
        prec = float("nan")
        v = "no FP"
    else:
        odds = base_s / (1 - base_s) * lr_lad
        prec = odds / (1 + odds)
        v = "PAYS" if prec > BREAKEVEN else "loses"
    lad_s = f"{lr_lad:.2f}" if lr_lad != float("inf") else "inf"
    pr_s = f"{prec*100:.2f}%" if prec == prec else "n/a"
    print(f"    {names[d]:<26}{len(p):>5}{len(c):>5}{lr_liq:>8.2f}"
          f"{base_s*100:>7.2f}%{lad_s:>8}{pr_s:>11}{v:>9}")
    tot.append((d, len(p), len(c), lr_liq, lr_lad))

# the combined filter: liquidity floor AND ladder
print(f"\n  AS A COMBINED FILTER: require baseline volume above the floor,")
print(f"  then the ladder at new>={THR}")
for fl, lbl in ((cuts[0], "top 50% by baseline volume"),
                (cuts[1], "top 20% by baseline volume")):
    p = [x for x in P if x["btape"] > fl]
    c = [x for x in C if x["btape"] > fl]
    if not p or not c:
        continue
    lr_liq = (len(p) / len(P)) / (len(c) / len(C))
    base_s = BASE_RATE * lr_liq
    rec = sum(1 for x in p if x["new"] >= THR) / len(p)
    fpr = sum(1 for x in c if x["new"] >= THR) / len(c)
    if fpr == 0:
        print(f"    {lbl:<30} no false positives ({len(c)} controls) - "
              f"sample too small to price")
        continue
    lr_lad = rec / fpr
    odds = base_s / (1 - base_s) * lr_lad
    prec = odds / (1 + odds)
    exp = prec * Rd + (1 - prec) * Rc
    # bootstrap the precision
    random.seed(8)
    bs = []
    for _ in range(4000):
        pp = [random.choice(p) for _ in p]; cc = [random.choice(c) for _ in c]
        r2 = sum(1 for x in pp if x["new"] >= THR) / len(pp)
        f2 = sum(1 for x in cc if x["new"] >= THR) / len(cc)
        if f2 > 0 and r2 > 0:
            o = base_s / (1 - base_s) * (r2 / f2)
            bs.append(o / (1 + o))
    bs.sort()
    ci = (f"[{bs[int(.025*len(bs))]*100:.2f}%, "
          f"{bs[int(.975*len(bs))]*100:.2f}%]") if bs else "n/a"
    print(f"    {lbl:<30} DOWN {len(p):>3} CTRL {len(c):>3}  "
          f"LR_liq {lr_liq:.2f}  LR_lad {lr_lad:.2f}")
    print(f"      stratum base {base_s*100:.2f}%  ->  precision {prec*100:.2f}% "
          f"{ci}   expected {exp*100:+.1f}%/fire   "
          f"{'PAYS' if prec > BREAKEVEN else 'loses'}")
    print(f"      narrowing still needed: "
          f"{(BREAKEVEN/(1-BREAKEVEN))/lr_lad/base_s:.1f}x")
