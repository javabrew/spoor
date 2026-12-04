"""Is the ramp PUT-led, and does unusualness point DOWN? Unscheduled pool.

The user's prediction: LEVEL of put buying -> less decline (protective
programme), UNUSUALNESS for that name -> decline (the spoor). On the earnings
pool both came out flat. Earnings is the wrong cell: the date is public, so put
buying there is scheduled hedging.

Here the same split on the AMBUSH pool, where the within-case ramp appeared.
Limitation stated up front: CTRL gap is 0.0% by construction and AMBUSH gaps
are all >=15%, so the outcome is near-binary and the quintile-vs-gap test
cannot run. What CAN run: whether the ramp is PUT-led or symmetric, and
whether put unusualness separates DOWN from UP.
"""
import csv, random, statistics as st, sys
from collections import defaultdict

PANEL = sys.argv[1] if len(sys.argv) > 1 else "panel_signed.csv"
BASE_LO, BASE_HI, NEAR = 11, 20, 3


def f(x, d=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


prem = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))   # case->side->sb->$
ask = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))            # case->side->[ask,tot]
grp = {}
for r in csv.DictReader(open(PANEL)):
    sb = int(r["sessions_before"])
    if sb < 1 or sb > BASE_HI:
        continue
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
    v, c = f(r["volume"]), f(r["close"])
    if v > 0 and c > 0:
        prem[k][r["side"]][sb] += v * c * 100
    if sb <= NEAR:
        a, b = f(r["ask_volume"], -1), f(r["bid_volume"], -1)
        if a >= 0 and b >= 0 and a + b > 0:
            ask[k][r["side"]][0] += a; ask[k][r["side"]][1] += a + b

out = {}
for k, bysd in prem.items():
    rec = {}
    for sd in ("P", "C"):
        d = bysd.get(sd, {})
        bm = st.median([d.get(s, 0.0) for s in range(BASE_LO, BASE_HI + 1)])
        if bm <= 0:
            rec = None; break
        rec["lvl_" + sd] = sum(d.values())
        rec["unu_" + sd] = st.median([d.get(s, 0.0) for s in range(1, NEAR + 1)]) / bm
    if rec:
        out[k] = rec

ARMS = ("AMBUSH_DOWN", "AMBUSH_UP", "CTRL")
cs = {a: [k for k in out if grp[k] == a] for a in ARMS}
print("  %s   cases with BOTH wings having an own-baseline: %s\n"
      % (PANEL, ", ".join("%s %d" % (a, len(cs[a])) for a in ARMS)))

print("  UNUSUALNESS (last %d sessions / own 11-20 baseline), median by wing" % NEAR)
print("    %-14s%8s%12s%12s%14s" % ("arm", "n", "PUT", "CALL", "PUT - CALL"))
for a in ARMS:
    ks = cs[a]
    if len(ks) < 10:
        continue
    p = st.median([out[k]["unu_P"] for k in ks]); c = st.median([out[k]["unu_C"] for k in ks])
    print("    %-14s%8d%11.2fx%11.2fx%13.2fx" % (a, len(ks), p, c, p - c))


def boot(A, B, fn, seed=5, nb=4000):
    rnd = random.Random(seed); bs = []
    for _ in range(nb):
        bs.append(fn([A[rnd.randrange(len(A))] for _ in A])
                  - fn([B[rnd.randrange(len(B))] for _ in B]))
    bs.sort()
    return fn(A) - fn(B), bs[int(.025 * nb)], bs[int(.975 * nb)]


print("\n  IS THE RAMP PUT-LED?  put-minus-call unusualness, arm vs control")
for a in ("AMBUSH_DOWN", "AMBUSH_UP"):
    fn = lambda ks: st.median([out[k]["unu_P"] - out[k]["unu_C"] for k in ks])
    d, lo, hi = boot(cs[a], cs["CTRL"], fn)
    print("    %-14s%+7.2fx   95%% CI [%+.2f, %+.2f]   %s"
          % (a, d, lo, hi, "PUT-LED" if lo > 0 else "not put-led"))

print("\n  DOES PUT UNUSUALNESS POINT DOWN?  DOWN vs UP within the ambush pool")
for nm, key in (("put unusualness", "unu_P"), ("call unusualness", "unu_C"),
                ("put LEVEL $", "lvl_P"), ("call LEVEL $", "lvl_C")):
    fn = lambda ks, kk=key: st.median([out[k][kk] for k in ks])
    d, lo, hi = boot(cs["AMBUSH_DOWN"], cs["AMBUSH_UP"], fn, seed=13)
    unit = "x" if "unu" in key else "$"
    scale = 1.0 if "unu" in key else 1e-6
    print("    %-18s DOWN-UP %+9.2f%s   95%% CI [%+.2f, %+.2f]%s   %s"
          % (nm, d * scale, unit if unit == "x" else "M", lo * scale, hi * scale,
             "" if unit == "x" else "M",
             "separates" if (lo > 0 or hi < 0) else "flat"))

print("\n  ASK SHARE in the last %d sessions (was the flow BOUGHT?)" % NEAR)
print("    %-14s%12s%12s" % ("arm", "PUT", "CALL"))
for a in ARMS:
    ks = [k for k in cs[a] if ask[k]["P"][1] > 0 and ask[k]["C"][1] > 0]
    if len(ks) < 10:
        continue
    print("    %-14s%11.3f%11.3f"
          % (a, st.median([ask[k]["P"][0] / ask[k]["P"][1] for k in ks]),
             st.median([ask[k]["C"][0] / ask[k]["C"][1] for k in ks])))
