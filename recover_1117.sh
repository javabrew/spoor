#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# RECOVER 2026-11-17. The collector died 14:28 ET on a tastytrade KEEPALIVE
# timeout (slow connection) and run_tns.py read the exit as the session ending,
# so post_close ran at 14:41 - before the real 16:05 close. That cost the
# 14:28-16:05 tape and today's final OI candle. Both are recoverable now.
P=/opt/homebrew/opt/python@3.12/bin/python3.12
cd ${SPOOR_HOME}
echo "=== tns_backfill 4 days (recovers the lost 14:28-16:05 window) ==="
$P tns_backfill.py 4   2>&1 | tail -5
echo "=== tns_oi (session now closed, candle is final) ==="
$P tns_oi.py          2>&1 | tail -4
echo "=== tns_clean ==="
$P tns_clean.py       2>&1 | tail -6
echo "=== tns_cases ==="
$P tns_cases.py       2>&1 | tail -8
