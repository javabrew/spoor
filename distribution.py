"""Does the flag shift the OUTCOME DISTRIBUTION of a cheap call, or not?

The user's point, which reframes the whole test: "downside is 100% but the 0.4
call may also just rise to 0.8 for natural reasons."

Both halves matter.  The downside is not the full premium if you trade with a
stop - it is whatever your exit discipline is.  And the upside is not the deal:
a cheap out-of-the-money call doubles fairly often on nothing but the stock
drifting and a little vol.

But that baseline is already in the price.  A 0.40 call costs 0.40 BECAUSE it
sometimes doubles for ordinary reasons; there is no edge in convexity paying
off occasionally.  So the question is not "did the flagged contract pay" - it
is whether the flag SHIFTS the distribution relative to an identical contract
with nothing behind it.

    control windows  ->  the "natural reasons" baseline, no deal, no news
    pre windows      ->  the same contracts with something behind them

Everything is measured strictly INSIDE the window, entry at session 20 and
tracked to session 1, so the announcement itself never touches it.  A contract
that doubles here doubled before any news existed.

This is more sensitive than any threshold test, because it uses the whole
distribution rather than asking whether one statistic cleared a line.

Usage:  python3.12 study/spoor/distribution.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv
import pathlib
import statistics
from collections import defaultdict

PANEL = pathlib.Path(_os.path.join(SPOOR_HOME, "panel.csv"))
CHEAP = (0.15, 1.00)


def load():
    rows = []
    with PANEL.open() as f:
        for r in csv.DictReader(f):
            r["close"] = float(r["close"] or 0)
            r["volume"] = float(r["volume"] or 0)
            r["moneyness"] = float(r["moneyness"] or 0)
            r["sessions_before"] = int(r["sessions_before"])
            rows.append(r)
    return rows


def paths(rows):
    """{(sym, window, contract): [(session, close, volume)] inside 20..1}"""
    out = defaultdict(list)
    for r in rows:
        if 1 <= r["sessions_before"] <= 20:
            out[(r["sym"], r["window"], r["contract"])].append(
                (r["sessions_before"], r["close"], r["volume"]))
    for k in out:
        out[k].sort(key=lambda t: -t[0])          # oldest first
    return out


def pct(v, q):
    return statistics.quantiles(v, n=100)[q - 1] if len(v) > 2 else float("nan")


def main():
    if not PANEL.exists():
        raise SystemExit("no panel")
    P = paths(load())
    buckets = defaultdict(list)
    for (sym, window, con), seq in P.items():
        seq = [(s, c, v) for s, c, v in seq if c > 0]
        if len(seq) < 8:
            continue
        entry = seq[0][1]
        if not (CHEAP[0] <= entry <= CHEAP[1]):
            continue
        closes = [c for _, c, _ in seq]
        buckets[window].append({
            "sym": sym,
            "entry": entry,
            "peak": max(closes) / entry,
            "final": closes[-1] / entry,
            "trough": min(closes) / entry,
            "vol20": sum(v for _, _, v in seq),
        })

    print(f"cheap calls ({CHEAP[0]}-{CHEAP[1]}), entry at session 20, tracked to "
          f"session 1 - ANNOUNCEMENT EXCLUDED\n")
    print(f"  {'window':<8}{'n':>6}{'P(2x)':>8}{'P(1.5x)':>9}{'P(half)':>9}"
          f"{'med peak':>10}{'med final':>11}{'90th peak':>11}")
    print("  " + "-" * 64)
    for window in ("pre", "ctrl"):
        b = buckets.get(window, [])
        if not b:
            continue
        pk = [x["peak"] for x in b]
        fn = [x["final"] for x in b]
        tr = [x["trough"] for x in b]
        print(f"  {window:<8}{len(b):>6}"
              f"{sum(1 for x in pk if x >= 2) / len(pk):>8.0%}"
              f"{sum(1 for x in pk if x >= 1.5) / len(pk):>9.0%}"
              f"{sum(1 for x in tr if x <= 0.5) / len(tr):>9.0%}"
              f"{statistics.median(pk):>10.2f}{statistics.median(fn):>11.2f}"
              f"{pct(pk, 90):>11.2f}")

    a, b = buckets.get("pre", []), buckets.get("ctrl", [])
    if a and b:
        pa = [x["peak"] for x in a]
        pb = [x["peak"] for x in b]
        print(f"\n  P(reaches 2x before any news):  pre {sum(1 for x in pa if x>=2)/len(pa):.1%}"
              f"   ctrl {sum(1 for x in pb if x>=2)/len(pb):.1%}")
        print(f"  median peak multiple:           pre {statistics.median(pa):.2f}"
              f"   ctrl {statistics.median(pb):.2f}")
        print("\n  Equal rows mean the flag decorates a distribution the market")
        print("  has already priced.  A shift means the drift trade has something.")

        # does it survive dropping any one name
        names = sorted({x["sym"] for x in a})
        worst = None
        for s in names:
            aa = [x["peak"] for x in a if x["sym"] != s]
            if len(aa) < 10:
                continue
            r = sum(1 for x in aa if x >= 2) / len(aa)
            if worst is None or r < worst[1]:
                worst = (s, r)
        if worst:
            print(f"\n  leave-one-out worst case: without {worst[0]}, "
                  f"P(2x) = {worst[1]:.1%}")


if __name__ == "__main__":
    main()
