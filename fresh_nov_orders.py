"""FRESHNOV prints -> ORDERS. The IB-sourced twin of tns_clean.py.

THE UNIT IS AN ORDER, NOT A PRINT. One order sweeping four venues prints four
times; counting prints makes one decision look like four and inflates every size
measure ([[order-reconstruction-method]]). Prints are grouped on
contract + timestamp + price, exactly as tns_clean.py does.

WHY A SEPARATE SCRIPT. tns_clean.py reads the dxFeed TimeAndSale schema
(exchange_sale_conditions, aggressor_side, spread_leg, bid/ask at 100%) and
writes the live forward product. FRESHNOV is IB reqHistoricalTicks: it carries
the OPRA code and the venue but NO aggressor side and NO quote. Retrofitting
tns_clean would risk the running daily chain for no gain.

LEG TYPE. Code sets taken from tns_clean.py's CODE, not its docstring - they
disagree on `n` and `k` and the code is what runs:
    MULTI  = f g i j o h p
    SINGLE = I a c S b e k n v l
A BLANK CODE IS SINGLE-LEG, NOT UNKNOWN: IB drops uppercase `I` (SINGLE-LEG AUTO
ELECTRONIC) from specialConditions, so a blank is an I
([[opra-condition-codes-give-leg-type]]).

SAME-INSTANT MATCHING, a SECOND and INDEPENDENT spread test. A blank means "not
known to be multi-leg", never "known to be outright". If another contract in the
same underlying trades at the same instant, this order is probably a spread leg
the code did not mark. Measured at 4.4-5.7% contamination on an earlier slice.

NO SIGNING. There is no aggressor side here - clause i (trader-initiated long)
CANNOT be evaluated from this file. That needs a per-trade BID_ASK request and
is a separate, targeted pass over the SURVIVORS only.

Usage: python3.12 fresh_nov_orders.py [in.csv] [out.csv]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, sys
from collections import defaultdict, Counter

H   = pathlib.Path(SPOOR_HOME)
SRC = H / (sys.argv[1] if len(sys.argv) > 1 else "FRESHNOV_ticks.csv")
DST = H / (sys.argv[2] if len(sys.argv) > 2 else "FRESHNOV_orders.csv")
MULTI  = {"f","g","i","j","o","h","p"}
SINGLE = {"I","a","c","S","b","e","k","n","v","l"}
COLS = ["sym","anchor","date","expiry","strike","side","ts","price","lots",
        "premium","n_prints","n_venues","code","leg_type","leg_src",
        "n_contracts_at_instant","outright","spot_prev","moneyness"]

def f(x, d=None):
    try: return float(x)
    except (TypeError, ValueError): return d

grp = defaultdict(list); dropped = Counter()
for r in csv.DictReader(SRC.open()):
    if f(r.get("size"), 0) <= 0 or f(r.get("price"), 0) <= 0:
        dropped["zero size/price"] += 1; continue
    grp[(r["sym"], r["date"], r["expiry"], r["strike"], r["side"],
         r["ts"], r["price"])].append(r)

# how many DISTINCT contracts in this underlying traded at this exact instant
inst = defaultdict(set)
for k, ps in grp.items():
    inst[(k[0], k[5])].add((k[2], k[3], k[4]))

rows = []
for k, ps in grp.items():
    sym, date, exp, K, side, ts, px = k
    codes = {(x.get("cond") or "").strip() for x in ps} - {""}
    if   codes & MULTI:  lt, lsrc = "MULTI",  "STATED"
    elif codes & SINGLE: lt, lsrc = "SINGLE", "STATED"
    elif not codes:      lt, lsrc = "SINGLE", "INFERRED_BLANK"
    else:                lt, lsrc = "UNKNOWN","STATED"
    lots = sum(int(f(x["size"], 0)) for x in ps)
    nci  = len(inst[(sym, ts)])
    # OUTRIGHT requires BOTH tests to pass: the code does not say multi-leg AND
    # nothing else in the name traded at the same instant.
    outright = int(lt == "SINGLE" and nci == 1)
    sp = f(ps[0].get("spot_prev"))
    rows.append({"sym": sym, "anchor": ps[0]["anchor"], "date": date,
        "expiry": exp, "strike": K, "side": side, "ts": ts, "price": px,
        "lots": lots, "premium": round(f(px, 0) * lots * 100, 2),
        "n_prints": len(ps), "n_venues": len({x.get("exch") for x in ps}),
        "code": "|".join(sorted(codes)), "leg_type": lt, "leg_src": lsrc,
        "n_contracts_at_instant": nci, "outright": outright,
        "spot_prev": sp,
        "moneyness": round(f(K, 0) / sp, 4) if sp else ""})

rows.sort(key=lambda r: (r["sym"], r["date"], r["ts"]))
with DST.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=COLS, extrasaction="ignore")
    w.writeheader()
    for r in rows: w.writerow(r)

print("  %d prints -> %d ORDERS   (%d names, %d cases)"
      % (sum(len(v) for v in grp.values()), len(rows),
         len({r["sym"] for r in rows}), len({(r["sym"],r["anchor"]) for r in rows})))
if dropped: print("  dropped:", dict(dropped))
lt = Counter(r["leg_type"] for r in rows)
print("  leg type: " + "  ".join("%s %d (%.1f%%)" % (k, v, 100*v/len(rows))
                                 for k, v in lt.most_common()))
blank = sum(1 for r in rows if r["leg_src"] == "INFERRED_BLANK")
print("  of which SINGLE inferred from a blank code: %d (%.1f%%)" % (blank, 100*blank/len(rows)))
co = sum(1 for r in rows if r["leg_type"] == "SINGLE" and r["n_contracts_at_instant"] > 1)
print("  SINGLE by code but CO-TRADING at the same instant (hidden spread legs): %d (%.1f%% of SINGLE)"
      % (co, 100*co/max(lt['SINGLE'],1)))
print("  OUTRIGHT (both tests pass): %d (%.1f%%)"
      % (sum(r["outright"] for r in rows), 100*sum(r["outright"] for r in rows)/len(rows)))
print("  -> %s" % DST.name)
