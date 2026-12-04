#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# Supersedes finish_playground.sh, which waited on `! pgrep collect_f[12].py`
# and would therefore have fired during the 3-second gap of a watchdog restart,
# scoring a partial playground as if it were complete.
# This gates on CASE COUNT against BATCH1_sealed.json, and has a hard deadline
# so there is a scored result by morning either way.
SP=${SPOOR_SCRATCH}
cd ${SPOOR_HOME}
LOG=$SP/pipeline3.log
DEADLINE=$(date -j -f "%Y-%m-%d %H:%M" "$(date '+%Y-%m-%d') 08:30" +%s 2>/dev/null)
[ "$(date +%s)" -gt "$DEADLINE" ] && DEADLINE=$(( $(date +%s) + 21600 ))
say() { echo "$(date '+%F %T') $1" >> $LOG }

have() {
  python3.12 -c "
import csv,json
want={(c['sym'],c['anchor']) for c in json.load(open('PLAY148_sealed.json'))}
got=set()
for f in ('batch1_ticks.csv','p1_ticks.csv','p2_ticks.csv',
          'p1_chain.csv','p2_chain.csv','batch1_chain.csv',
          'p3_ticks.csv','p3_chain.csv','nonqual.csv',
          'p4_ticks.csv','p4_chain.csv'):
    try:
        for r in csv.DictReader(open(f)):
            if (r['sym'],r['anchor']) in want: got.add((r['sym'],r['anchor']))
    except FileNotFoundError: pass
print(len(got))" 2>/dev/null || echo 0
}

say "waiting for 148 cases (deadline $(date -r $DEADLINE '+%H:%M'))"
while true; do
  H=$(have)
  if [ "${H:-0}" -ge 148 ]; then say "all 96 cases present"; break; fi
  if [ "$(date +%s)" -ge "$DEADLINE" ]; then
    say "DEADLINE REACHED with $H of 148 cases - scoring what exists"
    break
  fi
  sleep 180
done

# repair_spot_all.py REWRITES the tape files in place (open(tf,"w")). A case
# pair shows up in `have` on its FIRST row, so the gate above can pass while a
# collector is still appending. Wait for the collectors to exit AND for the tape
# mtimes to go quiet before touching those files.
say "count gate passed - waiting for collectors to exit"
q=0
for i in $(seq 1 90); do
  if pgrep -f "collect_f[1234].py" >/dev/null 2>&1; then q=0; sleep 20; continue; fi
  age=$(python3.12 -c "
import os,time
import os.path
print(int(min(time.time()-os.stat('p%d_ticks.csv'%n).st_mtime for n in (1,2,3,4) if os.path.exists('p%d_ticks.csv'%n))))" 2>/dev/null || echo 0)
  if [ "${age:-0}" -ge 120 ]; then q=1; break; fi
  sleep 20
done
[ "$q" -eq 1 ] && say "collectors exited, tapes quiet - safe to rewrite"                || say "WARNING proceeding without a clean quiet period"

FINAL=$(have)
say "scoring $FINAL cases"
# oi_exact.py resumes by (sym,anchor), so a case already in oi_exact.csv is
# skipped even when the collectors have since added contracts to it. Rebuild
# from scratch for the final run, and restore the old file if the rebuild comes
# back smaller (a dxFeed failure must not destroy the OI we already have).
OIBAK=$SP/oi_exact.prev.csv
if [ -s oi_exact.csv ]; then
  cp oi_exact.csv $OIBAK
  before=$(/usr/bin/wc -l < oi_exact.csv)
  rm -f oi_exact.csv
  say "oi_exact.csv ($before lines) backed up and cleared for a full rebuild"
else
  before=0
fi
python3.12 oi_exact.py batch1_ticks.csv p1_ticks.csv p2_ticks.csv p3_ticks.csv p4_ticks.csv >> $SP/oiex4.log 2>&1
after=$([ -s oi_exact.csv ] && /usr/bin/wc -l < oi_exact.csv || echo 0)
say "oi rebuild: $before -> $after lines"
if [ "${after:-0}" -lt "${before:-0}" ]; then
  say "REBUILD SMALLER THAN BEFORE - restoring the backup and scoring on that"
  cp $OIBAK oi_exact.csv
fi
say "exact OI done"
python3.12 repair_spot_all.py >> $SP/repair2.log 2>&1
say "spot repair done"
{
  echo "PLAYGROUND RESULT - $FINAL of 148 cases"
  echo "generated $(date '+%F %T')"
  [ "$FINAL" -lt 148 ] && echo "*** INCOMPLETE: $((148-FINAL)) cases missing ***"
  echo
  echo "=============================================================="
  echo " THE DETECTOR - one call per case, UP10 or UNKNOWN, no averaging"
  echo " this is the primary instrument; the cross-sections below are context"
  echo "=============================================================="
  python3.12 detect.py 2>&1
  echo
  python3.12 score_play96.py 2>&1
  echo
  echo "=============================================================="
  echo " UP10 vs FLAT, each feature against its own PERMUTED ceiling"
  echo "=============================================================="
  python3.12 analyze114.py 2>&1
  echo
  echo "=============================================================="
  echo " WITHIN-CASE RAMP - the one design immune to the arm mismatch"
  echo "=============================================================="
  python3.12 analyze_ramp.py 2>&1
  echo
  echo "=============================================================="
  echo " WITHIN THE SCREENED DRAW - UP_SOME/DN_SOME vs FLAT"
  echo " (already volatility-matched at 1.04x, no new collection needed)"
  echo "=============================================================="
  python3.12 analyze_screened.py 2>&1
} > $SP/PLAYGROUND_RESULT.txt
say "SCORED -> $SP/PLAYGROUND_RESULT.txt ($FINAL cases)"
