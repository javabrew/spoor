#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# The committed calls, with anchor dates. Outcomes never shown.
cd ${SPOOR_HOME}
grep -E "^## [A-Z]+ — 20" calls.md | sed -E 's/^## //' | awk -F' — ' '
  BEGIN { printf "  %-6s%-13s%-10s%-7s%s\n", "sym", "anchor", "call", "conf", "note" }
  {
    sym=$1; anch=$2; rest=$3;
    call=rest; conf=""; note="";
    gsub(/\*\*/, "", call);
    if (match(rest, /confidence \*\*[0-9]+%\*\*/)) {
      conf=substr(rest, RSTART+13, RLENGTH-15);
    }
    split(rest, a, ",");
    call=a[1]; gsub(/\*\*/, "", call);
    if (index(rest, "CONTAMINATED")) note="contaminated - exclude";
    printf "  %-6s%-13s%-10s%-7s%s\n", sym, anch, call, conf, note
  }'
echo
./ready.sh
