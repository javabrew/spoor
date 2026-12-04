"""Rename the sets by CONTENT, per the project's naming convention.

The user, 2026-11-10. "CLEAN_SET" described only that the data was complete. It
said nothing about what was in it, and that is how 76 PLAY148 UNSCHEDULED cases
sat inside it while a SCHEDULED rule was scored on them. The convention is
SEGMENT_resolution_span_threshold, so the segment is in the filename and cannot
be forgotten.

  EARN_tick_pre4_allbands     53  the move WAS the earnings release (8-K 2.02
                                  accepted before the anchor opened)
  UNSCHED_tick_pre4_allbands  56  calendar covers the window, the move was NOT
                                  the release
  CALUNK_tick_pre4_allbands   17  the calendar cannot speak for this anchor
  MIXED_tick_pre4_allbands   128  ALL of them. A BUILD ARTEFACT, never a test
                                  set - scoring anything on this pools segments.

span pre4 = at least 4 pre-anchor sessions of tape; allbands = no gap threshold,
every band from UP10 to DOWN10 is present. `_open` = seal-breached cases removed
so the file can be used to SCORE.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib
H=pathlib.Path(SPOOR_HOME)
# EVERY SEALED CASE STAYS OUT OF THE _open POOLS, not just the two breached
# ones. On 2026-11-10 the collectors landed 85 of the 156 TEST156 cases and 10
# reached the clean set (3 UP10, 7 FLAT). Excluding only AXGN and KNSA would
# have put 8 sealed cases into a scoring pool. `sealed` is a column on every
# row, so the filter reads the data rather than a hand-kept list.
BREACHED={("AXGN","2026-10-28"),("KNSA","2026-10-27")}
def is_sealed(r):
    return r.get("sealed")=="1" or (r["sym"],r["anchor"]) in BREACHED
R=list(csv.DictReader(open(H/"MIXED_tick_pre4_allbands.csv")))
COLS=list(R[0].keys())
GROUPS={"EARN":[r for r in R if r["scheduled"]=="yes"],
        "UNSCHED":[r for r in R if r["scheduled"]=="no"],
        "CALUNK":[r for r in R if r["scheduled"]=="unknown"],
        "MIXED":R}
from collections import Counter
for seg,rows in GROUPS.items():
    stem="%s_tick_pre4_allbands" % seg
    w=csv.DictWriter(open(H/(stem+".csv"),"w",newline=""),fieldnames=COLS); w.writeheader()
    for r in sorted(rows,key=lambda x:-float(x["gap"])): w.writerow(r)
    op=[{"sym":r["sym"],"anchor":r["anchor"],"gap":float(r["gap"]),"segment":r["segment"]}
        for r in rows if not is_sealed(r)]
    json.dump(op,open(H/(stem+"_open.json"),"w"),indent=0)
    print("  %-30s %3d cases  (open %3d)  %s"
          % (stem,len(rows),len(op),dict(Counter(r["segment"] for r in rows))))

# the sealed cases that now carry tape - visible, never in an _open pool
seal=[r for r in R if is_sealed(r)]
if seal:
    w=csv.DictWriter(open(H/"SEALED_tick_pre4_allbands.csv","w",newline=""),fieldnames=COLS)
    w.writeheader()
    for r in sorted(seal,key=lambda x:-float(x["gap"])): w.writerow(r)
    from collections import Counter
    print("  %-30s %3d cases  DO NOT SCORE  %s"
          % ("SEALED_tick_pre4_allbands",len(seal),dict(Counter(r["segment"] for r in seal))))
