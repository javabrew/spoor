#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# f4 (the 18 UP10 cases) starts when the FIRST of f1/f2/f3 exits, so there are
# never more than three IB historical-data streams open - four risks a pacing
# violation, which throttles everything. Quotes run after f4.
SP=${SPOOR_SCRATCH}
cd ${SPOOR_HOME}
say() { echo "$(date '+%F %T') $1" >> $SP/arm18.log }
say "waiting for a free slot (first of f1/f2/f3 to exit)"
while true; do
  n=$(pgrep -fc "collect_f[123].py" 2>/dev/null || echo 0)
  [ "${n:-0}" -le 2 ] && break
  sleep 60
done
say "slot free ($n of f1-f3 still running) - starting collect_f4, 18 UP10 cases"
nohup python3.12 collect_f4.py >> $SP/f4.log 2>&1 &
sleep 30
while pgrep -f collect_f4.py >/dev/null 2>&1; do sleep 60; done
say "f4 done - backfilling REAL bid/ask on large orders"
python3.12 fill_quotes_all.py >> $SP/quotes.log 2>&1
say "quote backfill finished"
tail -8 $SP/quotes.log >> $SP/arm18.log
