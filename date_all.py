"""Date all 228 acquisition targets, CLEAN. Explicit rules, every rejection shown.

METHOD, the one that worked on the 52:
  for every merger-specific filing F a name has
      candidate A = the latest 8-K item 1.01 with A <= F and F - A <= 200 days
  score each candidate by the price gap at A, keep the best one per name

Item 1.01 is "Entry into a Material Definitive Agreement", filed within four
business days. It also covers credit facilities and leases, which is why it must
be anchored to a merger filing rather than taken on its own.

EXCLUSIONS - the "clean" part. Each is counted and listed:
  no price history         cannot verify anything
  price < $3               penny stock; the user: "Exclude penny stocks. Be serious"
  gap > 150%               a split or reverse split, not a deal (LXP read +405%)
  gap < -5%               the stock FELL; an acquirer or a terminated deal
  gap < 3% and lag > 90d   weak on both legs. A no-gap announcement is kept only
                           when the proxy follows fast, which is the LEAKED-deal
                           case - NSC and CZR were both reported before the
                           formal announcement and had nothing left to gap.
  earnings-ambiguous       within 2 days of an 8-K item 2.02 AND gap < 10%.
                           A real deal announced alongside results gaps hard;
                           a small move on an earnings date is just earnings.

Earnings dates come from item 2.02 in the same filing cache - no extra fetch.

Writes events_all.json

Usage:  python3.12 study/spoor/date_all.py
"""
import json
import pathlib
import statistics
from collections import defaultdict
from datetime import date

H = pathlib.Path(__file__).parent
D = H / "data"
MERGER = {"PREM14A", "DEFM14A", "SC 14D9", "SC 13E3",
          "PREM14C", "DEFM14C", "SC TO-T"}
iso = lambda s: date(*map(int, s.split("-")))


def main():
    fil = json.loads((D / "filings.json").read_text())
    px = json.loads((D / "ma_px_big.json").read_text())
    hb = json.loads((D / "hist_big.json").read_text())

    def gap_at(sym, d):
        ser = px.get(sym) or hb.get(sym)
        if not ser:
            return None, None
        ks = sorted(ser)
        before = [k for k in ks if k < d]
        after = [k for k in ks if k >= d]
        if not before or not after:
            return None, None
        p0 = ser[before[-1]]
        p1 = max(ser[k] for k in after[:3])
        return (p1 / p0 - 1 if p0 else None), p0

    keep, rej = {}, defaultdict(list)
    for sym, f in fil.items():
        if not isinstance(f, list):
            rej["no filings"].append(sym); continue
        mg = sorted({d for form, it, d in f if form in MERGER})
        if not mg:
            rej["no merger filing"].append(sym); continue
        e101 = sorted({d for form, it, d in f if form == "8-K" and "1.01" in it})
        e202 = {d for form, it, d in f if form == "8-K" and "2.02" in it}
        cands = []
        for F in mg:
            prior = [a for a in e101 if a <= F and (iso(F) - iso(a)).days <= 200]
            if prior:
                A = max(prior)
                cands.append((A, F, (iso(F) - iso(A)).days))
        if not cands:
            rej["no item 1.01 before any merger filing"].append(sym); continue
        scored = []
        for A, F, lag in cands:
            g, p0 = gap_at(sym, A)
            if g is None:
                continue
            scored.append((g, A, F, lag, p0))
        if not scored:
            rej["no price history"].append(sym); continue
        g, A, F, lag, p0 = max(scored)
        tag = f"{sym} {A} gap{g:+.0%} ${p0:.2f} lag{lag}d"
        if p0 < 3.0:
            rej["price < $3 (penny)"].append(tag); continue
        if g > 1.50:
            rej["gap > 150% (split artifact)"].append(tag); continue
        if g < -0.05:
            rej["stock FELL (acquirer or broken deal)"].append(tag); continue
        if g < 0.03 and lag > 90:
            rej["weak: no gap and slow proxy"].append(tag); continue
        if any(abs((iso(x) - iso(A)).days) <= 2 for x in e202) and g < 0.10:
            rej["earnings-ambiguous"].append(tag); continue
        keep[sym] = {"date": A, "gap": round(g, 4), "px": round(p0, 2),
                     "merger_filing": F, "lag": lag}

    (H / "events_all.json").write_text(json.dumps(keep, indent=0))
    print(f"KEPT {len(keep)} of {len(fil)} targets\n")
    print("REJECTIONS")
    for k, v in sorted(rej.items(), key=lambda kv: -len(kv[1])):
        print(f"  {k:<40}{len(v):>4}")
    print()
    for k, v in sorted(rej.items(), key=lambda kv: -len(kv[1])):
        if k in ("no merger filing", "no item 1.01 before any merger filing",
                 "no price history"):
            print(f"  {k}: {' '.join(sorted(x.split()[0] for x in v))}\n")
        else:
            print(f"  {k}:")
            for x in sorted(v):
                print(f"    {x}")
            print()
    g = [v["gap"] for v in keep.values()]
    print(f"KEPT gap distribution: median {statistics.median(g):.0%}, "
          f"min {min(g):.0%}, max {max(g):.0%}")
    yrs = defaultdict(int)
    for v in keep.values():
        yrs[v["date"][:4]] += 1
    print("  by year: " + "  ".join(f"{k}:{v}" for k, v in sorted(yrs.items())))


if __name__ == "__main__":
    main()
