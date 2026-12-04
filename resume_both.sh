#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# Restart both collectors when IB is back. Resume logic skips completed cases.
SP=${SPOOR_SCRATCH}
cd ${SPOOR_HOME}
for i in $(seq 1 200); do
  if python3.12 -c "
from ib_insync import IB
import sys
ib=IB()
try:
    ib.connect('127.0.0.1',7497,clientId=171,readonly=True,timeout=10)
    ib.reqCurrentTime(); ib.disconnect(); sys.exit(0)
except Exception: sys.exit(1)
" >/dev/null 2>&1; then
    echo "$(date '+%F %T') IB back - restarting both collectors" >> $SP/resume.log
    nohup python3.12 collect_ticks.py >> $SP/batch1b.log 2>&1 &
    sleep 30
    nohup python3.12 collect_236.py >> $SP/t236.log 2>&1 &
    exit 0
  fi
  sleep 120
done
