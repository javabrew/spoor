#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# Which cases are COMPLETE? A case is done only when the collector has logged
# an "option ticks" line for BOTH of its expiries. Reading a case mid-pull gave
# a wrong KEYS call: partial data showed Oct-14 put premium as $62k when the
# true figure was $2,264k.
SP=${SPOOR_SCRATCH}
awk '
  /stock:/ { sym=$1; n[sym]=0 }
  /option ticks/ { n[sym]++ }
  END { for (s in n) printf "  %-6s %d of 2 expiries %s\n", s, n[s], (n[s]>=2 ? "COMPLETE" : "...pulling") }
' $SP/collect_ticks.log | sort
echo
pgrep -f collect_ticks.py >/dev/null && echo "  collector still running" || echo "  collector finished"
