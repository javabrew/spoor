#!/usr/bin/env python3.12
"""Monthly 5-minute collection. Driven by launchd com.local.spoor-parts.

WHY MONTHLY IS MANDATORY, not a convenience: 5-minute retention is a hard
90-day server-side date. A case not collected inside its window is lost
permanently - no amount of later work recovers it. Every historical result in
this project lives on a pool whose 5-minute data has already expired
(five-min-apples-blocked), which is exactly the mistake this job exists to stop
repeating.

Each run walks parts until it stops finding new cases, so the same job both
backfills the current window and keeps up month to month.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import subprocess, sys, pathlib, csv, time
from collections import defaultdict
from datetime import date

H = pathlib.Path(SPOOR_HOME)
PY = "/opt/homebrew/opt/python@3.12/bin/python3.12"
PER = 25
MAX_PARTS = 8                      # 8 x 125 = 1,000 cases is a generous ceiling
LOG = H / "parts_monthly.log"


def counts():
    f = H / "panel_parts.csv"
    if not f.exists():
        return {}
    seen = defaultdict(set)
    with f.open() as fh:
        for r in csv.DictReader(fh):
            seen[r["grp"]].add((r["sym"], r["anchor"]))
    return {k: len(v) for k, v in sorted(seen.items())}


def log(msg):
    line = "%s  %s" % (date.today().isoformat(), msg)
    print(line, flush=True)
    with LOG.open("a") as fh:
        fh.write(line + "\n")


def main():
    before = counts()
    log("START  panel has %s" % (before or "nothing"))
    for part in range(1, MAX_PARTS + 1):
        pre = sum(counts().values())
        r = subprocess.run([PY, str(H / "parts.py"), str(part), str(PER)],
                           cwd=str(H), capture_output=True, text=True,
                           timeout=4 * 3600)
        post = sum(counts().values())
        log("part %d: exit %d, +%d cases" % (part, r.returncode, post - pre))
        if r.returncode != 0:
            log("  stderr tail: %s" % (r.stderr or "")[-400:].replace("\n", " | "))
        if post == pre:
            log("part %d added nothing - stopping" % part)
            break
        time.sleep(5)
    after = counts()
    log("DONE   panel has %s" % after)
    for k in sorted(set(before) | set(after)):
        d = after.get(k, 0) - before.get(k, 0)
        if d:
            log("  %-14s %+d  -> %d" % (k, d, after.get(k, 0)))


if __name__ == "__main__":
    main()
