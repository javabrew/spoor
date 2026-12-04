#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# FROZEN_reach.md forward sample. Waits for overnight.sh so the two dxFeed
# collectors never run at once, then takes post-2026-11-06 anchors only.
# parts.py is incremental and skips what is already in panel_parts.csv.
cd ${SPOOR_HOME}
export PYTHONUNBUFFERED=1
echo "=== REACH COLLECT START $(date)"
until ! pgrep -f "overnight.sh" >/dev/null; do sleep 60; done
echo "--- chain finished, starting parts.py $(date)"
for PART in 30 31 32; do
  echo "--- part $PART $(date)"
  python3.12 parts.py $PART 25 --since 2026-11-06 2>&1 | tail -6
done
echo "--- post-11-06 anchors now in panel_parts.csv:"
awk -F, 'NR==1{for(i=1;i<=NF;i++) if($i=="anchor") a=i; next} a && $a>="2026-11-06"{print $a}' \
    panel_parts.csv | sort -u
echo "=== REACH COLLECT DONE $(date)"
