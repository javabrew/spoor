#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
SP=${SPOOR_SCRATCH}
cd ${SPOOR_HOME}
until ! pgrep -f "collect_f[12].py" >/dev/null 2>&1; do sleep 120; done
echo "$(date '+%F %T') collection done" >> $SP/pipeline2.log
python3.12 oi_exact.py batch1_ticks.csv p1_ticks.csv p2_ticks.csv >> $SP/oiex3.log 2>&1
echo "$(date '+%F %T') exact OI done" >> $SP/pipeline2.log
python3.12 repair_spot_all.py >> $SP/repair.log 2>&1
echo "$(date '+%F %T') spot repair done" >> $SP/pipeline2.log
python3.12 score_play96.py > $SP/PLAYGROUND_RESULT.txt 2>&1
echo "$(date '+%F %T') SCORED -> PLAYGROUND_RESULT.txt" >> $SP/pipeline2.log
