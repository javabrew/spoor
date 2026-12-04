#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# Waits for IB to serve HISTORICAL TICKS again, then runs the $400 backfill.
# TWS stays CONNECTED through its nightly reset while serving no tick data, so
# a connect test is NOT enough - this probes an actual reqHistoricalTicks on a
# contract we know has data (FLEX 261120C80 on 2026-10-23).
SP=${SPOOR_HOME}
PY=/opt/homebrew/opt/python@3.12/bin/python3.12
cd $SP
while true; do
  if pgrep -f "fill_quotes_all.py 400" >/dev/null 2>&1; then sleep 1800; continue; fi
  ok=$($PY probe_ib_ticks.py 2>/dev/null | tail -1)
  echo "$(date '+%Y-%m-%d %H:%M:%S') probe: $ok" >> ib_watch.log
  if [ "$ok" = "TICKS_OK" ]; then
    echo "$(date '+%Y-%m-%d %H:%M:%S') feed is back - starting backfill" >> ib_watch.log
    nohup $PY fill_quotes_all.py 400 IB_nbbo_worklist_oct26.csv worklist >> fill_quotes_400.log 2>&1 &
    sleep 1800
  else
    sleep 1800
  fi
done
