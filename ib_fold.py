"""Fold an IB backfill file (ib_tns_day.py output) into DX_optprint_pertrade_fwd.csv.

Rows are marked recv_utc = "IB_BACKFILL <utc>" so they can always be told apart:
no aggressor, no NBBO, whole-second timestamps, IB venue names. A row whose
(contract, second) already has a dxFeed print on the tape is skipped, so the
fold never doubles a session the live collector did see.
Backs the tape up first. Usage: python3.12 ib_fold.py IB_optprint_<date>.csv
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, shutil, sys, pathlib
from datetime import datetime, timezone
H = pathlib.Path(SPOOR_HOME)
src = H / sys.argv[1]; dst = H / "DX_optprint_pertrade_fwd.csv"
rows = list(csv.DictReader(open(src)))
days = {r["trade_utc"][:10] for r in rows}
if not rows:
    raise SystemExit(f"  {src.name} has no prints - nothing folded, tape untouched")
bak = dst.with_name(dst.name + ".bak-preIB-" + "-".join(sorted(days)))
shutil.copy2(dst, bak)
cols = next(csv.reader(open(dst)))
have = {(r["event_symbol"], r["trade_utc"][:19]) for r in csv.DictReader(open(dst))
        if r["trade_utc"][:10] in days}
stamp = "IB_BACKFILL " + datetime.now(timezone.utc).isoformat()
n = skip = 0
with open(dst, "a", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=cols)
    for r in rows:
        if (r["event_symbol"], r["trade_utc"][:19]) in have: skip += 1; continue
        d = {c: "" for c in cols}
        d.update(recv_utc=stamp, event_symbol=r["event_symbol"], under=r["under"],
                 expiry=r["expiry"], side=r["side"], strike=r["strike"],
                 trade_utc=r["trade_utc"], price=r["price"], size=int(float(r["size"])),
                 exchange_code=r["exchange_code"],
                 exchange_sale_conditions=r["exchange_sale_conditions"], ext_hours="False")
        w.writerow(d); n += 1
print(f"  folded {n} IB prints, skipped {skip} already on tape; backup {bak.name}")
