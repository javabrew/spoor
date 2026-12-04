#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# 2026-11-17 overnight: IB pre-trade quote for every single-leg order >= $1,000 on a
# live contract (user's choice). Loops because TWS's nightly reset makes
# fill_quotes_all abort cleanly (8 consecutive timeouts) with unfinished orders left
# retryable; quote_sweep rebuilds the worklist from what is still unresolved.
P=/opt/homebrew/opt/python@3.12/bin/python3.12
cd ${SPOOR_HOME}
for i in 1 2 3 4 5 6 7 8 9 10 11 12; do
  [ $(date +%H) -ge 6 ] && [ $(date +%H) -lt 12 ] && { echo "=== 06:00 reached, stopping"; break; }
  echo "=== pass $i $(date)"
  $P quote_sweep.py 1000 --run 2>&1 | grep -v "^Error \|Warning\|Unknown contract"
  left=$(( $(wc -l < QUOTE_SWEEP_worklist.csv) - 1 ))
  echo "=== pass $i done $(date), worklist was $left"
  [ $left -le 30 ] && { echo "=== worklist (nearly) empty, stopping"; break; }
  sleep 600
done
