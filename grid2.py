# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import os, re, subprocess, sys
H=SPOOR_HOME; POOL="EARN_tick_pre4_allbands_open.json"
print("  %-30s %6s %5s %10s %7s %7s" % ("config","fires","UP","precision","lift","P(>=)"))
print("  "+"-"*72)
for large in ("20","5","0"):
    for lm in ("0.0","0.9"):
        env=dict(os.environ)
        env.update(dict(SPOOR_DOM="0.0",SPOOR_LEANGATE="1",SPOOR_OTMONLY="1",
                        SPOOR_LARGE=large,SPOOR_LEANMIN=lm))
        out=subprocess.run([sys.executable,"detect.py",POOL],cwd=H,env=env,
                           capture_output=True,text=True).stdout
        f=re.search(r"fired\s+(\d+)",out)
        b=re.search(r"both \(for ref\)\s+(\d+)\s+(\d+)\s+(\d+)%\s+(\d+)%\s+([\d\.]+)x\s+([\d\.]+)",out)
        lab="b=%-3s lean>%s" % (large if large!="0" else "off",lm)
        if f and b:
            print("  %-30s %6d %5s %9s%% %6sx %7s" % (lab,int(f.group(1)),b.group(2),b.group(3),b.group(5),b.group(6)))
        else:
            print("  %-30s  no fires or unparsed" % lab)
