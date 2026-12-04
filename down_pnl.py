"""Does the ladder predict MONEY? The literal P&L, not a likelihood ratio.

On every window where the ladder fires - events AND controls together - buy the
ladder at that session's close and mark it on the anchor day. Controls that fire
are the cost of false positives: puts bought into a day that did not move.

ENTRY   the EARLIEST session in 1..LOOK where the ladder fires, which is when a
        live scanner would first see it. Equal DOLLARS across the chosen
        strikes - that is what makes buying a ladder different from picking the
        top-ratio strike, because equal dollars automatically buys more of the
        cheap far strikes, so the worthless ones are a small slice.
EXIT    the anchor-day close for the same contract. A put with no print that day
        is marked at INTRINSIC and counted separately - valuing a live option at
        intrinsic understates it, so that part is a FLOOR, not a fair mark.
COSTS   options on these names are wide. Entry pays close*(1+h), exit receives
        close*(1-h). Reported at h = 0, 5%, 10%.

THE SAMPLE IS STACKED. 100 crashes against 100 quiet windows is a 50% base
rate; the real rate of a <=-15% gap is about 0.19% per name-session. A profit
here is necessary, nowhere near sufficient. A loss here kills it.

Usage:  python3.12 study/spoor/down_pnl.py [min_vol] [thr] [look]
"""
import csv, pathlib, statistics as st, sys
from collections import defaultdict

H = pathlib.Path(__file__).parent
MIN_VOL = float(sys.argv[1]) if len(sys.argv) > 1 else 100.0
THR = int(sys.argv[2]) if len(sys.argv) > 2 else 1
LOOK = int(sys.argv[3]) if len(sys.argv) > 3 else 5
NEW_VOL = MIN_VOL / 4

rows = list(csv.DictReader(open(H / "panel_down.csv")))
win = defaultdict(lambda: defaultdict(dict))     # key -> sess -> contract -> row
gap = {}
for r in rows:
    try:
        s = int(r["sessions_before"]); k = float(r["strike"])
        v = float(r["volume"] or 0); c = float(r["close"] or 0)
        sp = float(r["spot"] or 0)
    except (TypeError, ValueError):
        continue
    if sp <= 0:
        continue
    key = (r["grp"], r["sym"], r["anchor"])
    win[key][s][r["contract"]] = dict(k=k, v=v, c=c, sp=sp)
    gap[key] = float(r["gap"] or 0)


def fires(sess, s):
    """(n_new, active_contracts, new_contracts) at session s, or None"""
    cur, prv = sess.get(s), sess.get(s + 1)
    if not cur or not prv:
        return None
    sp_c = st.median([d["sp"] for d in cur.values()])
    sp_p = st.median([d["sp"] for d in prv.values()])
    act, new = [], []
    for cn, d in cur.items():
        if d["k"] >= sp_c or d["v"] < MIN_VOL or d["c"] <= 0:
            continue
        act.append(cn)
        p = prv.get(cn)
        if (p["v"] if p else 0.0) < NEW_VOL and d["k"] < sp_p:
            new.append(cn)
    return len(new), act, new


def pnl(sess, entry_s, picks, h):
    """equal dollars across picks; returns (cost, proceeds, n_intrinsic)"""
    day0 = sess.get(0) or {}
    sp0 = st.median([d["sp"] for d in day0.values()]) if day0 else None
    cost = proceeds = 0.0
    nint = 0
    per = 1.0 / len(picks)
    for cn in picks:
        e = sess[entry_s][cn]
        buy = e["c"] * (1 + h)
        if buy <= 0:
            continue
        qty = per / buy                     # equal dollars
        cost += qty * buy
        x = day0.get(cn)
        if x and x["c"] > 0:
            proceeds += qty * x["c"] * (1 - h)
        else:
            nint += 1
            if sp0 is not None:
                proceeds += qty * max(0.0, e["k"] - sp0) * (1 - h)
    return cost, proceeds, nint


res = []
for key, sess in win.items():
    hit = None
    for s in range(LOOK, 0, -1):            # EARLIEST first
        f = fires(sess, s)
        if f and f[0] >= THR:
            hit = (s, f[1], f[2])
            break
    if hit is None:
        continue
    s, act, new = hit
    if not act:
        continue
    res.append(dict(key=key, grp=key[0], gap=gap[key], s=s,
                    nact=len(act), nnew=len(new), act=act, new=new, sess=sess))

print(f"  MIN_VOL={MIN_VOL:.0f}  fire at new>={THR}  look={LOOK}")
print(f"  windows that FIRED: {len(res)}"
      f"   DOWN {sum(1 for x in res if x['grp']=='DOWN')}"
      f"   CTRL {sum(1 for x in res if x['grp']=='CTRL')}")
print(f"  entry session (sessions before the anchor): "
      f"med {st.median([x['s'] for x in res]):.0f}")

for label, pick in (("WHOLE LADDER (all active OTM puts)", "act"),
                    ("ONLY THE NEW STRIKES", "new")):
    print(f"\n  {label}")
    print(f"    {'cost':>6}{'tot cost':>11}{'proceeds':>11}{'net':>11}"
          f"{'return':>9}{'DOWN ret':>10}{'CTRL ret':>10}")
    print("    " + "-" * 68)
    for h in (0.0, 0.05, 0.10):
        tc = tp = 0.0
        dc = dp = cc = cp = 0.0
        ni = 0
        for x in res:
            picks = x[pick]
            if not picks:
                continue
            c, p, n = pnl(x["sess"], x["s"], picks, h)
            tc += c; tp += p; ni += n
            if x["grp"] == "DOWN":
                dc += c; dp += p
            else:
                cc += c; cp += p
        if tc <= 0:
            continue
        print(f"    {h*100:>5.0f}%{tc:>11.2f}{tp:>11.2f}{tp-tc:>11.2f}"
              f"{(tp/tc-1)*100:>8.1f}%"
              f"{((dp/dc-1)*100 if dc>0 else 0):>9.1f}%"
              f"{((cp/cc-1)*100 if cc>0 else 0):>9.1f}%")
    print(f"    contracts marked at intrinsic (no anchor-day print): {ni}")

# per-window distribution at 5%
print(f"\n  PER-WINDOW return, whole ladder, 5% cost")
for g in ("DOWN", "CTRL"):
    rr = []
    for x in res:
        if x["grp"] != g or not x["act"]:
            continue
        c, p, _ = pnl(x["sess"], x["s"], x["act"], 0.05)
        if c > 0:
            rr.append((p / c - 1) * 100)
    if not rr:
        continue
    rr.sort()
    wins = sum(1 for v in rr if v > 0)
    print(f"    {g}  n={len(rr):>3}  win rate {wins/len(rr):.0%}   "
          f"med {rr[len(rr)//2]:>7.1f}%   q3 {rr[3*len(rr)//4]:>8.1f}%   "
          f"best {rr[-1]:>9.1f}%   mean {st.mean(rr):>8.1f}%")

# ---- the only number that matters: reweight to the TRUE base rate -----------
# The sample is 50% crashes by construction, so a positive total here is
# guaranteed by the selection - puts pay when the stock crashes. What decides
# the trade is the return per fire at the REAL incidence of a crash.
print(f"\n  REWEIGHTED TO THE TRUE BASE RATE")
BASE = 0.0019          # ~2,157 gaps <=-15% over ~1.14M name-sessions
for pick, lbl in (("act", "whole ladder"), ("new", "new strikes only")):
    for h in (0.05, 0.10):
        dc = dp = cc = cp = 0.0
        for x in res:
            if not x[pick]:
                continue
            c, p, _ = pnl(x["sess"], x["s"], x[pick], h)
            if x["grp"] == "DOWN":
                dc += c; dp += p
            else:
                cc += c; cp += p
        if dc <= 0 or cc <= 0:
            continue
        Rd, Rc = dp / dc - 1, cp / cc - 1
        tp_ = sum(1 for x in res if x["grp"] == "DOWN")
        fp_ = sum(1 for x in res if x["grp"] == "CTRL")
        # in-sample precision came from a 50/50 draw; convert via the LR
        nD = sum(1 for k in win if k[0] == "DOWN")
        nC = sum(1 for k in win if k[0] == "CTRL")
        rec, fpr = tp_ / nD, fp_ / nC
        lr = rec / fpr if fpr > 0 else float("inf")
        odds = BASE / (1 - BASE) * lr
        prec = odds / (1 + odds)
        exp = prec * Rd + (1 - prec) * Rc
        be = -Rc / (Rd - Rc)              # precision needed to break even
        be_base = (be / (1 - be)) / lr    # base rate that yields it
        print(f"    {lbl:<17} cost {h*100:.0f}%   LR+ {lr:.2f}   "
              f"P(crash|fire) {prec*100:.2f}%")
        print(f"      return if crash {Rd*100:>+8.1f}%   if not {Rc*100:>+7.1f}%"
              f"   EXPECTED {exp*100:>+7.1f}% per fire")
        print(f"      breakeven needs precision {be*100:.1f}%  "
              f"= a pool where {be_base*100:.1f}% of candidates crash")
