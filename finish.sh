#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
SP=${SPOOR_SCRATCH}
cd ${SPOOR_HOME}
python3.12 collect_ticks.py >> $SP/collect_ticks.log 2>&1
echo "$(date '+%F %T') collection done - FFIV quote backfill" >> $SP/pipeline.log
python3.12 fill_quotes.py >> $SP/fill_quotes.log 2>&1
echo "$(date '+%F %T') ALL DONE" >> $SP/pipeline.log
