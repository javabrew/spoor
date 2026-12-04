"""IS THE *SIDE* OF THE RAMP INFORMATIVE? First look.

The established null: a volume ramp before earnings is already priced, because
everyone sees volume ([[ramp-is-already-priced]]). Nobody sees WHICH SIDE the
ramp is on. A 5x volume ramp that is 90% ask-side is a different object from one
that is 50/50.

Only testable since 2026-11-15, when bid_volume/ask_volume were first collected.

PRE-DECLARED FEATURES, three, no more:
  F1  ask_share_late   ask/(ask+bid) over the final 2 pre-anchor sessions
  F2  ask_share_delta  F1 minus ask share over the 5 sessions before those
  F3  ask_vol_ramp     ask-side volume in the last 2 sessions divided by its
                       own mean over the prior 5  (a SIGNED version of the
                       volume ramp)

SELECTION, pre-declared: within a case take the CALL contract with the largest
late-window ask-side volume, requiring >= 10 contracts of ask volume in the
window so the ratio is not noise.

CEILING: the same selection and scoring run on shuffled labels, 2,000 draws.
"Every chain has a sweet spot" - selecting a maximum ALWAYS finds something, so
the permutation must repeat the selection, not just the scoring.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, math, pathlib, random, statistics as st, sys
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
CAND = H / "DX_optcandle_perday_oct26.signed.csv"
BREACHED = {("KNSA", "2026-10-27"), ("AXGN", "2026-10-28")}
MIN_ASK_WIN = 10.0

def nd(s):
    s = (s or "").strip()
    return "%s-%s-%s" % (s[:4], s[4:6], s[6:8]) if len(s) == 8 and s.isdigit() else s

cases = {}
for r in csv.DictReader((H / "playground_cases.csv").open()):
    if r["scheduled"] != "yes" or (r["sym"], r["anchor"]) in BREACHED: continue
    try: g = float(r["gap"])
    except Exception: continue
    cases[(r["sym"], r["anchor"])] = g

ser = defaultdict(dict)       # (sym, expiry, strike) -> date -> (vol, bid, ask)
for r in csv.DictReader(CAND.open()):
    if r["side"] != "C": continue
    try:
        v = float(r["volume"]); bv = float(r["bid_volume"]); av = float(r["ask_volume"])
    except Exception: continue
    if v <= 0: continue
    ser[(r["under"], nd(r["expiry"]), "%.2f" % float(r["strike"]))][nd(r["date"])] = (v, bv, av)

def feats(sym, anchor):
    """best contract in the case by late-window ask volume, and its three features"""
    best = None
    for k, s in ser.items():
        if k[0] != sym: continue
        ds = sorted(d for d in s if d < anchor)
        if len(ds) < 4: continue
        late, early = ds[-2:], ds[-7:-2]
        if not early: continue
        la = sum(s[d][2] for d in late); lb = sum(s[d][1] for d in late)
        if la < MIN_ASK_WIN: continue
        ea = sum(s[d][2] for d in early); eb = sum(s[d][1] for d in early)
        f1 = la / (la + lb) if (la + lb) > 0 else None
        f2 = f1 - (ea / (ea + eb)) if (ea + eb) > 0 and f1 is not None else None
        f3 = (la / 2.0) / max(ea / len(early), 0.5)
        if f1 is None: continue
        if best is None or la > best[0]:
            best = (la, f1, f2, f3, k)
    return best

rows = []
for (sym, anchor), gap in cases.items():
    b = feats(sym, anchor)
    if b is None: continue
    rows.append(dict(sym=sym, anchor=anchor, gap=gap, askvol=b[0],
                     f1=b[1], f2=b[2], f3=b[3], k=b[4]))
print("  %d of %d scheduled cases have a measurable signed ramp\n" % (len(rows), len(cases)))
lab = {i: (r["gap"] >= 10) for i, r in enumerate(rows)}
nUP = sum(lab.values())
print("  %d UP10 among them = %.1f%% base rate" % (nUP, 100 * nUP / len(rows)))
print("  (coverage check - UP10 share of the measurable set vs the full set: %.1f%% vs %.1f%%)\n"
      % (100 * nUP / len(rows),
         100 * sum(1 for g in cases.values() if g >= 10) / len(cases)))

def auc(vals, labs):
    pos = [v for v, l in zip(vals, labs) if l]; neg = [v for v, l in zip(vals, labs) if not l]
    if not pos or not neg: return 0.5
    n = d = 0
    for a in pos:
        for b in neg:
            d += 1; n += 1 if a > b else 0.5 if a == b else 0
    return n / d

labs = [lab[i] for i in range(len(rows))]
NAMES = {"f1": "ask share, final 2 sessions",
         "f2": "ask share RISE vs prior 5",
         "f3": "ask-volume ramp (signed)"}
print("  %-30s %7s %9s %9s %9s %9s"
      % ("feature", "AUC", "perm med", "perm p95", "perm max", "p"))
random.seed(17)
for f in ("f1", "f2", "f3"):
    vals = [r[f] if r[f] is not None else 0.0 for r in rows]
    obs = auc(vals, labs)
    draws = []
    for _ in range(2000):
        sl = labs[:]; random.shuffle(sl)
        draws.append(auc(vals, sl))
    draws.sort()
    p = sum(1 for x in draws if x >= obs - 1e-12) / len(draws)
    print("  %-30s %7.3f %9.3f %9.3f %9.3f %9.4f"
          % (NAMES[f], obs, draws[len(draws)//2], draws[int(.95*len(draws))], max(draws), p))
print()
print("  TOP 8 CASES BY 'ask share, final 2 sessions':")
for r in sorted(rows, key=lambda x: -x["f1"])[:8]:
    print("    %-5s %s  ask share %4.0f%%  rise %+5.0f pt  ramp %5.1fx  askvol %5.0f  -> gap %+6.1f%%"
          % (r["sym"], r["anchor"], 100*r["f1"], 100*(r["f2"] or 0), r["f3"], r["askvol"], r["gap"]))
print()
print("  TOP 8 BY 'ask share RISE':")
for r in sorted(rows, key=lambda x: -(x["f2"] or -9))[:8]:
    print("    %-5s %s  ask share %4.0f%%  rise %+5.0f pt  ramp %5.1fx  askvol %5.0f  -> gap %+6.1f%%"
          % (r["sym"], r["anchor"], 100*r["f1"], 100*(r["f2"] or 0), r["f3"], r["askvol"], r["gap"]))
