#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# Restart the quote fill when its LOG STOPS GROWING. On 2026-11-10 an Error
# 1100/1102 pair left reqHistoricalTicks hung for 105 minutes: the socket still
# reported connected, so an isConnected() guard never fired, and the run was
# reported as "running" three times while doing nothing. Log growth is the only
# honest liveness test. The fill is resumable and persists only REAL rows, so a
# restart costs at most one order.
cd ${SPOOR_HOME}
SP=${SPOOR_SCRATCH}
LOG=$SP/fill_wl2.log
last=0; strikes=0
while true; do
  sleep 300
  # finished?
  if grep -q "^  wrote /" $LOG 2>/dev/null && ! pgrep -f fill_quotes_all.py >/dev/null 2>&1; then
    echo "$(date '+%F %T') fill finished" >> $SP/watch_fill.log; exit 0
  fi
  n=$(/usr/bin/wc -c < $LOG 2>/dev/null || echo 0)
  if [ "$n" = "$last" ]; then strikes=$((strikes+1)); else strikes=0; last=$n; fi
  echo "$(date '+%F %T') log $n bytes (stall $strikes)" >> $SP/watch_fill.log
  # 3 polls = 15 min of total silence. A single request takes ~10s, so 15
  # minutes of no output is a hang, not slowness.
  if [ "$strikes" -ge 3 ]; then
    if nc -z 127.0.0.1 7497 2>/dev/null; then
      echo "$(date '+%F %T') STALLED 15min - restarting the fill" >> $SP/watch_fill.log
      pkill -9 -f fill_quotes_all.py; sleep 5
      nohup python3.12 fill_quotes_all.py 0 WORKLIST_quotes.csv worklist >> $LOG 2>&1 &
      strikes=0; last=$(/usr/bin/wc -c < $LOG 2>/dev/null || echo 0)
    else
      echo "$(date '+%F %T') IB port closed - not restarting" >> $SP/watch_fill.log
    fi
  fi
done
