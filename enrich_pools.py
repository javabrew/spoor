"""Measure candidate enrichment pools the way the strategic-review pool was measured.

The strategic-review pool raises P(acquired within 12 months) from a ~5% base
to 31%, a 16x enrichment - but it covers only 9 of our 98 tradeable deals, so
it supplies about three trades a year. Pool expansion is worth more than any
model improvement attempted today: it multiplies trade count without touching
the payoff or the liquidity constraint.

Three candidates testable on data already collected:

  CEO_EXIT     8-K item 5.02 (officer departure). A board that removes a chief
               executive without a named successor is often preparing a sale.
               filings.json already carries every item code.
  CONCENTRATION  companies disclosing >20% revenue from one customer. Being
               dependent on a single buyer makes you a target for that buyer or
               for a consolidator. The lists were built during the universe
               construction and never used.
  SECTOR_WAVE  if peers in the same SIC code were acquired recently, the rest
               are targets. Computed from our own verified event list.

THE MEASUREMENT, identical for each so the numbers are comparable:
  enrichment = P(acquired within 12m | in pool) / P(acquired within 12m | not)
  coverage   = share of our 98 tradeable deals the pool contains
  product    = enrichment x coverage is what decides the trade count

A pool is only useful if BOTH are decent: 16x at 9% coverage is three deals a
year, and 3x at 50% coverage would be better.

Usage:  python3.12 study/spoor/enrich_pools.py
"""
import json
import pathlib
from collections import defaultdict
from datetime import date, timedelta

H = pathlib.Path(__file__).parent
D = H / "data"


def load_json(name):
    p = D / name
    if not p.exists():
        p = H / name
    return json.loads(p.read_text()) if p.exists() else None


def main():
    tr = load_json("events_tradeable.json") or {}
    deals = {s: date.fromisoformat(v["date"]) for s, v in tr.items()}
    fil = load_json("filings.json") or {}
    universe = set(fil) | set(deals)
    print(f"  universe with filing history: {len(universe)} names")
    print(f"  tradeable deals: {len(deals)}\n")

    pools = {}

    # 1 - CEO / officer departure, 8-K item 5.02
    ceo = defaultdict(list)
    for sym, rows in fil.items():
        if not isinstance(rows, list):
            continue
        for rec in rows:
            try:
                form, item, d = rec[0], rec[1], rec[2]
            except (TypeError, IndexError):
                continue
            if form and str(form).startswith("8-K") and item and "5.02" in str(item):
                ceo[sym].append(d)
    pools["CEO_EXIT (8-K 5.02)"] = {s: min(v) for s, v in ceo.items() if v}

    # 2 - customer concentration / single-customer dependence
    for fn, lab in (("concentration_hits.json", "CONCENTRATION >20%"),
                    ("dependence_hits.json", "CUSTOMER DEPENDENCE")):
        raw = load_json(fn)
        if not raw:
            continue
        if isinstance(raw, dict):
            syms = {k: None for k in raw}
        else:
            syms = {}
            for r in raw:
                if isinstance(r, dict):
                    s = r.get("sym") or r.get("ticker")
                    if s:
                        syms[s] = r.get("date") or r.get("filed")
                elif isinstance(r, str):
                    syms[r] = None
        pools[lab] = syms

    # 3 - sector consolidation wave, from our own event list
    sic = load_json("sic.json") or {}
    if sic:
        bysic = defaultdict(list)
        for s, dt in deals.items():
            if s in sic:
                bysic[sic[s]].append((dt, s))
        wave = {}
        for code, lst in bysic.items():
            if len(lst) < 2:
                continue
            for s in universe:
                if sic.get(s) != code or s in wave:
                    continue
                wave[s] = min(dt for dt, _ in lst)
        pools["SECTOR WAVE (>=2 peers)"] = wave
    else:
        print("  (no sic.json - sector wave needs SIC codes, skipped)\n")

    print(f"  {'pool':<26}{'names':>7}{'in univ':>9}{'deals':>7}"
          f"{'P(deal)':>9}{'enrich':>8}{'coverage':>10}{'product':>9}")
    print("  " + "-" * 86)
    base_deals = len(deals)
    for lab, syms in pools.items():
        inu = [s for s in syms if s in universe]
        if len(inu) < 10:
            print(f"  {lab:<26}{len(syms):>7}{len(inu):>9}   too few in universe")
            continue
        hit = []
        for s in inu:
            if s not in deals:
                continue
            d0 = syms.get(s)
            if d0:
                try:
                    if date.fromisoformat(str(d0)[:10]) > deals[s]:
                        continue          # condition postdates the deal
                except ValueError:
                    pass
            hit.append(s)
        p_in = len(hit) / len(inu)
        out = [s for s in universe if s not in syms]
        p_out = sum(1 for s in out if s in deals) / max(len(out), 1)
        enr = p_in / p_out if p_out > 0 else float("nan")
        cov = len(hit) / base_deals
        print(f"  {lab:<26}{len(syms):>7}{len(inu):>9}{len(hit):>7}"
              f"{p_in:>8.1%}{enr:>8.2f}x{cov:>9.0%}{enr*cov:>9.2f}")
    print(f"\n  for reference, strategic review: 16x enrichment, 9% coverage, "
          f"product 1.44")
    print(f"  product is what sets trade count; a bigger pool at lower")
    print(f"  enrichment can beat a tiny pool at 16x.")


if __name__ == "__main__":
    main()
