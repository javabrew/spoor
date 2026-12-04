# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import os, re, subprocess, sys
H=SPOOR_HOME; POOL="EARN_tick_pre4_allbands_open.json"
BASE=dict(SPOOR_DOM="0.0",SPOOR_LEANGATE="1",SPOOR_OTMONLY="1",
          SPOOR_LARGE="0",SPOOR_SHARE="0.0",SPOOR_SURV="0.0",SPOOR_COVER="0.0")
print("  all size clauses off (b,h,g,j). Adding the two new parameters:")
print("  %-34s %6s %5s %10s %7s %7s" % ("config","fires","UP","precision","lift","P(>=)"))
print("  "+"-"*76)
for otmmin,cheap,lab in (("0","0","neither (baseline)"),
                         ("10","0","OTM floor 10% only"),
                         ("0","0.20","cheap<=$0.20 only"),
                         ("10","0.20","OTM 10% + cheap<=$0.20"),
                         ("15","0.20","OTM 15% + cheap<=$0.20")):
    env=dict(os.environ); env.update(BASE)
    env.update(dict(SPOOR_OTMMIN=otmmin,SPOOR_CHEAPPX=cheap))
    out=subprocess.run([sys.executable,"detect.py",POOL],cwd=H,env=env,capture_output=True,text=True).stdout
    f=re.search(r"fired\s+(\d+)",out)
    b=re.search(r"both \(for ref\)\s+(\d+)\s+(\d+)\s+(\d+)%\s+(\d+)%\s+([\d\.]+)x\s+([\d\.]+)",out)
    if f and b:
        print("  %-34s %6d %5s %9s%% %6sx %7s" % (lab,int(f.group(1)),b.group(2),b.group(3),b.group(5),b.group(6)))
    else: print("  %-34s  unparsed" % lab)
