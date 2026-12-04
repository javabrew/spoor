#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# 2026-11-19: today's orders (incl. 11-20 expiries, last chance) enter tns_orders
# only after run_tns's clean step. Wait for run_tns and the running sweep, then sweep again.
P=/opt/homebrew/opt/python@3.12/bin/python3.12
cd ${SPOOR_HOME}
while pgrep -f run_tns.py >/dev/null || pgrep -f fill_quotes_all >/dev/null; do sleep 60; done
echo "=== second sweep start $(date)"
$P quote_sweep.py 1000 --run 2>&1 | grep -v "^Error \|Warning\|Unknown contract"
echo "=== second sweep done $(date)"
