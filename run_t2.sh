#!/bin/bash
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# Supervisor + progress watchdog for the UP10 backfill.
#
# TWO failure modes, both seen on 2026-11-11:
#  1. IB drops the link  -> collect_t2.py halts; we restart it.
#  2. IB HANGS           -> reqHistoricalTicks never returns, the child sits at
#                           0% CPU for ever. A supervisor without a timeout
#                           waits for ever with it. So we watch output mtime and
#                           kill a child that has stopped producing.
# collect_t2.py purges any partial case at startup and only marks a case done
# when every expiry is read, so killing it can never truncate or duplicate.
cd ${SPOOR_HOME}
PY=/opt/homebrew/opt/python@3.12/bin/python3.12
LOG=t2_collect.log
STALL=780          # 13 min. 300s KILLED HEALTHY CASES: a wide chain probes for
                   # 10+ minutes before writing its first tick row, which is exactly
                   # why watchdog2.sh used two 300s strikes. Killing at 300s parked
                   # 9 good cases as "hung" on 2026-11-11.

newest() {  # most recent mtime across every output stream, epoch seconds
  local m=0 f t
  for f in t2_ticks.csv t2_stock.csv t2_chain.csv t2_done.csv "$LOG"; do
    [ -f "$f" ] || continue
    t=$(stat -f %m "$f"); [ "$t" -gt "$m" ] && m=$t
  done
  echo "$m"
}

left() {
  $PY - <<'PYX'
import csv,json,os
H="${SPOOR_HOME}/"
t=json.load(open(H+"targets_tick2.json")); d=set()
if os.path.exists(H+"t2_done.csv"):
    for r in csv.DictReader(open(H+"t2_done.csv")): d.add((r["sym"],r["anchor"]))
print(sum(1 for x in t if (x["sym"],x["anchor"]) not in d))
PYX
}

for i in $(seq 1 400); do
  L=$(left)
  if [ "$L" = "0" ]; then echo "=== ALL TARGETS COLLECTED $(date '+%F %T') ===" >> $LOG; break; fi
  echo "=== pass $i  $(date '+%F %T')  $L left ===" >> $LOG
  $PY collect_t2.py >> $LOG 2>&1 &
  CHILD=$!
  while kill -0 $CHILD 2>/dev/null; do
    sleep 30
    AGE=$(( $(date +%s) - $(newest) ))
    if [ "$AGE" -gt "$STALL" ]; then
      echo "=== no output for ${AGE}s - killing hung child $CHILD ===" >> $LOG
      kill -9 $CHILD 2>/dev/null; sleep 5; break
    fi
  done
  wait $CHILD 2>/dev/null
  sleep 20
done
