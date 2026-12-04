"""THE LADDER, scored on the mixed POS/FAKE pool with NO acc/otm_share/blatant
filter. The question the filters cannot answer: does ladder BREADTH by itself
separate an impending event from a random session?

Pool: panel_mine_puts.csv - puts, 1,395 windows, 343 names, 2022-12..2026-10.
FAKE anchors are random (name, date) pairs with every date within +/-40
sessions of ANY known event for that name excluded, so a control is not a
positive in disguise. That is the clean baseline the 228-name cross-section on
2026-10-30 did not have - it was measured after GOOG and INTC moved the whole
market.

LADDER, as defined in ladder.py:
    active   OTM put strikes trading >= MIN_VOL contracts, close > 0
    new      active strikes that traded < MIN_VOL/4 the session before
    OTM is judged against EACH session's own spot, on BOTH sessions - a strike
    counts as new only if it was OTM then and is OTM now.
Breadth is the feature. The vol/OI of any single strike is not: it ranks
strikes backwards (GOOG's 295 paid 11.6x on a ratio of 1.1).

Usage:  python3.12 study/spoor/ladder_pool.py [min_vol]
"""
import csv, pathlib, random, statistics as st, sys
from collections import defaultdict

H = pathlib.Path(__file__).parent
MIN_VOL = float(sys.argv[1]) if len(sys.argv) > 1 else 100.0
NEW_VOL = MIN_VOL / 4
LOOK = 5          # sessions before the anchor to look across

rows = list(csv.DictReader(open(H / "panel_mine_puts.csv")))

# (group,sym,anchor) -> session -> list of (strike, vol, oi, close, spot)
win = defaultdict(lambda: defaultdict(list))
items = {}
for r in rows:
    try:
        s = int(r["sessions_before"]); k = float(r["strike"])
        v = float(r["volume"] or 0); o = float(r["open_interest"] or 0)
        c = float(r["close"] or 0); sp = float(r["spot"] or 0)
    except (TypeError, ValueError):
        continue
    if sp <= 0:
        continue
    key = (r["group"], r["sym"], r["anchor"])
    win[key][s].append((k, v, o, c, sp))
    items[key] = r.get("items", "")


def ladder(sess, s):
    """breadth at session s (s counts BACK from the anchor, so s+1 is prior)"""
    cur, prv = sess.get(s), sess.get(s + 1)
    if not cur or not prv:
        return None
    sp_c = st.median([t[4] for t in cur])
    sp_p = st.median([t[4] for t in prv])
    pv = {}
    for k, v, o, c, _ in prv:
        pv[k] = max(pv.get(k, 0.0), v)
    act, new, prem, vois = 0, 0, 0.0, []
    for k, v, o, c, _ in cur:
        if k >= sp_c or v < MIN_VOL or c <= 0:
            continue
        act += 1
        prem += v * c * 100
        if o > 0:
            vois.append((v / o, v))
        # new only if it was OTM on the PRIOR session too
        if pv.get(k, 0.0) < NEW_VOL and k < sp_p:
            new += 1
    lv = (sum(r * w for r, w in vois) / sum(w for _, w in vois)) if vois else 0.0
    return dict(active=act, new=new, prem=prem,
                max_voi=max([r for r, _ in vois], default=0.0), ladder_voi=lv)


out = []
for key, sess in win.items():
    g, sym, anchor = key
    best = None
    at1 = ladder(sess, 1)
    for s in range(1, LOOK + 1):
        L = ladder(sess, s)
        if L and (best is None or L["new"] > best["new"]):
            best = L
    if best is None:
        continue
    out.append(dict(grp=g, sym=sym, anchor=anchor, items=items.get(key, ""),
                    new1=(at1 or {}).get("new", 0),
                    act1=(at1 or {}).get("new") is not None and at1["active"] or 0,
                    new_max=best["new"], act_max=best["active"],
                    prem_max=best["prem"], max_voi=best["max_voi"],
                    lvoi=best["ladder_voi"]))

print(f"  MIN_VOL={MIN_VOL:.0f}  new if prior < {NEW_VOL:.0f}   "
      f"windows scored {len(out)}")
gc = defaultdict(int)
for x in out:
    gc[x["grp"]] += 1
print(f"  {dict(gc)}")

# POS composition: scheduled (8-K 2.02 earnings) vs not
def sched(x):
    return "2.02" in (x["items"] or "")
pos = [x for x in out if x["grp"] == "POS"]
print(f"  POS composition: scheduled(2.02) {sum(1 for x in pos if sched(x))}"
      f"   unscheduled {sum(1 for x in pos if not sched(x))}")


def auc(a, b):
    """P(random a > random b), ties 0.5"""
    if not a or not b:
        return float("nan")
    a2 = sorted(a)
    import bisect
    n = 0.0
    for v in b:
        lo = bisect.bisect_left(a2, v); hi = bisect.bisect_right(a2, v)
        n += (len(a2) - hi) + 0.5 * (hi - lo)
    return n / (len(a) * len(b))


def report(name, P, F, feat):
    p = [x[feat] for x in P]; f = [x[feat] for x in F]
    if not p or not f:
        print(f"    {name:<26} n/a")
        return
    A = auc(p, f)
    # cluster bootstrap on NAME
    random.seed(11)
    byn = defaultdict(list)
    for x in P + F:
        byn[x["sym"]].append(x)
    names = list(byn)
    bs = []
    for _ in range(2000):
        samp = [y for _ in names for y in byn[random.choice(names)]]
        pp = [y[feat] for y in samp if y["grp"] == "POS"]
        ff = [y[feat] for y in samp if y["grp"] == "FAKE"]
        if len(pp) < 5 or len(ff) < 5:
            continue
        bs.append(auc(pp, ff))
    bs.sort()
    lo, hi = bs[int(.025 * len(bs))], bs[int(.975 * len(bs))]
    print(f"    {name:<26} AUC {A:.3f}  95% CI [{lo:.3f}, {hi:.3f}]"
          f"   medians POS {st.median(p):>8.1f}  FAKE {st.median(f):>8.1f}")


FK = [x for x in out if x["grp"] == "FAKE"]
print(f"\n  ALL POS vs FAKE  ({len(pos)} vs {len(FK)})")
for feat in ("new_max", "act_max", "new1", "prem_max", "max_voi", "lvoi"):
    report(feat, pos, FK, feat)

uns = [x for x in pos if not sched(x)]
sch = [x for x in pos if sched(x)]
print(f"\n  UNSCHEDULED POS vs FAKE  ({len(uns)} vs {len(FK)})"
      f"   - the only kind with a timing edge")
for feat in ("new_max", "act_max", "new1", "prem_max"):
    report(feat, uns, FK, feat)
print(f"\n  SCHEDULED POS vs FAKE  ({len(sch)} vs {len(FK)})"
      f"   - date is public, benign-cause control")
for feat in ("new_max", "act_max"):
    report(feat, sch, FK, feat)

# LR as a flag, unscheduled
print(f"\n  LADDER AS A FLAG, unscheduled POS, base rate "
      f"{len(uns)/(len(uns)+len(FK)):.3f}")
base = len(uns) / (len(uns) + len(FK))
for thr in (1, 2, 3, 5, 8, 12):
    fu = sum(1 for x in uns if x["new_max"] >= thr)
    ff = sum(1 for x in FK if x["new_max"] >= thr)
    if fu + ff == 0:
        continue
    prec = fu / (fu + ff)
    print(f"    new_max>={thr:<3} fires {fu+ff:>4}  POS {fu:>3}/{len(uns)}"
          f"  recall {fu/len(uns):.2f}  precision {prec:.3f}  LR {prec/base:.2f}")

# ---- liquidity control -------------------------------------------------------
# Unscheduled POS show LESS put premium than controls (median 2,215 vs 12,360),
# which says the two groups are not the same kind of name: FAKEs were drawn
# from names with a strike grid and deep history. That confound pushes the
# unscheduled AUC DOWN, so the null above is not clean on its own.
# Two controls that do not use the feature itself:
#   WITHIN-NAME  only names that appear in BOTH groups - each name is its own
#                liquidity level.
#   SPOT-MATCHED compare inside spot deciles.
print("\n  LIQUIDITY CONTROLS (unscheduled POS vs FAKE)")
both = {x["sym"] for x in uns} & {x["sym"] for x in FK}
u2 = [x for x in uns if x["sym"] in both]
f2 = [x for x in FK if x["sym"] in both]
print(f"    within-name: {len(both)} names appear in both groups"
      f"   ({len(u2)} POS, {len(f2)} FAKE)")
if len(u2) >= 10 and len(f2) >= 10:
    for feat in ("new_max", "act_max", "prem_max"):
        report("  " + feat, u2, f2, feat)
else:
    print("    too few overlapping names to compare")

# spot-matched: rebuild spot per window from the panel
spot = {}
for r in rows:
    try:
        sp = float(r["spot"] or 0)
    except (TypeError, ValueError):
        continue
    if sp > 0:
        spot.setdefault((r["group"], r["sym"], r["anchor"]), []).append(sp)
for x in out:
    v = spot.get((x["grp"], x["sym"], x["anchor"]))
    x["spot"] = st.median(v) if v else 0.0
su = [x for x in uns if x["spot"] > 0]
sf = [x for x in FK if x["spot"] > 0]
qs = sorted(y["spot"] for y in su + sf)
cuts = [qs[int(p * len(qs))] for p in (.2, .4, .6, .8)]


def dec(v):
    return sum(1 for c in cuts if v > c)


print(f"    spot quintile cuts {[round(c,1) for c in cuts]}")
tot_w = 0.0
agg = 0.0
for d in range(5):
    a = [y["new_max"] for y in su if dec(y["spot"]) == d]
    b = [y["new_max"] for y in sf if dec(y["spot"]) == d]
    if len(a) < 5 or len(b) < 5:
        print(f"      q{d}  POS {len(a):>3} FAKE {len(b):>3}   too thin")
        continue
    A = auc(a, b)
    w = len(a)
    agg += A * w
    tot_w += w
    print(f"      q{d}  POS {len(a):>3} FAKE {len(b):>3}   AUC {A:.3f}"
          f"   median POS {st.median(a):.1f} FAKE {st.median(b):.1f}")
if tot_w:
    print(f"    spot-matched pooled AUC (POS-weighted) {agg/tot_w:.3f}")
