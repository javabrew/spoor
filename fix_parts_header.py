"""Repair the panel_parts.csv header after a schema change.

`cal` and `match` were added to FIELDS while the file already existed, so the
header stayed at 18 columns while new rows carry 20. The two new fields are
APPENDED, so DictReader still returns the original 18 correctly and no analysis
was wrong - but the new fields are unreachable by name and a strict parser sees
1.79M malformed rows.

Rewriting the header in place is unsafe while a collector is appending, so this
is a separate step: run it only when no collector is running. DictReader then
gives cal/match = None for the older rows, which is the correct reading - they
predate the fields.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, os, pathlib, subprocess, sys

H = pathlib.Path(SPOOR_HOME)
F = H / "panel_parts.csv"
NEW = ["part", "grp", "sym", "anchor", "gap", "side", "contract", "expiry",
       "strike", "ts", "date", "close", "volume", "bid_volume", "ask_volume",
       "open_interest", "iv", "vwap", "cal", "match"]

busy = subprocess.run(["pgrep", "-f", "parts.py"], capture_output=True).returncode == 0
if busy:
    sys.exit("  a collector is running - rerun when it finishes")
with F.open() as fh:
    hdr = fh.readline().rstrip("\n").split(",")
if hdr == NEW:
    sys.exit("  header already correct (%d cols)" % len(hdr))
print("  header is %d cols, rewriting to %d" % (len(hdr), len(NEW)))
tmp = F.with_suffix(".csv.tmp")
with F.open() as src, tmp.open("w") as dst:
    src.readline()
    dst.write(",".join(NEW) + "\n")
    while True:
        chunk = src.read(1 << 22)
        if not chunk:
            break
        dst.write(chunk)
os.replace(tmp, F)
n = bad = 0
with F.open(newline="") as fh:
    rd = csv.reader(fh); next(rd)
    for row in rd:
        n += 1
        if len(row) not in (18, 20):
            bad += 1
print("  done: %s rows, %d with an unexpected column count" % (f"{n:,}", bad))
