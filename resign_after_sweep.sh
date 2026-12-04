#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# Waits for the overnight IB sweep to finish (it appends to IB_nbbo_perorder_oct26.csv,
# so the file cannot be rewritten underneath it), then re-signs and propagates. 2026-11-17.
P=/opt/homebrew/opt/python@3.12/bin/python3.12
cd ${SPOOR_HOME}
while pgrep -f sweep_1000_overnight.sh >/dev/null || pgrep -f fill_quotes_all >/dev/null; do sleep 60; done
echo "=== sweep finished, re-signing $(date)"
$P resign_aggr.py IB_nbbo_perorder_oct26.csv
$P resign_propagate.py
echo "=== done $(date)"
