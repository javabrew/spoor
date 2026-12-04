"""DEEP OTM OUTRIGHT PUT BUYING - the one measure where the sign is DETERMINED.

The user: "Nobody sells a 20%-OTM put for pennies. That's the idea!"

Correct, and it is the only place in this project where we do not have to guess
who initiated. Selling a 20% OTM put collects a few cents against the risk of
the stock halving - nobody runs that as a strategy. So volume there is customer
BUYING with a maker on the other side because they must quote. No Lee-Ready, no
bid/ask inference, no 49% coin flip.

THE ONE REAL EXCEPTION IS THE SPREAD SHORT LEG. Buying a 10% put and selling
the 20% put to cheapen it is the standard way to buy protection, and that puts
genuine customer SELLING at the deep strike. It is screenable, because a spread
leaves a signature: comparable volume at two strikes, same session, same expiry.

    DEEP      strike <= (1 - DEEPPCT) x spot that day
    OUTRIGHT  no nearer-strike put in the same expiry that session with
              volume within a factor of SPREADTOL
    -> sign determined: customer bought

Reported per case against its pair-matched control. Nothing is fitted; DEEPPCT
and SPREADTOL are swept and the whole surface shown, because one cell is how
this project has fooled itself twice tonight.

Usage:  python3.12 study/spoor/deepput.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, json, math, pathlib, random, statistics as st
from collections import defaultdict

H = pathlib.Path(SPOOR_HOME)


def load(path, tag):
    byc = defaultdict(lambda: defaultdict(list))
    meta = {}
    for r in csv.DictReader(open(path)):
        k = (r["sym"], r["anchor"])
        meta[k] = (float(r["gap"]), r["pre_end"])
        try:
            v = float(r["volume"] or 0); s = float(r["strike"])
            c = float(r["close"] or 0)
        except (TypeError, ValueError):
            continue
        if r["date"] > r["pre_end"] or v <= 0 or c <= 0:
            continue
        byc[k][(r["date"], r["expiry"])].append((r["side"], s, v, c))
    return [dict(sym=k[0], anchor=k[1], tag=tag, gap=meta[k][0],
                 cells=cells) for k, cells in byc.items()]


def deep_outright(case, eq, deeppct, spreadtol):
    """premium in deep OTM puts with no matching nearer-strike put that session"""
    sp = eq.get(case["sym"]) or {}
    tot = 0.0; n = 0; strikes = set(); days = set()
    for (d, exp), legs in case["cells"].items():
        s0 = sp.get(d)
        if not s0:
            continue
        puts = [(k, v, c) for sd, k, v, c in legs if sd == "P"]
        if not puts:
            continue
        deep = [(k, v, c) for k, v, c in puts if k <= s0 * (1 - deeppct)]
        near = [(k, v) for k, v, c in puts if k > s0 * (1 - deeppct)]
        for k, v, c in deep:
            # a spread leg has a comparable nearer-strike partner that session
            partner = any(min(v, nv) / max(v, nv) >= spreadtol for _, nv in near)
            if partner:
                continue
            tot += v * c * 100
            n += 1
            strikes.add((exp, k))
            days.add(d)
    return tot, n, len(strikes), len(days)


def main():
    eq = json.loads((H / "broad_daily.json").read_text())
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
    pool = [x for x in ct if x["prem"] > 0]
    pairs = []
    for c in sorted([x for x in cs if x["prem"] > 0], key=lambda z: z["prem"]):
        if not pool:
            break
        m = min(pool, key=lambda z: abs(math.log(z["prem"]) - math.log(c["prem"])))
        pool.remove(m); pairs.append((c, m))
    print(f"  {len(pairs)} liquidity-matched pairs\n")
    print(f"  Deep OTM OUTRIGHT put premium, spread legs screened out.")
    print(f"  Scaled by the case's own option premium/day so size cancels.\n")
    print(f"  {'deep':<7}{'tol':>5}{'  CASES  median':>18}{'  CTRL   median':>18}"
          f"{'cases>ctrl':>12}{'sign p':>9}")
    for deeppct in (0.10, 0.15, 0.20):
        for tol in (0.5, 0.8):
            a, b, wins, n = [], [], 0, 0
            for c, m in pairs:
                ta = deep_outright(c, eq, deeppct, tol)[0] / max(c["prem"], 1)
                tb = deep_outright(m, eq, deeppct, tol)[0] / max(m["prem"], 1)
                a.append(ta); b.append(tb)
                if ta != tb:
                    n += 1
                    wins += ta > tb
            p = (sum(math.comb(n, i) for i in range(wins, n + 1)) / 2 ** n) if n else 1.0
            print(f"  {deeppct:<7.0%}{tol:>5.1f}{st.median(a):>18.3f}"
                  f"{st.median(b):>18.3f}{wins:>7}/{n:<4}{p:>9.3f}")
    print(f"\n  CASE DETAIL at 15% deep, tol 0.8")
    print(f"  {'sym':<7}{'gap':>8}{'deep$/day':>12}{'n':>4}{'strikes':>8}{'days':>6}"
          f"   | {'control':<7}{'deep$/day':>12}")
    for c, m in sorted(pairs, key=lambda z: z[0]["gap"]):
        ta, na, ka, da = deep_outright(c, eq, 0.15, 0.8)
        tb = deep_outright(m, eq, 0.15, 0.8)[0]
        print(f"  {c['sym']:<7}{c['gap']:>+7.1f}%{ta/max(c['prem'],1):>12.2f}"
              f"{na:>4}{ka:>8}{da:>6}   | {m['sym']:<7}"
              f"{tb/max(m['prem'],1):>12.2f}")


main()
