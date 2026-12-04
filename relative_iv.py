"""Was the winners' IV low ABSOLUTELY, or low FOR THAT NAME?

The user: "where is the logic? Wrong sign means he lost and did not know
anything."

Correct challenge. The 242 labelled positions WON - bought, held through the
event, exited ITM. Calling their signature "wrong sign" was wrong. What the
numbers said was:

    entry IV    CTRL 0.538  <  LABELLED 0.716  <  EVENT 1.022

The winners entered at LOWER IV than the typical event case, i.e. BEFORE the
market priced the risk. That is the right sign for informed buying. The failure
is narrower: an ABSOLUTE low-IV screen cannot separate "early on a name that
will move" from "a name that is permanently quiet", and quiet names are 98.5%
of the universe.

Everywhere else in this project the fix for exactly that confound is
WITHIN-NAME normalisation. The labelled-position analysis never used it. So:

    rel_iv = entry IV / that contract-case's OWN baseline IV (spans 8..17)

A quiet name sitting at its own normal IV scores ~1.0 and is not a signal.
A name trading at an unusually low IV FOR ITSELF scores < 1.0 and is.

If the winners are low on ABSOLUTE IV but NOT low on REL IV, the signature is
just "quiet names" and the method is dead. If they are low on REL IV too - and
especially if CTRL cases are NOT - then the deployment failure was the
normalisation, not the premise.
"""
import csv, math, random, statistics as st
from collections import defaultdict
import numpy as np

BASE_LO, BASE_HI, MEAS_HI = 8, 17, 7
pre = defaultdict(lambda: defaultdict(dict))     # (case,contract) -> span -> row
post = defaultdict(lambda: defaultdict(dict))
grp = {}
for fn, store in (("panel_signed.csv", pre), ("panel_post.csv", post)):
    for r in csv.DictReader(open(fn)):
        if r["side"] not in ("P", "C"):
            continue
        try:
            sb = int(r["sessions_before"])
            v, c = float(r["volume"] or 0), float(r["close"] or 0)
            oi = float(r["open_interest"] or 0)
            iv = float(r["iv"] or 0)
            dte = float(r["dte"] or 0)
        except ValueError:
            continue
        k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
        store[(k, r["contract"])][sb] = dict(v=v, c=c, oi=(oi if oi > 0 else None),
                                             iv=iv, dte=dte, side=r["side"],
                                             a=float(r["ask_volume"] or 0),
                                             b=float(r["bid_volume"] or 0))

# ---- label: OI round-trip, exited within 3 sessions after, >21d to expiry ---
LAB, ALL = [], []
for key, days in pre.items():
    k, con = key
    spans = sorted(days)
    builds = []
    for sb in spans:
        if sb - 1 in days and days[sb]["oi"] and days[sb - 1]["oi"]:
            d = days[sb - 1]["oi"] - days[sb]["oi"]
            if d > 0 and days[sb]["v"] > 0:
                builds.append((sb, d, days[sb]))
    if not builds:
        continue
    sb, built, row = max(builds, key=lambda z: z[1])
    if row["dte"] <= 21 or row["v"] <= 0 or row["c"] <= 0:
        continue
    base = [days[s]["iv"] for s in days if BASE_LO <= s <= BASE_HI
            and 0.03 < days[s]["iv"] < 6]
    if len(base) < 3 or not (0.03 < row["iv"] < 6):
        continue
    rel = row["iv"] / st.median(base)
    tt = row["a"] + row["b"]
    rec = dict(case=k, con=con, grp=grp[k], iv=row["iv"], rel_iv=rel,
               side=row["side"], prem=row["v"] * row["c"] * 100,
               ask=(row["a"] / tt) if tt > 0 else None, sb=sb, built=built)
    ALL.append(rec)
    pd = post.get(key, {})
    if not pd:
        continue
    after = sorted([s for s in pd if s <= 0], reverse=True)[:4]
    oi_after = [pd[s]["oi"] for s in after if pd[s]["oi"]]
    if oi_after and min(oi_after) <= days[sb - 1]["oi"] - 0.6 * built:
        LAB.append(rec)

print("  %d candidate positions, %d labelled (OI round-trip, exited, >21d)"
      % (len(ALL), len(LAB)))
ev = lambda r: r["grp"] in ("AMBUSH_DOWN", "AMBUSH_UP")
arms = {"LABELLED (won + exited)": LAB,
        "all in EVENT cases": [r for r in ALL if ev(r)],
        "all in CTRL cases": [r for r in ALL if not ev(r)]}
print()
print("  %-26s%8s%14s%14s" % ("arm", "n", "ABSOLUTE IV", "REL IV (own)"))
for nm, g in arms.items():
    if not g:
        continue
    print("  %-26s%8d%14.3f%14.3f"
          % (nm, len(g), st.median([r["iv"] for r in g]),
             st.median([r["rel_iv"] for r in g])))


def boot(A, B, key, nb=6000, seed=5):
    rnd = random.Random(seed); o = []
    for _ in range(nb):
        o.append(st.median([A[rnd.randrange(len(A))][key] for _ in A])
                 - st.median([B[rnd.randrange(len(B))][key] for _ in B]))
    o.sort()
    return (st.median([r[key] for r in A]) - st.median([r[key] for r in B]),
            o[int(.025 * nb)], o[int(.975 * nb)])


E = arms["all in EVENT cases"]; C = arms["all in CTRL cases"]
print("\n  THE QUESTION: is the winners' IV low ABSOLUTELY, or low FOR THE NAME?")
for key, lab in (("iv", "absolute IV"), ("rel_iv", "IV / own baseline")):
    d1, l1, h1 = boot(LAB, C, key)
    d2, l2, h2 = boot(LAB, E, key, seed=9)
    print("    %-20s LABELLED - CTRL  %+7.3f [%+.3f, %+.3f]%s"
          % (lab, d1, l1, h1, "   differs" if (l1 > 0 or h1 < 0) else ""))
    print("    %-20s LABELLED - EVENT %+7.3f [%+.3f, %+.3f]%s"
          % ("", d2, l2, h2, "   differs" if (l2 > 0 or h2 < 0) else ""))

print("\n  READING IT")
mc = st.median([r["rel_iv"] for r in C]); ml = st.median([r["rel_iv"] for r in LAB])
me = st.median([r["rel_iv"] for r in E])
print("    on ABSOLUTE IV the winners sit between CTRL and EVENT - which is why")
print("    an absolute screen selects quiet names.")
print("    on REL IV: CTRL %.3f   LABELLED %.3f   EVENT %.3f" % (mc, ml, me))
if ml < mc and ml < me:
    print("    -> winners are unusually CHEAP FOR THEIR OWN NAME, and CTRL is not.")
    print("       The deployment failure was the normalisation, not the premise.")
else:
    print("    -> winners are NOT unusual for their own name. The signature is")
    print("       'quiet names' and within-name normalisation does not rescue it.")
print("\n    direction among labelled winners: %.0f%% puts"
      % (100 * sum(1 for r in LAB if r["side"] == "P") / len(LAB)))

# ---- is the BASELINE itself contaminated? ---------------------------------
# rel_iv used spans 8..17. If IV starts rising before span 8, the baseline
# already contains the anomaly and normalising against it erases the signal.
# Test by pushing the baseline further back and watching whether the answer
# moves. A result that is stable across baselines is trustworthy; one that
# moves means the baseline was inside the event.
print("\n\n  BASELINE SENSITIVITY - does the answer depend on where the baseline sits?")
print("    %-18s%8s%12s%12s%12s%16s"
      % ("baseline spans", "n LAB", "CTRL", "LABELLED", "EVENT", "LAB-CTRL 95% CI"))
for lo, hi in ((8, 17), (11, 20), (14, 20), (16, 20)):
    rows = []
    for key, days in pre.items():
        k, con = key
        builds = []
        for sb in sorted(days):
            if sb - 1 in days and days[sb]["oi"] and days[sb - 1]["oi"]:
                d = days[sb - 1]["oi"] - days[sb]["oi"]
                if d > 0 and days[sb]["v"] > 0:
                    builds.append((sb, d, days[sb]))
        if not builds:
            continue
        sb, built, row = max(builds, key=lambda z: z[1])
        if row["dte"] <= 21 or row["v"] <= 0 or row["c"] <= 0:
            continue
        if sb >= lo:                      # entry must sit OUTSIDE the baseline
            continue
        base = [days[s]["iv"] for s in days if lo <= s <= hi and 0.03 < days[s]["iv"] < 6]
        if len(base) < 3 or not (0.03 < row["iv"] < 6):
            continue
        rec = dict(case=k, grp=grp[k], rel=row["iv"] / st.median(base), side=row["side"])
        pd = post.get(key, {})
        after = sorted([s for s in pd if s <= 0], reverse=True)[:4]
        oia = [pd[s]["oi"] for s in after if pd[s]["oi"]]
        rec["lab"] = bool(oia and min(oia) <= days[sb - 1]["oi"] - 0.6 * built)
        rows.append(rec)
    L = [r for r in rows if r["lab"]]
    E = [r for r in rows if r["grp"] in ("AMBUSH_DOWN", "AMBUSH_UP")]
    C = [r for r in rows if r["grp"] == "CTRL"]
    if len(L) < 20 or len(C) < 20:
        print("    %-18s  too few" % ("%d..%d" % (lo, hi))); continue
    rnd = random.Random(3); o = []
    for _ in range(4000):
        o.append(st.median([L[rnd.randrange(len(L))]["rel"] for _ in L])
                 - st.median([C[rnd.randrange(len(C))]["rel"] for _ in C]))
    o.sort()
    print("    %-18s%8d%12.3f%12.3f%12.3f   [%+.3f, %+.3f]%s"
          % ("%d..%d" % (lo, hi), len(L),
             st.median([r["rel"] for r in C]), st.median([r["rel"] for r in L]),
             st.median([r["rel"] for r in E]) if E else float("nan"),
             o[100], o[3899],
             "  differs" if (o[100] > 0 or o[3899] < 0) else ""))
print("\n    entry is required to sit OUTSIDE the baseline in every row, so the")
print("    position being measured never contributes to its own benchmark.")
