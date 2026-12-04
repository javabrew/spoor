#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
SP=${SPOOR_SCRATCH}
cd ${SPOOR_HOME}
for i in $(seq 1 200); do
  if python3.12 -c "
from ib_insync import IB
import sys
ib=IB()
try:
    ib.connect('127.0.0.1',7497,clientId=103,readonly=True,timeout=12)
    ib.reqCurrentTime(); ib.disconnect(); sys.exit(0)
except Exception: sys.exit(1)
" >/dev/null 2>&1; then
    echo "$(date '+%F %T') IB up - FFIV quote backfill" >> $SP/pipeline.log
    python3.12 fill_quotes.py >> $SP/fill_quotes.log 2>&1
    echo "$(date '+%F %T') FFIV quotes done - collecting the 16-case set" >> $SP/pipeline.log
    python3.12 collect_ticks.py >> $SP/collect_ticks.log 2>&1
    echo "$(date '+%F %T') collection finished" >> $SP/pipeline.log
    exit 0
  fi
  echo "$(date '+%F %T') IB down (attempt $i)" >> $SP/pipeline.log
  sleep 900
done
