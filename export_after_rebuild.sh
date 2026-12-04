#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# 2026-11-17 (final): PLAYGROUND ONLY. After the playground rebuild, regenerate the
# working set and write the 3 files. B1/T2 removed (user).
P=/opt/homebrew/opt/python@3.12/bin/python3.12
cd ${SPOOR_HOME}
while pgrep -f rebuild_after_resign.sh >/dev/null; do sleep 60; done
echo "=== start $(date)"
$P clean_sched_set.py && $P export_working_set.py
echo "=== done $(date)"
