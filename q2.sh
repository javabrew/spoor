#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
cd ${SPOOR_HOME}
S=${SPOOR_SCRATCH}
until ! pgrep -f "priorq.py" >/dev/null 2>&1; do sleep 30; done
echo "=== priorq finished ==="
tail -2 $S/queue.log
echo "=== control detail ==="
python3.12 ctrl_detail.py 2>&1 | tail -3
echo "=== ALL COLLECTION DONE ==="
