#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# Resume the quote fill the moment IB is listening again. IB restarts nightly
# and needs a re-login, so the gap is open-ended. This never restarts a fill
# that is already running, and the fill itself now aborts on a dead socket
# instead of burning the queue.
cd ${SPOOR_HOME}
SP=${SPOOR_SCRATCH}
while true; do
  if nc -z 127.0.0.1 7497 2>/dev/null; then
    if ! pgrep -f fill_quotes_all.py >/dev/null 2>&1; then
      echo "$(date '+%F %T') IB port open - resuming quote fill" >> $SP/wait_ib.log
      nohup python3.12 fill_quotes_all.py 10000 >> $SP/fillq_clean.log 2>&1 &
      sleep 120
      python3.12 cov_clean.py >> $SP/wait_ib.log 2>/dev/null
    fi
  fi
  sleep 120
done
