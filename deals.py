"""TAKEOVERS, isolated. The one segment never separated from the rest.

Deals are 37% of the AMBUSH_UP arm and have been pooled with everything else
in all twenty-two direction tests. They are also the cleanest mechanism in the
field: a known buyer, a known date, a known direction and a fixed premium -
rather than a diffuse repricing that may reverse.

NO CONTROL ARM IS NEEDED, which sidesteps the circularity that invalidated
most of this project ([[control-arm-not-independent]]). Both arms here are UP
gaps; only one has an 8-K item 1.01 behind it. Every feature is a WITHIN-CASE
ratio to the same case's own baseline, so busyness cancels too.

Expected hit rate from the literature is ~18% of takeovers, so in 51 deal
cases roughly nine would show anything. This can find a large effect and will
miss a moderate one. Stated before running, not after.

Spans: measurement 1..7, baseline 8..17 (spoor-vocabulary).
"""
import csv, json, math, pathlib, random, statistics as st
from collections import defaultdict
from datetime import date, timedelta

MEAS_LO, MEAS_HI, BASE_LO, BASE_HI = 1, 7, 8, 17
fil = json.loads(pathlib.Path("data/filings.json").read_text())
items = defaultdict(set)
for s, rr in fil.items():
    if isinstance(rr, list):
        for row in rr:
            if len(row) >= 3 and row[2] and str(row[0]).startswith("8-K"):
                for it in str(row[1] or "").split(","):
                    it = it.strip()
                    if it:
                        items[(s, row[2])].add(it)


def is_deal(sym, anch, pad=4):
    a = date.fromisoformat(anch)
    return any("1.01" in items.get((sym, (a + timedelta(days=d)).isoformat()), ())
               for d in range(-pad, 1))


def f(x, d=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


W = defaultdict(lambda: defaultdict(lambda: {"p": 0.0, "a": 0.0, "t": 0.0, "n": 0,
                                             "iv": 0.0, "otm": 0.0}))
grp = {}; gap = {}
for r in csv.DictReader(open("panel_signed.csv")):
    sd = r["side"]
    if sd not in ("P", "C"):
        continue
    sb = int(r["sessions_before"])
    win = "m" if MEAS_LO <= sb <= MEAS_HI else ("b" if BASE_LO <= sb <= BASE_HI else None)
    if win is None:
        continue
    v, c = f(r["volume"]), f(r["close"])
    if v <= 0 or c <= 0:
        continue
    S, K, iv = f(r["spot"]), f(r["strike"]), f(r["iv"])
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]; gap[k] = f(r["gap"])
    d = W[k][(sd, win)]; p = v * c * 100
    d["p"] += p; d["a"] += f(r["ask_volume"]); d["t"] += f(r["ask_volume"]) + f(r["bid_volume"])
    d["n"] += 1
    if 0.03 < iv < 6:
        d["iv"] += p * iv
    if S > 0:
        d["otm"] += p * ((K / S - 1) if sd == "C" else (1 - K / S))

F = {}
for k, w in W.items():
    if grp[k] != "AMBUSH_UP":
        continue
    need = [("C", "m"), ("C", "b"), ("P", "m"), ("P", "b")]
    if not all(w[q]["p"] > 0 and w[q]["t"] > 0 and w[q]["n"] > 0 for q in need):
        continue
    cm, cb, pm, pb = w[("C", "m")], w[("C", "b")], w[("P", "m")], w[("P", "b")]
    F[k] = dict(
        call_ramp=math.log(cm["p"] / cb["p"]),
        call_clip=math.log((cm["p"] / cm["n"]) / (cb["p"] / cb["n"])),
        call_ask=cm["a"] / cm["t"] - cb["a"] / cb["t"],
        call_iv=(cm["iv"] / cm["p"]) / (cb["iv"] / cb["p"]) if cb["iv"] > 0 else None,
        call_otm=cm["otm"] / cm["p"] - cb["otm"] / cb["p"],
        put_ramp=math.log(pm["p"] / pb["p"]),
        tilt=math.log(cm["p"] / cb["p"]) - math.log(pm["p"] / pb["p"]),
        deal=is_deal(*k), gap=gap[k])

D = [k for k in F if F[k]["deal"]]; N = [k for k in F if not F[k]["deal"]]
print("  AMBUSH_UP only. %d cases with both wings in both spans." % len(F))
print("  %d DEAL (8-K item 1.01) vs %d non-deal\n" % (len(D), len(N)))
print("  median gap: deals %+.1f%%   non-deals %+.1f%%"
      % (st.median([F[k]["gap"] for k in D]), st.median([F[k]["gap"] for k in N])))


def boot(key, nb=6000, seed=5):
    A = [k for k in D if F[k].get(key) is not None]
    B = [k for k in N if F[k].get(key) is not None]
    if len(A) < 10 or len(B) < 10:
        return None
    rnd = random.Random(seed); o = []
    for _ in range(nb):
        o.append(st.median([F[A[rnd.randrange(len(A))]][key] for _ in A])
                 - st.median([F[B[rnd.randrange(len(B))]][key] for _ in B]))
    o.sort()
    return (st.median([F[k][key] for k in A]), st.median([F[k][key] for k in B]),
            o[int(.025 * nb)], o[int(.975 * nb)], len(A), len(B))


print("\n  WITHIN-CASE, measurement span vs the SAME case's baseline")
print("    %-22s%10s%12s%22s" % ("feature", "DEALS", "non-deals", "difference 95% CI"))
LAB = {"call_ramp": "call premium ramp", "call_clip": "call clip size ramp",
       "call_ask": "call ask share lift", "call_iv": "call IV / own baseline",
       "call_otm": "call strike distance", "put_ramp": "put premium ramp",
       "tilt": "call ramp MINUS put ramp"}
hits = []
for key in ("call_ramp", "call_clip", "call_ask", "call_iv", "call_otm", "put_ramp", "tilt"):
    r = boot(key)
    if not r:
        continue
    a, b, lo, hi, na, nb_ = r
    sep = lo > 0 or hi < 0
    hits.append((key, sep))
    print("    %-22s%10.3f%12.3f   [%+.3f, %+.3f]%s"
          % (LAB[key], a, b, lo, hi, "   SEPARATES" if sep else ""))

print("\n  THE TAIL - the literature says ~18%% of takeovers, not the median.")
print("  So: how many DEAL cases sit in the top decile of the non-deal distribution?")
for key in ("call_ramp", "call_clip", "tilt"):
    B = sorted(F[k][key] for k in N if F[k].get(key) is not None)
    if len(B) < 20:
        continue
    cut = B[int(0.90 * len(B))]
    nd = sum(1 for k in D if F[k].get(key) is not None and F[k][key] >= cut)
    tot = sum(1 for k in D if F[k].get(key) is not None)
    rnd = random.Random(11); o = []
    for _ in range(6000):
        s = [D[rnd.randrange(len(D))] for _ in D]
        o.append(sum(1 for k in s if F[k].get(key) is not None and F[k][key] >= cut) / tot)
    o.sort()
    print("    %-22s%3d of %d deals (%.0f%%) above the non-deal 90th pct   95%% CI [%.0f%%, %.0f%%]%s"
          % (LAB[key], nd, tot, 100 * nd / tot, 100 * o[150], 100 * o[5849],
             "   ABOVE 10%" if o[150] > 0.10 else ""))
