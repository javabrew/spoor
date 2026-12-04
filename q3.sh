#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
cd ${SPOOR_HOME}
S=${SPOOR_SCRATCH}
until ! pgrep -f combo_pick.py >/dev/null 2>&1; do sleep 30; done
echo "=== pricing done ==="; tail -3 $S/combopick2.log
echo "=== collecting option detail ==="
python3.12 combo_detail.py 2>&1 | tail -2
echo "=== SCORING THE FROZEN SPEC ==="
python3.12 combo_score.py 2>&1
