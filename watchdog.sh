#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# Persistent watchdog for the overnight run through IB's weekend maintenance.
# The collectors do not die on Error 1100 - the socket stays open and they spin
# on a corpse. Last night that cost 4.5 hours. So: watch for STALLED OUTPUT, not
# for dead processes, and restart on a stall once IB probes stable twice.
SP=${SPOOR_SCRATCH}
cd ${SPOOR_HOME}
rows() { cat p1_ticks.csv p2_ticks.csv 2>/dev/null | wc -l | tr -d ' '; }
probe() {
  python3.12 -c "
from ib_insync import IB, Stock
import sys
ib=IB()
try:
    ib.connect('127.0.0.1',7497,clientId=$1,readonly=True,timeout=12)
    b=ib.reqHistoricalData(ib.qualifyContracts(Stock('SPY','SMART','USD'))[0],
        endDateTime='', durationStr='1 D', barSizeSetting='1 hour',
        whatToShow='TRADES', useRTH=True)
    ib.disconnect(); sys.exit(0 if b else 1)
except Exception: sys.exit(1)
" >/dev/null 2>&1
}
last=$(rows); stale=0; cid=300
while true; do
  sleep 600
  # finished?
  left=$(python3.12 -c "
import csv,json
rem=0
for n in (1,2):
    try:
        d={(r['sym'],r['anchor']) for r in csv.DictReader(open(f'p{n}_ticks.csv'))}
        rem+=sum(1 for c in json.load(open(f'targets_p{n}.json')) if (c['sym'],c['anchor']) not in d)
    except Exception: pass
print(rem)" 2>/dev/null)
  if [ "${left:-99}" -eq 0 ]; then
    echo "$(date '+%F %T') all targets done - watchdog exiting" >> $SP/watchdog.log
    exit 0
  fi
  now=$(rows)
  if [ "$now" = "$last" ]; then
    stale=$((stale+1))
    echo "$(date '+%F %T') no new rows (stall count $stale, $left targets left)" >> $SP/watchdog.log
  else
    stale=0; last=$now
  fi
  if [ "$stale" -ge 3 ]; then          # ~30 min of no output
    echo "$(date '+%F %T') STALLED - probing IB" >> $SP/watchdog.log
    cid=$((cid+1))
    if probe $cid; then
      sleep 60; cid=$((cid+1))
      if probe $cid; then
        echo "$(date '+%F %T') IB stable - restarting collectors" >> $SP/watchdog.log
        pkill -f collect_f1.py; pkill -f collect_f2.py; sleep 3
        nohup python3.12 collect_f1.py >> $SP/f1.log 2>&1 &
        sleep 30
        nohup python3.12 collect_f2.py >> $SP/f2.log 2>&1 &
        stale=0; last=$(rows)
      fi
    else
      echo "$(date '+%F %T') IB not stable - waiting" >> $SP/watchdog.log
    fi
  fi
done
