#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# 2026-11-20: user paused live collection at 10:08 PT. After the close, run_tns
# goes straight to post_close (4-day backfill recovers today's session, then OI,
# clean, cases). Then an IB sweep so today's orders are signed (the 14:30 PT
# sweep runs before the clean step finishes).
P=/opt/homebrew/opt/python@3.12/bin/python3.12
cd ${SPOOR_HOME}
while [ "$(TZ=America/New_York date +%H%M)" -lt 1606 ]; do sleep 60; done
echo "=== run_tns (post-close) start $(date)"
$P run_tns.py --now
echo "=== run_tns done $(date)"
while pgrep -f fill_quotes_all >/dev/null; do sleep 60; done
echo "=== IB sweep start $(date)"
$P -u quote_sweep.py 1000 --run 2>&1 | grep --line-buffered -v "^Error \|Warning\|Unknown contract"
echo "=== IB sweep done $(date)"
