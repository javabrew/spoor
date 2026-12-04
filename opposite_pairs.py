"""Write the OPPOSITE PAIRS to files a human can read and filter.

The user: "Make a file I can see the data for several opposite pairs."

Two outputs:
  opposite_pairs.csv  one row per pre-event option trade, with pair_id and
                      outcome, so it can be filtered and sorted in Excel
  opposite_pairs.txt  the same pairs laid out side by side to read directly

PAIRING, best first:
  SAME-NAME pairs - the same company gapped DOWN once and UP once. Every
  name-level confound (liquidity, IV regime, shareholder base, strike grid) is
  removed by construction. These are the cleanest possible comparisons and the
  ONDS pair, two days apart, is the sharpest of all.
  MATCHED pairs - different companies, nearest neighbour on share price,
  premium-weighted IV, total option premium and the ramp.

A decisive directional feature must separate the two halves of a pair. Nothing
in 105 generated features does (feature-sweep-found-nothing), and the
full-cheat directional model sits inside its own noise floor (p = 0.279).
"""
import csv, math, statistics as st
from collections import defaultdict

BASE_LO, BASE_HI, NEAR = 11, 20, 3
N_SAME, N_MATCH, TOPN = 99, 6, 14
# MINIMUM SEPARATION. Two anchors closer than this share pre-event sessions, so
# the same trades appear in BOTH halves of the pair and it cannot discriminate.
# Caught on the ONDS pair: anchors 2 days apart produced byte-identical rows.
# The NEAR window is 3 sessions and the baseline runs to 20, so 25 calendar
# days keeps the compared tapes fully disjoint.
MIN_APART = 25
rows = defaultdict(list); grp = {}; gap = {}
prem = defaultdict(lambda: defaultdict(float)); ivw = defaultdict(lambda: [0.0, 0.0])
for r in csv.DictReader(open("panel_signed.csv")):
    if r["side"] not in ("P", "C"):
        continue
    sb = int(r["sessions_before"])
    if sb < 1 or sb > BASE_HI:
        continue
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
    try:
        v, c = float(r["volume"] or 0), float(r["close"] or 0)
        K, S, dte = float(r["strike"] or 0), float(r["spot"] or 0), float(r["dte"] or 0)
        a, b = float(r["ask_volume"] or 0), float(r["bid_volume"] or 0)
        oi = float(r["open_interest"] or 0)
        gap[k] = float(r["gap"] or 0)
    except ValueError:
        continue
    if v <= 0 or c <= 0:
        continue
    p = v * c * 100
    prem[k][sb] += p
    if sb <= NEAR:
        iv = float(r["iv"] or 0)
        if 0.03 < iv < 6:
            ivw[k][0] += p * iv; ivw[k][1] += p
    rows[k].append(dict(sb=sb, date=r["date"], side=r["side"], K=K, S=S, dte=dte, exp=r["expiry"],
                        v=v, px=c, p=p, a=a, b=b, oi=(oi if oi > 0 else None),
                        con=r["contract"], iv=float(r["iv"] or 0)))

prof = {}
for k in rows:
    if grp[k] not in ("AMBUSH_DOWN", "AMBUSH_UP"):
        continue
    bm = st.median([prem[k].get(s, 0.0) for s in range(BASE_LO, BASE_HI + 1)])
    near = [x for x in rows[k] if x["sb"] <= NEAR]
    if bm <= 0 or ivw[k][1] <= 0 or not near:
        continue
    prof[k] = dict(px=near[0]["S"], iv=ivw[k][0] / ivw[k][1],
                   act=sum(prem[k].values()),
                   ramp=min(prem[k].get(1, 0.0) / bm, 1e4))
DN = [k for k in prof if grp[k] == "AMBUSH_DOWN"]
UPk = [k for k in prof if grp[k] == "AMBUSH_UP"]

pairs, usedU, usedD = [], set(), set()
# 1) SAME NAME, both directions, windows DISJOINT
from datetime import date as _date
dropped_overlap = 0
for d in DN:
    cands = []
    for u in UPk:
        if u[0] != d[0] or u in usedU or d in usedD:
            continue
        days = abs((_date.fromisoformat(d[1]) - _date.fromisoformat(u[1])).days)
        cands.append((days, u))
    if not cands:
        continue
    ok = [c for c in cands if c[0] >= MIN_APART]
    if not ok:
        dropped_overlap += 1
        continue
    ok.sort()
    days, u = ok[0]
    pairs.append(("SAME-NAME", d, u, days)); usedD.add(d); usedU.add(u)
pairs.sort(key=lambda t: t[3])
pairs = pairs[:N_SAME]


def dist(a, b):
    s = 0.0
    for key, w in (("px", 1.0), ("iv", 2.0), ("act", 1.5), ("ramp", 1.0)):
        x, y = prof[a][key], prof[b][key]
        if x > 0 and y > 0:
            s += w * (math.log(x) - math.log(y)) ** 2
    return s


# 2) MATCHED, different names
for d in sorted([k for k in DN if k not in usedD], key=lambda k: -prof[k]["act"]):
    best = None
    for u in UPk:
        if u in usedU:
            continue
        # the MATCHED stage must honour separation too: without this it
        # re-paired the very ONDS case the same-name stage had just dropped.
        if u[0] == d[0] and abs((_date.fromisoformat(d[1])
                                 - _date.fromisoformat(u[1])).days) < MIN_APART:
            continue
        dd = dist(d, u)
        if best is None or dd < best[0]:
            best = (dd, u)
    if best and best[0] < 0.8:
        usedU.add(best[1]); pairs.append(("MATCHED", d, best[1], best[0]))
    if sum(1 for p in pairs if p[0] == "MATCHED") >= N_MATCH:
        break

FLD = ["pair_id", "pair_kind", "days_apart", "outcome", "sym", "anchor", "gap_pct", "spot",
       "case_iv", "case_option_premium", "case_ramp", "sessions_before",
       "trade_date", "side",
       "strike", "otm_pct", "expiry", "dte", "contracts", "option_px",
       "premium_usd", "ask_pct", "open_interest", "contract"]
with open("opposite_pairs.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=FLD); w.writeheader()
    for i, (kind, d, u, m) in enumerate(pairs, 1):
        for tag, k in (("DOWN", d), ("UP", u)):
            pr = prof[k]
            for x in sorted([z for z in rows[k] if z["sb"] <= NEAR], key=lambda z: -z["p"])[:TOPN]:
                tt = x["a"] + x["b"]
                otm = ((1 - x["K"] / x["S"]) if x["side"] == "P" else (x["K"] / x["S"] - 1)) * 100
                w.writerow(dict(
                    pair_id=i, pair_kind=kind,
                    days_apart=(int(m) if kind == "SAME-NAME" else ""), outcome=tag, sym=k[0], anchor=k[1],
                    gap_pct=round(gap[k], 1), spot=round(x["S"], 2),
                    case_iv=round(pr["iv"], 3),
                    case_option_premium=int(pr["act"]), case_ramp=round(pr["ramp"], 1),
                    sessions_before=x["sb"], trade_date=x["date"],
                    side=x["side"], strike=x["K"],
                    otm_pct=round(otm, 1), expiry=x["exp"], dte=int(x["dte"]),
                    contracts=int(x["v"]), option_px=x["px"], premium_usd=int(x["p"]),
                    ask_pct=(round(100 * x["a"] / tt) if tt > 0 else ""),
                    open_interest=(int(x["oi"]) if x["oi"] else ""),
                    contract=x["con"]))

L = []
L.append("OPPOSITE PAIRS - pre-event option tape, DOWN against UP")
L.append("=" * 78)
L.append("")
L.append("Each pair puts a big DOWN gap next to a big UP gap. SAME-NAME pairs are the")
L.append("same company in both roles, so liquidity, IV regime and strike grid cancel.")
L.append("Only the last %d sessions before the anchor are shown, largest trades first." % NEAR)
L.append("")
L.append("ask%% = share of volume traded at the ASK. 100 = entirely bought,")
L.append("0 = entirely sold. OTM%% = distance from spot in the direction the option")
L.append("pays, so negative means already in the money.")
L.append("")
L.append("Every pair's two anchors are at least %d days apart, so the two tapes" % MIN_APART)
L.append("share NO trades. Pairs closer than that were dropped: at 2 days apart the")
L.append("pre-event windows overlap and the identical trade appears in both halves.")
L.append("")
L.append("A decisive directional feature must separate the two halves of a pair.")
L.append("")
for i, (kind, d, u, m) in enumerate(pairs, 1):
    L.append("=" * 78)
    extra = ("%d days apart" % m) if kind == "SAME-NAME" else ("match distance %.3f" % m)
    L.append("PAIR %d   %s   (%s)" % (i, kind, extra))
    for tag, k in (("DOWN", d), ("UP  ", u)):
        pr = prof[k]
        L.append("")
        L.append("  %s  %-6s anchor %s   GAP %+.1f%%   spot $%.2f" %
                 (tag, k[0], k[1], gap[k], pr["px"]))
        L.append("        case IV %.2f   option premium $%.1fM   ramp %.1fx"
                 % (pr["iv"], pr["act"] / 1e6, pr["ramp"]))
        L.append("        %-4s%-5s%9s%8s%13s%5s%9s%12s%6s%9s"
                 % ("T-", "side", "strike", "OTM%", "expiry", "dte", "contr",
                    "premium$", "ask%", "OI"))
        for x in sorted([z for z in rows[k] if z["sb"] <= NEAR], key=lambda z: -z["p"])[:TOPN]:
            tt = x["a"] + x["b"]
            otm = ((1 - x["K"] / x["S"]) if x["side"] == "P" else (x["K"] / x["S"] - 1)) * 100
            L.append("        %-4d%-5s%9.2f%7.1f%%%13s%5.0f%9s%12s%6s%9s"
                     % (x["sb"], x["side"], x["K"], otm, x["exp"], x["dte"],
                        f"{int(x['v']):,}", f"{int(x['p']):,}",
                        ("%.0f" % (100 * x["a"] / tt)) if tt > 0 else "-",
                        f"{int(x['oi']):,}" if x["oi"] else "?"))
    L.append("")
open("opposite_pairs.txt", "w").write("\n".join(L) + "\n")
ns = sum(1 for p in pairs if p[0] == "SAME-NAME")
print("  wrote opposite_pairs.csv and opposite_pairs.txt")
print("  dropped %d same-name candidates for overlapping windows" % dropped_overlap)
print("  %d pairs: %d SAME-NAME, %d matched   (%d trade rows)"
      % (len(pairs), ns, len(pairs) - ns,
         sum(1 for _ in open("opposite_pairs.csv")) - 1))
