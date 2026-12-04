"""H: the active strikes TRACK the underlying, rather than defending a level.

The user: "may be concentrated in several contracts further OTM with strikes
moving with the price."

That is the first properly distinctive hypothesis in this project. A hedger
protects a PRICE LEVEL and sits at a fixed strike - if they bought the 90 put
they still hold the 90 put next week. Someone accumulating leverage holds a
constant DISTANCE from spot and follows the stock, so their active strikes move
as the underlying does. Same volume, different signature.

MEASURED AS A SLOPE, not a correlation. Regress each session's volume-weighted
active strike on that session's spot across the pre-event span:

    slope ~ 1.0   strikes follow the stock one for one   (tracking)
    slope ~ 0.0   strikes stay put while spot moves      (fixed level)

A correlation would be misleading because the OTM filter creates mechanical
tracking: when spot falls, strikes that were at the money become in the money
and leave the OTM set, dragging the weighted average down on its own. The slope
makes the size of that effect visible rather than hiding it, and the control
arm measures it directly - whatever slope the controls show IS the mechanical
floor, since they are the same universe with no event behind them.

ARMS ARE PAIR-MATCHED ON LIQUIDITY. The unmatched run had controls carrying 3x
the option premium of cases (median $125,777 vs $44,520, AUC 0.329), so every
activity feature separated them for that reason alone.

Usage:  python3.12 study/spoor/track.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, math, pathlib, random, statistics as st
from collections import defaultdict

H = pathlib.Path(SPOOR_HOME)


def load(path, tag):
    rows = list(csv.DictReader(open(path)))
    byc = defaultdict(lambda: defaultdict(list))
    meta = {}
    for r in rows:
        k = (r["sym"], r["anchor"])
        meta[k] = (float(r["gap"]), float(r["spot"]), r["pre_end"])
        try:
            v = float(r["volume"] or 0); s = float(r["strike"])
            c = float(r["close"] or 0)
        except (TypeError, ValueError):
            continue
        if r["date"] > r["pre_end"] or v <= 0 or c <= 0:
            continue
        byc[k][r["date"]].append((r["side"], s, v, c))
    out = []
    for k, days in byc.items():
        gap, spot, pre = meta[k]
        out.append(dict(sym=k[0], anchor=k[1], tag=tag, gap=gap,
                        spot0=spot, days=days))
    return out


def spot_path(case, eq):
    """the underlying's close per session, from the equity file"""
    s = eq.get(case["sym"]) or {}
    return {d: s[d] for d in case["days"] if d in s}


def slope(xs, ys):
    if len(xs) < 5:
        return None
    mx, my = st.mean(xs), st.mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx


def feats(case, sp):
    out = {}
    for side in "PC":
        vws, spots, mnys, nstr = [], [], [], []
        for d, legs in sorted(case["days"].items()):
            if d not in sp:
                continue
            s0 = sp[d]
            # NO OTM FILTER. Re-selecting OTM strikes each session forced the
            # strike set to follow spot mechanically - controls scored 0.976,
            # saturating the measure. With every strike included, nothing makes
            # the weighted strike move except traders choosing different ones.
            sel = [(k, v) for sd, k, v, c in legs if sd == side]
            tv = sum(v for _, v in sel)
            if tv <= 0:
                continue
            vws.append(sum(k * v for k, v in sel) / tv)
            spots.append(s0)
            mnys.append(abs(vws[-1] - s0) / s0)
            nstr.append(len({k for k, _ in sel}))
        if len(vws) < 5:
            out[f"{side}_slope"] = None
            out[f"{side}_mnysd"] = None
            out[f"{side}_nstr"] = None
            continue
        out[f"{side}_slope"] = slope(spots, vws)
        out[f"{side}_mnysd"] = st.pstdev(mnys)
        out[f"{side}_nstr"] = st.median(nstr)
    return out


def main():
    eqraw = __import__("json").loads((H / "broad_daily.json").read_text())
    cs = load(H / "cand25.csv", "CASE")
    ct = load(H / "ctrl_detail.csv", "CTRL")
    prem = {}
    for f in ("surprise.csv", "ctrl_cases.csv"):
        for r in csv.DictReader(open(H / f)):
            if r["sym"] == "sym":
                continue
            prem[(r["sym"], r["anchor"])] = float(r["prem_per_day"])
    for x in cs + ct:
        x["prem"] = prem.get((x["sym"], x["anchor"]), 0.0)
    # PAIR-MATCH on premium per day, nearest in log space, without replacement
    pool = [x for x in ct if x["prem"] > 0]
    pairs = []
    for c in sorted([x for x in cs if x["prem"] > 0],
                    key=lambda z: z["prem"]):
        if not pool:
            break
        m = min(pool, key=lambda z: abs(math.log(z["prem"]) - math.log(c["prem"])))
        pool.remove(m); pairs.append((c, m))
    print(f"  {len(pairs)} matched pairs")
    a = [c["prem"] for c, _ in pairs]; b = [m["prem"] for _, m in pairs]
    print(f"  premium/day  cases median ${st.median(a):,.0f}   "
          f"controls median ${st.median(b):,.0f}")
    A = sorted(a); t = 0.0
    for z in b:
        l = bisect.bisect_left(A, z); r = bisect.bisect_right(A, z)
        t += (len(A) - r) + 0.5 * (r - l)
    print(f"  AUC(premium) = {t/(len(a)*len(b)):.3f}   (0.5 = matched)\n")
    rows = []
    for c, m in pairs:
        for x, tag in ((c, "CASE"), (m, "CTRL")):
            sp = spot_path(x, eqraw)
            if len(sp) < 5:
                continue
            f = feats(x, sp)
            f.update(tag=tag, sym=x["sym"], gap=x["gap"])
            rows.append(f)
    CS = [r for r in rows if r["tag"] == "CASE"]
    CT = [r for r in rows if r["tag"] == "CTRL"]
    print(f"  THE TEST: do the active strikes TRACK the stock?")
    print(f"  slope of volume-weighted strike on spot. 1.0 = follows, 0 = fixed\n")
    print(f"  {'':<22}{'CASES':>18}{'CONTROLS':>18}")
    for f, lbl in (("P_slope", "put strike slope"),
                   ("C_slope", "call strike slope"),
                   ("P_mnysd", "put moneyness sd"),
                   ("C_mnysd", "call moneyness sd"),
                   ("P_nstr", "put strikes/day"),
                   ("C_nstr", "call strikes/day")):
        va = [r[f] for r in CS if r.get(f) is not None]
        vb = [r[f] for r in CT if r.get(f) is not None]
        if len(va) < 5 or len(vb) < 5:
            print(f"  {lbl:<22}{'thin':>18}{'thin':>18}")
            continue
        print(f"  {lbl:<22}{st.median(va):>11.3f} (n{len(va)})"
              f"{st.median(vb):>11.3f} (n{len(vb)})")
    print(f"\n  the CONTROL slope is the mechanical floor - same universe,")
    print(f"  same OTM filter, no event. Cases must beat it, not beat zero.")


main()
