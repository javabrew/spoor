"""THE single definition of a THIN case. Imported by the worklist builder and
by every watcher, so the two can never disagree again.

2026-11-13: FOUR separate rules got enforced in two places and changed in one.
  1. thin: builder used worklist order counts, watcher used playground counts
     -> watcher reported a STALL at 82% while the run was fine
  2. the dOI window: strict in one script, loose in another
  3. the premium floor: removed from the worklist, still passed as argv to
     fill_quotes_all, which FILTERS BY IT
  4. the thin ordering: expiry-first in the builder, thin-first in the brief
Everything a filter depends on lives HERE now.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, statistics as st
from collections import defaultdict, Counter
H = pathlib.Path(SPOOR_HOME)

def load():
    V = defaultdict(list)
    for r in csv.DictReader((H/"scan_log.csv").open()):
        try: V[r["sym"]].append(float(r["vol20"]))
        except Exception: pass
    vol = {s: st.median(v) for s, v in V.items()}
    pgo = Counter()
    for r in csv.DictReader((H/"playground_orders.csv").open()):
        pgo[(r["sym"], r["anchor"])] += 1
    return vol, pgo

VOL, PGO = load()

def is_thin(sym, anchor):
    """vol20 < 2,000, or unclassified with <=200 playground orders."""
    v = VOL.get(sym)
    if v is not None: return v < 2000
    return 0 < PGO.get((sym, anchor), 0) <= 200

# THE PREMIUM FLOOR FOR TESTING. The user, 2026-11-13: "below 5000 is ok,
# below 500 you can ignore in testing." Below $500 the thin-band orders run
# $1 to $495, median $160 - not positions. 48% of thin orders sit below it.
# fill_quotes_all.py takes this as argv[1]; sealed_backfill.sh passes it;
# every watcher imports it. One number, one place.
MIN_PREMIUM = 500.0

def premium_ok(premium):
    try: return float(premium) >= MIN_PREMIUM
    except (TypeError, ValueError): return False

def is_tradeable(sym):
    """vol20 >= 250. Below that a chain has no options in it - BLKB at 11."""
    v = VOL.get(sym)
    return v is None or v >= 250


# ---------------------------------------------------------------------------
# THE OI CONSISTENCY GATE. ONE IMPLEMENTATION, for the reason this file exists:
# four filters once got enforced in two places and changed in one.
#
# |dOI| <= volume is ARITHMETIC. Every trade has a buyer and a seller, each
# independently opening or closing, so open interest cannot move by more than
# the contracts that changed hands.
#
# AND THE LOWER BOUND, which AMENDMENT 6 originally omitted and which is the
# half that catches the real failures: k outstanding contracts offer only 2k
# CLOSABLE SIDES (k longs and k shorts), so
#       dOI >= volume - 2 * OI(prior)
# Measured 2026-11-14: 642 of 3,860 cells with volume > prior OI report dOI of
# EXACTLY ZERO - e.g. RTX 2026-11-20 P172.50 on 2026-10-20, prior OI 6, volume
# 4,504, dOI 0, where the bound requires at least +4,492. Those all pass an
# upper-bound-only test trivially, since 0 exceeds nothing.
#
# A cell failing EITHER bound is UNREADABLE: its orders are UNSCORABLE and leave
# the risk set. They are never scored as negatives.
# ---------------------------------------------------------------------------

def oi_cell_ok(doi, volume, oi_prior):
    """True if the published dOI is arithmetically possible for that session.

    doi       OI(d+1) - OI(d)        the change attributed to session d
    volume    volume on session d    validated to be day d's own volume
    oi_prior  OI(d)                  contracts outstanding before the session

    Returns None when an input is missing - caller must treat that as UNSCORABLE
    too, never as a pass.
    """
    try:
        doi = float(doi); volume = float(volume); oi_prior = float(oi_prior)
    except (TypeError, ValueError):
        return None
    if volume <= 0 or oi_prior <= 0:
        return None
    if abs(doi) > volume + 0.5:            # upper bound
        return False
    if doi < volume - 2.0 * oi_prior - 0.5:  # lower bound
        return False
    return True
