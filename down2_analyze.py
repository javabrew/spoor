"""The ladder as the user defines it, 2026-10-31.

EXPIRY, by days-to-expiry and not by monthly-vs-weekly: take the nearest expiry
at the anchor; if it sits 1-5 days out, ALSO take the next one; beyond 5 days
the nearest alone suffices.

LADDER, as something that BUILDS: over the WIN sessions before the anchor
(10-to-1 or 7-to-1), against a dormant BASELINE of the BASE sessions before
that. A strike joins the ladder if it traded almost nothing across the whole
baseline and traded real size across the window. This replaces the old
session-over-session diff, which asked a different question - whether one
single day looked unusual.

    active  OTM put strikes with >= MIN_TOT contracts summed over the window
    new     active strikes with < BASE_TOT summed over the ENTIRE baseline
    OTM judged against the session's own close, at both ends.

Usage:  python3.12 study/spoor/down2_analyze.py [win] [base] [min_tot]
"""
import csv, pathlib, statistics as st, sys
from collections import defaultdict

H = pathlib.Path(__file__).parent
WIN = int(sys.argv[1]) if len(sys.argv) > 1 else 7
BASE = int(sys.argv[2]) if len(sys.argv) > 2 else 10
MIN_TOT = float(sys.argv[3]) if len(sys.argv) > 3 else 100.0
BASE_TOT = 25.0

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
    if r["_sp"] <= 0:
        continue
    win[(r["grp"], r["sym"], r["anchor"])].append(r)


def pick_expiries(rs):
    """nearest expiry at the anchor; plus the next if the nearest is 1-5 DTE"""
    at0 = {}
    for r in rs:
        if r["_s"] == 0 or r["_s"] == 1:
            at0.setdefault(r["expiry"], r["_dte"] + r["_s"])
    if not at0:
        for r in rs:
            at0.setdefault(r["expiry"], r["_dte"] + r["_s"])
    order = sorted(at0.items(), key=lambda kv: kv[1])
    order = [(e, d) for e, d in order if d >= 1]
    if not order:
        return set(), []
    keep = [order[0]]
    if order[0][1] <= 5 and len(order) > 1:
        keep.append(order[1])
    return {e for e, _ in keep}, [d for _, d in keep]


def ladder(rs):
    exps, dtes = pick_expiries(rs)
    if not exps:
        return None
    rs = [r for r in rs if r["expiry"] in exps]
    wv, bv = defaultdict(float), defaultdict(float)
    wprem = defaultdict(float)
    sp_w, sp_b = [], []
    voi = {}
    for r in rs:
        s = r["_s"]
        if 1 <= s <= WIN:
            wv[r["_k"]] += r["_v"]
            wprem[r["_k"]] += r["_v"] * r["_c"] * 100
            sp_w.append(r["_sp"])
            if r["_oi"] > 0:
                voi[r["_k"]] = max(voi.get(r["_k"], 0.0), r["_v"] / r["_oi"])
        elif WIN < s <= WIN + BASE:
            bv[r["_k"]] += r["_v"]
            sp_b.append(r["_sp"])
    if not sp_w or not sp_b:
        return None
    mw, mb = st.median(sp_w), st.median(sp_b)
    act = [k for k, v in wv.items() if v >= MIN_TOT and k < mw]
    new = [k for k in act if bv.get(k, 0.0) < BASE_TOT and k < mb]
    traded = len([k for k, v in wv.items() if v > 0 and k < mw]) or 1
    return dict(act=len(act), new=len(new), share=len(new) / traded,
                prem=sum(wprem[k] for k in act),
                mvoi=max([voi.get(k, 0.0) for k in act], default=0.0),
                dte=dtes[0], nexp=len(exps), traded=traded)


sc = []
for key, rs in win.items():
    L = ladder(rs)
    if L is None:
        continue
    L.update(grp=key[0], sym=key[1], anchor=key[2])
    sc.append(L)

P = [x for x in sc if x["grp"] == "DOWN"]
C = [x for x in sc if x["grp"] == "CTRL"]
T = [x for x in sc if x["grp"] == "TEST"]
print(f"  window {WIN}-to-1 sessions, baseline {BASE} before that, "
      f"min {MIN_TOT:.0f} contracts")
print(f"  scored: DOWN {len(P)}   CTRL {len(C)}   TEST {len(T)}")
if P:
    print(f"  nearest-expiry DTE at anchor: DOWN med {st.median([x['dte'] for x in P]):.0f}"
          f"   expiries used med {st.median([x['nexp'] for x in P]):.0f}")

print(f"\n  CONFUSION MATRIX - fires when new >= threshold")
print(f"    {'thr':>4}{'TP':>5}{'FN':>5}{'FP':>5}{'TN':>5}"
      f"{'recall':>8}{'spec':>7}{'prec':>7}{'LR+':>7}")
print("    " + "-" * 58)
for thr in (1, 2, 3, 4, 5, 6, 8, 10):
    tp = sum(1 for x in P if x["new"] >= thr); fn = len(P) - tp
    fp = sum(1 for x in C if x["new"] >= thr); tn = len(C) - fp
    if tp + fp == 0:
        continue
    rec = tp / len(P); spec = tn / len(C)
    lr = rec / (1 - spec) if spec < 1 else float("inf")
    print(f"    {thr:>4}{tp:>5}{fn:>5}{fp:>5}{tn:>5}{rec:>8.2f}{spec:>7.2f}"
          f"{tp/(tp+fp):>7.2f}{lr:>7.2f}")

for f, lbl in (("new", "new strikes"), ("act", "active strikes"),
               ("share", "new / traded"), ("mvoi", "max vol/OI")):
    p = sorted(x[f] for x in P); c = sorted(x[f] for x in C)
    if not p or not c:
        continue
    print(f"  {lbl:<16} DOWN med {p[len(p)//2]:>7.2f} q3 {p[3*len(p)//4]:>7.2f}"
          f"     CTRL med {c[len(c)//2]:>7.2f} q3 {c[3*len(c)//4]:>7.2f}")


def pct(vals, v):
    vals = sorted(vals)
    return 100.0 * sum(1 for x in vals if x < v) / len(vals)


if T:
    print(f"\n  GOOG / INTC against the reference")
    print(f"    {'':<6}{'feature':<16}{'value':>13}{'%ile CRASH':>12}{'%ile QUIET':>12}")
    print("    " + "-" * 59)
    for x in sorted(T, key=lambda z: z["sym"]):
        print(f"    {x['sym']:<6}nearest DTE {x['dte']}, expiries used {x['nexp']},"
              f" strikes traded {x['traded']}")
        for f, lbl in (("new", "new strikes"), ("act", "active strikes"),
                       ("share", "new / traded"), ("prem", "premium $"),
                       ("mvoi", "max vol/OI")):
            v = x[f]
            sv = f"{v:,.2f}" if f in ("share", "mvoi") else f"{v:,.0f}"
            print(f"    {'':<6}{lbl:<16}{sv:>13}"
                  f"{pct([y[f] for y in P], v):>11.0f}%"
                  f"{pct([y[f] for y in C], v):>11.0f}%")
        print()
