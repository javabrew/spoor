"""Does mb34 detect NON-merger events, or only the mergers it was fit on?

mb34 = share of trailing-20 call volume in the top two moneyness buckets.
Bucket edges are quantiles taken from TRAIN rows only (anchor < 2026-01-01),
which is how survivors.py cut them; the 60th percentile lands at ~1.12.

The test: rank every window by mb34, call the top TOP_FRAC a fire, and read
sensitivity (POS caught) against FPR (FAKE caught). LR = sens / FPR.

Reported three ways, because the fake pool is drawn from names with deep price
history and is therefore MORE liquid than the event names - the one control
that has killed artifacts all project:
  raw        every window
  liquid     only names appearing as BOTH a POS and a FAKE
  by type    merger / 1.01 / 8.01 / other, each against the same fakes
"""
import csv, math, random
from collections import defaultdict

TOP_FRAC = 0.14
MIN_VOL  = 1000          # mb34 is a SHARE; thin windows saturate at 1.00
random.seed(17)

rows = list(csv.DictReader(open("panel_mine.csv")))
win = defaultdict(list)
meta = {}
for r in rows:
    try:
        v = float(r["volume"] or 0); mny = float(r["moneyness"]); dte = float(r["dte"])
        sb = float(r["sessions_before"])
    except (ValueError, TypeError):
        continue
    if v <= 0 or dte < 7 or not (1 <= sb <= 20):
        continue
    k = (r["group"], r["sym"], r["anchor"])
    win[k].append((mny, v))
    meta[k] = r.get("items", "")

train_mny = [m for k, vs in win.items() if k[2] < "2026-01-01" for m, _ in vs]
train_mny.sort()
edge = train_mny[int(len(train_mny) * 0.60)]          # top-2-of-5 bucket edge
print(f"moneyness edge from TRAIN quantile 0.60 : {edge:.4f}")

feat = {}
for k, vs in win.items():
    tv = sum(v for _, v in vs)
    if tv < MIN_VOL:
        continue
    feat[k] = sum(v for m, v in vs if m >= edge) / tv

POS = {k: v for k, v in feat.items() if k[0] == "POS"}
FAK = {k: v for k, v in feat.items() if k[0] == "FAKE"}
print(f"windows clearing the {MIN_VOL:,}-contract floor: "
      f"POS {len(POS)}  FAKE {len(FAK)}\n")

def lr(pos, fak, lbl):
    if len(pos) < 15 or len(fak) < 30:
        print(f"  {lbl:<34} n={len(pos):>3}  too few"); return
    thr = sorted(fak.values())[int(len(fak) * (1 - TOP_FRAC))]
    sens = sum(1 for v in pos.values() if v >= thr) / len(pos)
    fpr  = sum(1 for v in fak.values() if v >= thr) / len(fak)
    L = sens / fpr if fpr else float("nan")
    bs = []
    pv, fv = list(pos.values()), list(fak.values())
    for _ in range(2000):
        p = [random.choice(pv) for _ in pv]; f = [random.choice(fv) for _ in fv]
        t = sorted(f)[int(len(f) * (1 - TOP_FRAC))]
        s_ = sum(1 for v in p if v >= t) / len(p)
        r_ = sum(1 for v in f if v >= t) / len(f)
        if r_: bs.append(s_ / r_)
    bs.sort()
    lo, hi = bs[int(len(bs) * .025)], bs[int(len(bs) * .975)]
    print(f"  {lbl:<34} n={len(pos):>3}  catch {sens:>5.0%}  FPR {fpr:>5.0%}"
          f"  LR {L:>5.2f}  CI [{lo:.2f}, {hi:.2f}]")

print("RAW")
lr(POS, FAK, "all events")

pn = {k[1] for k in POS}; fn = {k[1] for k in FAK}
both = pn & fn
print(f"\nLIQUIDITY CONTROL  ({len(both)} names appear as both)")
lr({k: v for k, v in POS.items() if k[1] in both},
   {k: v for k, v in FAK.items() if k[1] in both}, "all events, matched names")

def kind(it):
    if it == "merger": return "merger"
    if "1.01" in it:   return "1.01 material agreement"
    if "8.01" in it:   return "8.01 other / FDA"
    return "other item codes"

print("\nBY EVENT TYPE (same fake pool)")
grp = defaultdict(dict)
for k, v in POS.items():
    grp[kind(meta[k])][k] = v
for g in ("merger", "1.01 material agreement", "8.01 other / FDA", "other item codes"):
    if grp[g]: lr(grp[g], FAK, g)

print("\nMERGER vs NON-MERGER  <- the generalisation test")
lr({k: v for k, v in POS.items() if meta[k] == "merger"}, FAK, "mergers (what mb34 was fit on)")
lr({k: v for k, v in POS.items() if meta[k] != "merger"}, FAK, "everything else (held out)")

print("\n" + "="*72)
print("BY EVENT TYPE, WITH THE LIQUIDITY CONTROL  <- the honest read")
print("  (POS and FAKE both restricted to names appearing as both)\n")
for g in ("merger", "1.01 material agreement", "8.01 other / FDA", "other item codes"):
    sub = {k: v for k, v in grp[g].items() if k[1] in both}
    nm = {k[1] for k in sub}
    lr(sub, {k: v for k, v in FAK.items() if k[1] in nm}, g)
print()
nonm = {k: v for k, v in POS.items() if meta[k] != "merger" and k[1] in both}
nmn = {k[1] for k in nonm}
lr(nonm, {k: v for k, v in FAK.items() if k[1] in nmn}, "ALL non-merger, matched")
mg = {k: v for k, v in POS.items() if meta[k] == "merger" and k[1] in both}
mgn = {k[1] for k in mg}
lr(mg, {k: v for k, v in FAK.items() if k[1] in mgn}, "mergers, matched")
