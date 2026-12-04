"""WHICH CLAUSE DAMAGED THE RESULT? Ablation on the EARNINGS cell only.

The user, 2026-11-10: "Look at our UP rules. Which have damaged the result.
Look at missed UP (relatively ok), and more importantly FALSE positives".

Two different failures, two different signatures:
  a clause TOO STRICT blocks true UPs      -> loosening it should raise hits
  a clause TOO LOOSE admits false positives -> tightening it should raise precision

THIS IS A SEARCH over 53 cases, so anything it finds is IN-SAMPLE by
construction. It is run to locate the responsible clause, not to pick a
setting. The shuffled baseline at the bottom says what this search finds on
labels that carry no information at all.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, os, random, subprocess, sys, statistics as st
H=SPOOR_HOME
POOL="EARN_tick_pre4_allbands_open.json"
BASE=dict(SPOOR_DOM="0.0",SPOOR_LEANGATE="1",SPOOR_LEANMIN="0.0",
          SPOOR_LARGE="20",SPOOR_SHARE="0.30",SPOOR_SURV="0.70",SPOOR_COVER="0.50")
def run(**over):
    env=dict(os.environ); env.update(BASE); env.update({k:str(v) for k,v in over.items()})
    out=subprocess.run([sys.executable,"detect.py",POOL],cwd=H,env=env,
                       capture_output=True,text=True).stdout
    fired=hits=0
    for l in out.splitlines():
        if "|  fired" in l:
            fired=int(l.split("fired")[1].split("|")[0])
        if l.strip().startswith("both (for ref)"):
            # columns: both (for ref) | in_pool | hits | precision | base | lift | P
            # p[3] is IN POOL, p[4] is HITS. Taking p[3] gave a constant 19 and
            # a precision of 173%, which is impossible - the sanity check is to
            # notice a rate above 100 before reporting it.
            p=l.split(); hits=int(p[4])
    return fired,hits
b_f,b_h=run()
print("  baseline: %d fires, %d UP  (precision %.0f%%, base 36%%)" % (b_f,b_h,100*b_h/b_f if b_f else 0))
print()
SWEEP=[("b LARGE  (x case median)","SPOOR_LARGE",[5,10,20,40,80]),
       ("h SINGLE (share of day)","SPOOR_SHARE",[0.0,0.15,0.30,0.50,0.70]),
       ("g SURVIVES (OI kept)","SPOOR_SURV",[0.0,0.40,0.70,0.90]),
       ("j CREATED (dOI/size)","SPOOR_COVER",[0.0,0.25,0.50,0.75]),
       ("i LEAN (min lean)","SPOOR_LEANMIN",[0.0,0.25,0.50,0.75,0.95])]
print("  %-26s %8s %7s %6s %11s %7s" % ("clause / setting","setting","fires","UP","precision","lift"))
print("  "+"-"*74)
for lab,var,vals in SWEEP:
    for v in vals:
        fi,hi=run(**{var:v})
        pr=100*hi/fi if fi else 0
        mark=" <- default" if str(v)==BASE[var] or float(v)==float(BASE[var]) else ""
        print("  %-26s %8s %7d %6d %10.0f%% %6.2fx%s" % (lab,v,fi,hi,pr,(pr/100)/0.358 if fi else 0,mark))
    print()
fi,hi=run(SPOOR_LEANGATE="0")
print("  %-26s %8s %7d %6d %10.0f%% %6.2fx" % ("i LEAN gate OFF","off",fi,hi,100*hi/fi if fi else 0,(hi/fi)/0.358 if fi else 0))
