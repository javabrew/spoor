#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# Wait for the OI pull, then rebuild THIN_CLEAN with dOI recomputed from the
# PUBLISHED OI series instead of playground_orders' sparse per-order field.
cd ${SPOOR_HOME}
export PYTHONUNBUFFERED=1
echo "=== waiting for sealed_oi.py"
until ! pgrep -f sealed_oi.py >/dev/null; do sleep 60; done
echo "--- OI done $(date); DX_optcandle_perday_oct26.csv $(wc -l < DX_optcandle_perday_oct26.csv) rows"
python3.12 thin_clean.py
