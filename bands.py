# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import sys, importlib.util, csv
from collections import defaultdict
sys.argv=["detect.py","MIXED_tick_pre4_allbands_open.json"]
spec=importlib.util.spec_from_file_location("d",_os.path.join(SPOOR_HOME, "detect.py"))
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
print("FIRES:", len(m.fires), "keys:", sorted(m.fires[0].keys()) if m.fires else "-")
C={(r["sym"],r["anchor"]):r["segment"] for r in csv.DictReader(open("MIXED_tick_pre4_allbands.csv"))}
SKIP={("AXGN","2026-10-28"),("KNSA","2026-10-27")}
fired={tuple(c["case"]) for c in m.fires}
tot=defaultdict(int); hit=defaultdict(int)
for k,seg in C.items():
    if k in SKIP: continue
    tot[seg]+=1
    if k in fired: hit[seg]+=1
print()
print("  FIRE RATE BY BAND")
print("  %-9s %6s %6s %8s" % ("band","cases","fired","rate"))
for b in ("UP10","UP_SOME","FLAT","DN_SOME","DOWN10"):
    print("  %-9s %6d %6d %7.0f%%" % (b,tot[b],hit[b],100*hit[b]/tot[b] if tot[b] else 0))
up=hit["UP10"]+hit["UP_SOME"]; upt=tot["UP10"]+tot["UP_SOME"]
dn=hit["DOWN10"]+hit["DN_SOME"]; dnt=tot["DOWN10"]+tot["DN_SOME"]
print()
print("  DIRECTION: does it fire on UP more than on DOWN?")
print("    UP   (>=+3%%)   %2d of %2d = %3.0f%%" % (up,upt,100*up/upt))
print("    FLAT (+-3%%)    %2d of %2d = %3.0f%%" % (hit["FLAT"],tot["FLAT"],100*hit["FLAT"]/tot["FLAT"]))
print("    DOWN (<=-3%%)   %2d of %2d = %3.0f%%" % (dn,dnt,100*dn/dnt))
print()
print("  MAGNITUDE: big move either way vs the rest")
big=[k for k,s in C.items() if s in ("UP10","DOWN10") and k not in SKIP]
rest=[k for k,s in C.items() if s not in ("UP10","DOWN10") and k not in SKIP]
bh=sum(1 for k in big if k in fired); rh=sum(1 for k in rest if k in fired)
print("    |gap|>=10%%      %2d of %2d = %3.0f%%" % (bh,len(big),100*bh/len(big)))
print("    everything else %2d of %2d = %3.0f%%" % (rh,len(rest),100*rh/len(rest)))
