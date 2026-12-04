#!/usr/bin/env python3.12
"""Collect the >=5% pool. Walks parts until an arm runs dry.

The >=10% threshold was a trading constraint on a detection problem
(five-percent-threshold). At >=5%, with dormancy aligned to 5% and one event
per company per arm, 267 AMBUSH_DOWN and 189 AMBUSH_UP cases are available
inside the current retention period - enough to detect AUC 0.58 at 80% power,
against 41 months of waiting at the old threshold.

Each part takes 25 per arm, so ~11 parts exhausts the UP arm. Resumable:
parts.py skips (sym, anchor) pairs already in panel_parts.csv.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, subprocess, sys, time
from collections import defaultdict
from datetime import datetime

H = pathlib.Path(SPOOR_HOME)
PY = "/opt/homebrew/opt/python@3.12/bin/python3.12"
LOG = H / "run5pct.log"
MAX_PARTS = int(sys.argv[1]) if len(sys.argv) > 1 else 12


def counts():
    f = H / "panel_parts.csv"
    if not f.exists():
        return {}
    s = defaultdict(set)
    with f.open() as fh:
        for r in csv.DictReader(fh):
            s[r["grp"]].add((r["sym"], r["anchor"]))
    return {k: len(v) for k, v in sorted(s.items())}


def log(m):
    line = "%s  %s" % (datetime.now().strftime("%H:%M:%S"), m)
    print(line, flush=True)
    with LOG.open("a") as fh:
        fh.write(line + "\n")


if __name__ == "__main__":
    log("START  %s" % (counts() or "empty"))
    for part in range(1, MAX_PARTS + 1):
        before = sum(counts().values())
        t0 = time.time()
        r = subprocess.run([PY, str(H / "parts.py"), str(part), "25"],
                           cwd=str(H), capture_output=True, text=True,
                           timeout=4 * 3600)
        after = sum(counts().values())
        log("part %-2d exit %d  +%d cases  %.0f min" % (part, r.returncode,
                                                        after - before, (time.time() - t0) / 60))
        if r.returncode != 0:
            log("   stderr: %s" % (r.stderr or "")[-250:].replace("\n", " | "))
        if after == before:
            log("part %d added nothing - arms exhausted" % part)
            break
        time.sleep(3)
    log("DONE  %s" % counts())
