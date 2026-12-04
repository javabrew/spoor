#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# Quote backfill, then a FINAL re-score once everything is complete.
#
# Two files by design:
#   PLAYGROUND_RESULT.txt        written by finish_playground2.sh at 08:30 at
#                                the latest - GUARANTEED, possibly partial
#   PLAYGROUND_RESULT_FINAL.txt  written here once collection AND quotes are
#                                both done - complete, but not time-guaranteed
#
# The backfill is resumable, so the restart between passes costs only the order
# in flight. Pass 1 runs now (starved to ~7.8 min/order while four collectors
# hold IB connections); pass 2 runs after they exit, at ~10.6s/order.
SP=${SPOOR_SCRATCH}
cd ${SPOOR_HOME}
say() { echo "$(date '+%F %T') $1" >> $SP/arm18.log }
say "pass 1 - reduced scope, starved by the collectors"
python3.12 fill_quotes_all.py >> $SP/quotes.log 2>&1
say "pass 1 ended"
while pgrep -f "collect_f[1234].py" >/dev/null 2>&1; do sleep 120; done
say "collectors exited - pass 2 at full speed"
python3.12 fill_quotes_all.py >> $SP/quotes.log 2>&1
say "quote backfill finished"
# everything is in: rebuild OI over the full tape and re-score into a FINAL file
say "final re-score with complete data"
python3.12 oi_exact.py batch1_ticks.csv p1_ticks.csv p2_ticks.csv p3_ticks.csv p4_ticks.csv >> $SP/oiex_final.log 2>&1
python3.12 repair_spot_all.py >> $SP/repair_final.log 2>&1
{
  echo "PLAYGROUND RESULT - FINAL, complete collection and quotes"
  echo "generated $(date '+%F %T')"
  echo
  echo "=============================================================="
  echo " THE DETECTOR - one call per case, UP10 or UNKNOWN, no averaging"
  echo " this is the primary instrument; the cross-sections below are context"
  echo "=============================================================="
  python3.12 detect.py 2>&1
  echo
  python3.12 score_play96.py 2>&1
  echo; echo "=== UP10 vs FLAT, permuted ceilings ==="
  python3.12 analyze114.py 2>&1
  echo; echo "=== WITHIN-CASE RAMP ==="
  python3.12 analyze_ramp.py 2>&1
  echo
  echo "=============================================================="
  echo " WITHIN THE SCREENED DRAW - UP_SOME/DN_SOME vs FLAT"
  echo " (already volatility-matched at 1.04x, no new collection needed)"
  echo "=============================================================="
  python3.12 analyze_screened.py 2>&1
} > $SP/PLAYGROUND_RESULT_FINAL.txt
say "FINAL -> PLAYGROUND_RESULT_FINAL.txt"
