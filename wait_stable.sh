#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# Restart only when IB is STABLE: two successful data requests 60s apart.
# A single successful connect is not enough - last night's run restarted into
# an unstable connection and spun on a dead socket for 26 minutes.
SP=${SPOOR_SCRATCH}
cd ${SPOOR_HOME}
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
    ib.disconnect()
    sys.exit(0 if b else 1)
except Exception: sys.exit(1)
" >/dev/null 2>&1
}
for i in $(seq 1 400); do
  if probe 240; then
    sleep 60
    if probe 241; then
      echo "$(date '+%F %T') IB stable - restarting collectors" >> $SP/stable.log
      nohup python3.12 collect_f1.py >> $SP/f1.log 2>&1 &
      sleep 30
      nohup python3.12 collect_f2.py >> $SP/f2.log 2>&1 &
      exit 0
    fi
  fi
  echo "$(date '+%F %T') not stable yet (try $i)" >> $SP/stable.log
  sleep 300
done
