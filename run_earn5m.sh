#!/bin/sh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# wait for any running parts.py collector, then collect the earnings panel
while pgrep -x Python | xargs -I{} ps -p {} -o command= 2>/dev/null | grep -q "parts\.py"; do
  sleep 30
done
exec /opt/homebrew/opt/python@3.12/bin/python3.12 ${SPOOR_HOME}/parts.py 1 25 earn5m_draw.json
