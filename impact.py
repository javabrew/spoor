"""PERMANENT price impact, not volume. The microstructure identification.

The user: "it very well may be that comparing two weeks is wrong. Maybe a
different idea." Right, and the deeper fault was that all eight earlier measures
were relative to the same NAME'S OWN RECENT PAST - so each was buried under that
name's earnings ramp, its liquidity and the market regime.

This asks a different question, the one the microstructure literature actually
uses to identify informed trading:

    DID THE TRADE MOVE THE PRICE AND DID THE MOVE STAY?

A hedger lifting 500 puts pushes implied vol up and it decays back within the
hour - the market maker reloads inventory. Someone trading on information pushes
it up and it does NOT come back, because the maker cannot get that inventory
back at that price. Volume cannot tell these apart, which is exactly the failure
that defeated every earlier measure here: one-sided put buying preceded RALLIES
(CRM +22%, OKTA +28%, CRWD +20%) because it was protective hedging.

Per contract, per 5-minute bar with volume, within the SAME session (never
across an overnight gap):

    pre    = median IV over the 6 bars before          (30 min)
    post   = median IV over bars +6 .. +12 after       (30-60 min later)
    PERM   = post - pre            the part that STAYED
    IMM    = IV(bar) - pre         the immediate step
    REV    = IMM - PERM            the part that reverted

Aggregated per case per wing, weighted by the bar's premium, and separately for
ASK-side bars only (buyer-initiated).

A bearish read is a positive PERMANENT IV step on OTM puts that the call wing
does not share.

STAGE 1 is this file on the existing 50. It is DEVELOPMENT - this panel has been
queried ~70 ways today, so no p-value from it means anything and none is
quoted as evidence. Stage 2 is a fresh 50, scored once.

Usage:  python3.12 study/spoor/impact.py [panel.csv] [ask_only]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, math, pathlib, statistics as st, sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(SPOOR_HOME)
ET = timezone(timedelta(hours=-4))
SRC = H / (sys.argv[1] if len(sys.argv) > 1 else "panel_earn5.csv")
ASK_ONLY = (sys.argv[2].lower() in ("1", "true", "ask")) if len(sys.argv) > 2 else False
PRE, GAP, POST = 6, 6, 12          # bars: 30 min before, 30-60 min after


def load(src):
    ev = defaultdict(lambda: {"c": defaultdict(list), "eq": ([], []),
                              "pre": "", "gap": 0.0})
    for r in csv.DictReader(open(src)):
        e = ev[(r["sym"], r["anchor"])]
        e["pre"] = r["pre_end"]; e["gap"] = float(r["gap"])
        try:
            ts = datetime.fromisoformat(r["ts"]).astimezone(ET)
            c = float(r["close"] or 0)
        except (TypeError, ValueError):
            continue
        if c <= 0:
            continue
        if r["side"] == "EQ":
            e["eq"][0].append(ts); e["eq"][1].append(c); continue
        if r["side"] not in ("P", "C"):
            continue
        try:
            k = float(r["strike"]); v = float(r["volume"] or 0)
            bv = float(r["bid_volume"] or 0); av = float(r["ask_volume"] or 0)
            iv = float(r["iv"])
        except (TypeError, ValueError):
            continue
        if not (0.03 < iv < 6):
            continue
        e["c"][(r["side"], r["expiry"], k)].append(
            (ts, date.fromisoformat(r["date"]), iv, v, av, bv, c))
    for e in ev.values():
        z = sorted(zip(*e["eq"])) if e["eq"][0] else []
        e["eq"] = ([a for a, _ in z], [b for _, b in z])
        for kk in e["c"]:
            e["c"][kk].sort()
    return ev


def spot_at(e, ts):
    t, c = e["eq"]
    if not t:
        return None
    i = bisect.bisect_right(t, ts) - 1
    if i < 0 or (ts - t[i]).total_seconds() > 3 * 3600:
        return None
    return c[i]


def impact(e):
    """premium-weighted PERMANENT and REVERTED IV step, per wing"""
    acc = {s: [0.0, 0.0, 0.0] for s in "PC"}      # perm*w, rev*w, w
    preday = date.fromisoformat(e["pre"])
    for (side, exp, k), bars in e["c"].items():
        bysess = defaultdict(list)
        for b in bars:
            if b[1] <= preday:
                bysess[b[1]].append(b)
        for d, seq in bysess.items():
            n = len(seq)
            for i, (ts, _, iv, v, av, bv, c) in enumerate(seq):
                if v <= 0:
                    continue
                if ASK_ONLY and not (av > bv):
                    continue
                sp = spot_at(e, ts)
                if sp is None:
                    continue
                if not ((k < sp) if side == "P" else (k > sp)):
                    continue
                pre = [x[2] for x in seq[max(0, i - PRE):i]]
                post = [x[2] for x in seq[i + GAP:i + POST + GAP]]
                if len(pre) < 3 or len(post) < 3:
                    continue
                mp, ms = st.median(pre), st.median(post)
                if mp <= 0:
                    continue
                perm = (ms - mp) / mp                 # relative, so names pool
                imm = (iv - mp) / mp
                w = v * c * 100
                a = acc[side]
                a[0] += perm * w
                a[1] += (imm - perm) * w
                a[2] += w
    out = {}
    for s in "PC":
        a = acc[s]
        out[s] = (a[0] / a[2], a[1] / a[2], a[2]) if a[2] > 0 else None
    return out


def show(src, label):
    ev = load(src)
    rows = []
    for key, e in ev.items():
        q = impact(e)
        if q["P"] is None or q["C"] is None:
            continue
        rows.append(dict(sym=key[0], gap=e["gap"],
                         pP=q["P"][0], rP=q["P"][1], wP=q["P"][2],
                         pC=q["C"][0], rC=q["C"][1], wC=q["C"][2]))
    if not rows:
        print(f"  {label}: nothing scored"); return []
    dn = [r for r in rows if r["gap"] < 0]; up = [r for r in rows if r["gap"] > 0]
    print(f"  {label}: {len(rows)} cases scored ({len(dn)} down, {len(up)} up)"
          f"   ask-side only: {ASK_ONLY}")
    print(f"    {'':<26}{'DOWN median':>14}{'UP median':>12}")
    for lbl, f in (("PUT permanent IV step", "pP"), ("PUT reverted step", "rP"),
                   ("CALL permanent IV step", "pC"), ("CALL reverted step", "rC")):
        print(f"    {lbl:<26}{st.median([r[f] for r in dn]):>+14.4f}"
              f"{st.median([r[f] for r in up]):>+12.4f}")
    # the directional rule and its trivial baseline
    print(f"\n    {'rule':<34}{'n':>4}{'signal':>9}{'trivial':>9}{'edge':>7}")
    for lbl, f in (("put perm > call perm -> DOWN",
                    lambda r: r["pP"] - r["pC"]),
                   ("put perm alone -> DOWN", lambda r: r["pP"]),
                   ("put PERM minus put REV -> DOWN",
                    lambda r: r["pP"] - r["rP"])):
        q = [r for r in rows if f(r) != 0]
        if len(q) < 8:
            continue
        n = len(q); ndn = sum(1 for r in q if r["gap"] < 0)
        hit = sum(1 for r in q
                  if (f(r) > 0 and r["gap"] < 0) or (f(r) < 0 and r["gap"] > 0))
        triv = max(ndn, n - ndn)
        print(f"    {lbl:<34}{n:>4}{100*hit/n:>8.0f}%{100*triv/n:>8.0f}%"
              f"{100*(hit-triv)/n:>+6.0f}")
    return rows


print("  STAGE 1 - DEVELOPMENT on the existing panel. No p-values quoted:")
print("  this panel has been queried ~70 ways today. Baseline-adjusted edge only.\n")
show(SRC, "existing 50")
