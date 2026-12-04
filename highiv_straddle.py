"""What does a blind straddle return on HIGH-IV windows, event or not?

The user: "Why can't you just filter what we have to get high IV from options
prices?" Right - the controls have an IV DISTRIBUTION, not one value, and its
top tercile sits above 0.80. Saying we had no high-IV controls was wrong; we
have a thin slice of them.

Buy both wings at span-5's close, equal dollars across the OTM strikes, mark at
the anchor's close. For an event window the anchor is the gap; for a control it
is an ordinary session. So the control rows are the "nothing happened" case -
which is what a live scanner mostly buys.

Usage:  python3.12 study/spoor/highiv_straddle.py [entry_span] [cost]
"""
import csv, pathlib, statistics as st, sys
from collections import defaultdict

H = pathlib.Path(__file__).parent
ENTRY = int(sys.argv[1]) if len(sys.argv) > 1 else 5
COST = float(sys.argv[2]) if len(sys.argv) > 2 else 0.05

rows = list(csv.DictReader(open(H / "panel_signed.csv")))
win = defaultdict(list)
for r in rows:
    try:
        r["_s"] = int(r["sessions_before"]); r["_k"] = float(r["strike"])
        r["_c"] = float(r["close"] or 0); r["_sp"] = float(r["spot"] or 0)
        r["_iv"] = float(r["iv"] or 0); r["_dte"] = int(r["dte"])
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
    o = [(e, d) for e, d in sorted(at0.items(), key=lambda kv: kv[1]) if d >= 1]
    if not o:
        return set()
    keep = [o[0]]
    if o[0][1] <= 5 and len(o) > 1:
        keep.append(o[1])
    return {e for e, _ in keep}


def run(rs):
    exps = pick_expiries(rs)
    if not exps:
        return None
    rs = [r for r in rs if r["expiry"] in exps]
    ent, exi, ivs = {}, {}, []
    for r in rs:
        if r["_s"] == ENTRY:
            ent[r["contract"]] = r
            if r["_iv"] > 0:
                ivs.append(r["_iv"])
        elif r["_s"] == 0:
            exi[r["contract"]] = r
    if not ent or not exi or not ivs:
        return None
    spot = st.median([r["_sp"] for r in ent.values()])
    legs = [cn for cn, r in ent.items() if r["_c"] > 0 and cn in exi
            and ((r["_k"] < spot) if r["side"] == "P" else (r["_k"] > spot))]
    if len(legs) < 4:
        return None
    per = 1.0 / len(legs)
    tc = tp = 0.0
    for cn in legs:
        buy = ent[cn]["_c"] * (1 + COST)
        q = per / buy
        tc += q * buy
        tp += q * exi[cn]["_c"] * (1 - COST)
    return dict(ret=tp / tc - 1, iv=st.median(ivs), nlegs=len(legs))


sc = []
for key, rs in win.items():
    r = run(rs)
    if r:
        r["grp"] = key[0]
        r["sym"] = key[1]
        sc.append(r)
print(f"  entry at span {ENTRY}, exit at the anchor, cost {COST*100:.0f}% each way")
print(f"  scored {len(sc)} windows")
ivs = sorted(x["iv"] for x in sc)
cuts = [ivs[int(q * len(ivs))] for q in (.33, .67)]
print(f"  IV tercile cuts: {cuts[0]:.2f}, {cuts[1]:.2f}\n")


def terc(v):
    return sum(1 for c in cuts if v > c)


print(f"  BLIND STRADDLE RETURN by IV tercile and group")
print(f"    {'IV tercile':<22}{'group':<14}{'n':>4}{'mean':>9}{'median':>9}"
      f"{'win rate':>10}")
print("    " + "-" * 68)
lbl = [f"low  (<{cuts[0]:.2f})", f"mid  ({cuts[0]:.2f}-{cuts[1]:.2f})",
       f"HIGH (>{cuts[1]:.2f})"]
for t in range(3):
    for g in ("CTRL", "AMBUSH_UP", "AMBUSH_DOWN"):
        s = [x for x in sc if terc(x["iv"]) == t and x["grp"] == g]
        if len(s) < 4:
            continue
        rr = [x["ret"] for x in s]
        print(f"    {lbl[t]:<22}{g:<14}{len(s):>4}{st.mean(rr)*100:>+8.0f}%"
              f"{st.median(rr)*100:>+8.0f}%{sum(1 for x in rr if x>0)/len(rr):>9.0%}")
    print()

print(f"  THE LIVE QUESTION: blind straddles on HIGH-IV names, frequency-weighted")
hi = [x for x in sc if terc(x["iv"]) == 2]
hc = [x["ret"] for x in hi if x["grp"] == "CTRL"]
he = [x["ret"] for x in hi if x["grp"] != "CTRL"]
if hc and he:
    print(f"    high-IV CONTROL (nothing happened)  n={len(hc):>3}  "
          f"mean {st.mean(hc)*100:+.0f}%  median {st.median(hc)*100:+.0f}%")
    print(f"    high-IV EVENT                       n={len(he):>3}  "
          f"mean {st.mean(he)*100:+.0f}%")
    for p in (0.26, 0.15, 0.10):
        ev = p * st.mean(he) + (1 - p) * st.mean(hc)
        print(f"    at P(event)={p:.0%} over the hold -> EV {ev*100:+.0f}% per trade")
