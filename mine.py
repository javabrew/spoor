"""Data mining with the multiple-comparison correction built in.

The user: "run some data mining and find the unknown property." Right method
for a pattern nobody can specify - but with ~25 cases against ~25 controls and
dozens of features, SOMETHING will separate them whether or not anything is
there. So the correction is not an afterthought here, it is the test.

THE TEST IS ON THE MAXIMUM STATISTIC. Shuffle the case/control labels,
recompute EVERY feature, take the best AUC, repeat 2,000 times. That builds the
null distribution of "the best of N features found by mining noise". Our best
feature has to beat that distribution, not 0.5. Reporting a single feature's
p-value after searching 80 of them is how a project convinces itself.

Also reported: how many features clear their individual luck band, against how
many chance alone delivers. If 80 features yield 4 hits where 4 are expected,
the answer is nothing, regardless of how good the top one looks.

FEATURES ARE TRACES, NOT AGGREGATES. The user, for the third time: "we need
NOT to concentrate on averages and aggregates but rather find a trace i.e.
spoor." A sum over a fortnight cannot tell one $2m print from twenty $100k
ones, and those are different animals. So every feature here is an EXTREME or a
SEQUENCE - the single most unusual thing that happened, and where and when it
happened - never a total.

    biggest wake-up    max over contract-days of  volume / that contract's
                       own earlier median. One strike coming alive.
    its size           dollars in that single contract-day
    its wing           put or call
    its moneyness      how far OTM the biggest trace sat
    its timing         sessions before the release
    longest run        consecutive days the SAME contract kept trading
    biggest OI jump    largest one-day OI gain on one strike, vs chain median
    zero-to-live       contracts silent early, loud late - counted as events
    day concentration  the single largest contract-day as a share of the span

Usage:  python3.12 study/spoor/mine.py cases.csv controls.csv
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, math, pathlib, random, statistics as st, sys
from collections import defaultdict

H = pathlib.Path(SPOOR_HOME)
BANDS = ((0.0, 0.05, "a0005"), (0.05, 0.10, "b0510"),
         (0.10, 0.20, "c1020"), (0.20, 9.0, "d20up"))


def load(path, tag):
    rows = list(csv.DictReader(open(path)))
    cases = defaultdict(lambda: defaultdict(list))
    meta = {}
    for r in rows:
        k = (r["sym"], r["anchor"])
        meta[k] = (float(r["gap"]), float(r["spot"]), r["pre_end"])
        try:
            v = float(r["volume"] or 0); oi = float(r["open_interest"] or 0)
            c = float(r["close"] or 0); s = float(r["strike"])
            iv = float(r["iv"]) if r["iv"] else None
        except (TypeError, ValueError):
            continue
        if r["date"] > r["pre_end"]:
            continue
        cases[k][(r["side"], r["expiry"], s)].append((r["date"], v, oi, c, iv))
    out = []
    for k, case in cases.items():
        gap, spot, pre = meta[k]
        f = feats(case, spot)
        if f:
            f["_sym"] = k[0]; f["_tag"] = tag; f["_gap"] = gap
            out.append(f)
    return out


def feats(case, spot):
    days = sorted({d for ser in case.values() for d, *_ in ser})
    if len(days) < 8:
        return None
    half = len(days) // 2
    early, late = days[:half], days[half:]
    eset, lset = set(early), set(late)
    dayix = {d: i for i, d in enumerate(days)}
    nd = len(days)

    traces = []          # (ratio, premium, side, moneyness, sessions_before)
    runs = []            # longest consecutive-day streak per contract
    oijumps = []         # one-day OI gains
    z2l = {"P": 0, "C": 0}
    daycell = []         # every contract-day's premium, to find the single biggest
    oilevels = []
    for (sd, exp, k), ser in case.items():
        m = (spot - k) / spot if sd == "P" else (k - spot) / spot
        if m <= 0:
            continue
        ser.sort()
        byday = {d: (v, oi, c) for d, v, oi, c, iv in ser}
        ev = [byday[d][0] for d in early if d in byday]
        base = st.median([x for x in ev if x > 0]) if any(x > 0 for x in ev) else 0.0
        lv = sum(byday[d][0] for d in late if d in byday)
        if base == 0 and lv > 0:
            z2l[sd] += 1
        run = cur = 0
        prev_oi = None
        for d in days:
            if d not in byday:
                cur = 0
                continue
            v, oi, c = byday[d]
            if v > 0:
                cur += 1; run = max(run, cur)
                prem = v * c * 100
                daycell.append(prem)
                if d in lset:
                    r = (v / base) if base > 0 else (v if v > 0 else 0.0)
                    traces.append((r, prem, sd, m, nd - 1 - dayix[d]))
            else:
                cur = 0
            if oi > 0:
                oilevels.append(oi)
                if prev_oi is not None and oi - prev_oi > 0:
                    oijumps.append((oi - prev_oi, sd, m))
                prev_oi = oi
        runs.append(run)
    if not traces or not daycell:
        return None
    traces.sort(reverse=True)
    top = traces[0]
    bigd = max(daycell); totd = sum(daycell)
    oimed = st.median(oilevels) if oilevels else 1.0
    oijumps.sort(reverse=True)
    oj = oijumps[0] if oijumps else (0.0, "P", 0.0)
    byprem = sorted(traces, key=lambda t: -t[1])[0]
    out = dict(
        trace_ratio=top[0],
        trace_ratio_prem=top[1],
        trace_ratio_isput=1.0 if top[2] == "P" else 0.0,
        trace_ratio_mny=top[3],
        trace_ratio_lead=float(top[4]),
        trace_big_prem=byprem[1],
        trace_big_isput=1.0 if byprem[2] == "P" else 0.0,
        trace_big_mny=byprem[3],
        trace_big_lead=float(byprem[4]),
        n_trace_3x=float(sum(1 for t in traces if t[0] >= 3)),
        n_trace_10x=float(sum(1 for t in traces if t[0] >= 10)),
        n_trace_3x_put=float(sum(1 for t in traces if t[0] >= 3 and t[2] == "P")),
        n_trace_3x_call=float(sum(1 for t in traces if t[0] >= 3 and t[2] == "C")),
        max_run=float(max(runs) if runs else 0),
        oi_jump=oj[0] / oimed if oimed > 0 else 0.0,
        oi_jump_isput=1.0 if oj[1] == "P" else 0.0,
        oi_jump_mny=oj[2],
        z2l_put=float(z2l["P"]),
        z2l_call=float(z2l["C"]),
        z2l_tilt=float(z2l["P"] - z2l["C"]),
        bigday_share=bigd / totd if totd > 0 else 0.0,
        bigday_prem=bigd,
    )
    # the deepest trace that was still meaningfully sized
    deep = [t for t in traces if t[1] >= 10000]
    out["deepest_sized_trace"] = max((t[3] for t in deep), default=0.0)
    out["deepest_isput"] = 1.0 if deep and max(deep, key=lambda t: t[3])[2] == "P" else 0.0
    return out


def auc(a, b):
    a2 = sorted(a); t = 0.0
    for z in b:
        l = bisect.bisect_left(a2, z); r = bisect.bisect_right(a2, z)
        t += (len(a2) - r) + 0.5 * (r - l)
    return t / (len(a) * len(b))


def main():
    cs = load(H / sys.argv[1], "CASE")
    ct = load(H / sys.argv[2], "CTRL")
    na, nb = len(cs), len(ct)
    base = na / (na + nb)
    print(f"  {na} cases, {nb} controls   base rate {base:.1%}")
    names = [k for k in cs[0] if not k.startswith("_")]
    allr = cs + ct
    names = [n for n in names if len({r[n] for r in allr}) > 3]
    print(f"  {len(names)} trace features with variation\n")
    print(f"  THE OBJECTIVE IS PRECISION AT THE TOP, NOT RANKING THE WHOLE SET.")
    print(f"  'distil m << N that would be correct gapped with high probability'")
    print(f"  so a feature is judged by how pure its TOP k is, not by AUC.\n")
    rnd0 = random.Random(99)
    KS = (5, 8, 12)

    # TIES MUST BREAK AT RANDOM, NOT BY POSITION. Python's sort is stable and
    # cases occupy the first rows of the array, so a tie block handed every top
    # slot to a case. trace_ratio_lead has 57 of 92 observations tied at zero -
    # it scored a perfect 12/12 purely from list order, and the permutation did
    # not catch it because the bias survives label shuffling.
    tiebreak = [rnd0.random() for _ in range(len(allr))]

    def prec_at(vals, lab, k, hi=True):
        o = sorted(zip(vals, tiebreak, lab),
                   key=lambda z: (-z[0] if hi else z[0], z[1]))
        return sum(1 for _, _, l in o[:k] if l) / k

    lab = [True] * na + [False] * nb
    res = []
    for n in names:
        v = [r[n] for r in allr]
        for hi in (True, False):
            for k in KS:
                res.append((prec_at(v, lab, k, hi), k, n,
                            "high" if hi else "low"))
    res.sort(reverse=True)
    print(f"  {'feature':<24}{'end':>6}{'k':>4}{'gappers in top k':>19}"
          f"{'vs chance':>11}")
    seen = set()
    for pr, k, n, hi in res[:14]:
        if (n, hi) in seen:
            continue
        seen.add((n, hi))
        print(f"  {n:<24}{hi:>6}{k:>4}{int(pr*k):>12}/{k:<6}"
              f"{base*k:>10.1f}")
    # MAX-STATISTIC over every (feature, end, k) combination
    rnd = random.Random(17); nulls = []
    for _ in range(2000):
        rnd.shuffle(lab)
        mx = 0.0
        for n in names:
            v = [r[n] for r in allr]
            for hi in (True, False):
                for k in KS:
                    mx = max(mx, prec_at(v, lab, k, hi))
        nulls.append(mx)
    nulls.sort()
    obs = res[0][0]
    p = sum(1 for x in nulls if x >= obs) / len(nulls)
    print(f"\n  MAX-STATISTIC TEST over {len(names)}x2x{len(KS)} combinations")
    print(f"    best observed precision   {obs:.0%}")
    print(f"    best from shuffled labels {nulls[len(nulls)//2]:.0%} median, "
          f"{nulls[int(.95*len(nulls))]:.0%} at the 95th")
    print(f"    p = {p:.3f}  ->  "
          f"{'WORTH A REAL TEST' if p < 0.05 else 'consistent with mining noise'}")
    print(f"\n  note: with {na} cases and {nb} controls, picking k={KS[0]} at random")
    print(f"  gives {base*KS[0]:.1f} gappers. A perfect {KS[0]}/{KS[0]} is the bar worth caring")
    print(f"  about, and even that needs fresh cases before it means anything.")


main()
