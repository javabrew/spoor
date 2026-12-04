"""Score the FROZEN combination spec. Once. No parameters to choose.

FROZEN_combo.md, written before this sample was collected:
    LEG 1  a put contract-day with sigma = ln(S/K)/(IV_case*sqrt(T)) >= 2.0
           and no nearer-strike put, same session and expiry, within 0.8x its
           volume.  Fires if the case has at least one.
    LEG 2  IV_case at or above the MEDIAN of THIS sample.
    SIGNAL both legs -> predict DOWN.
    PASS   LR+ >= 1.5 with a cluster-robust 95% CI excluding 1.
           Bootstrap resamples ANCHOR DATES, not cases.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, math, pathlib, random, statistics as st
from collections import defaultdict
from datetime import date

H = pathlib.Path(SPOOR_HOME)
eq = json.loads((H / "broad_daily.json").read_text())


def ed(x):
    return date(2000 + int(x[:2]), int(x[2:4]), int(x[4:6]))


cells = defaultdict(lambda: defaultdict(list)); meta = {}
for r in csv.DictReader(open(H / "combotest.csv")):
    k = (r["sym"], r["anchor"])
    meta[k] = (float(r["gap"]), float(r["iv_case"]), r["anchor"])
    try:
        v = float(r["volume"] or 0); K = float(r["strike"]); c = float(r["close"] or 0)
    except (TypeError, ValueError):
        continue
    if v <= 0 or c <= 0 or r["date"] > r["pre_end"]:
        continue
    cells[k][(r["date"], r["expiry"])].append((r["side"], K, v, c))

obs = []
for k, cs in cells.items():
    gap, ivc, anch = meta[k]; sp = eq.get(k[0]) or {}
    fired = False
    for (d, exp), legs in cs.items():
        S = sp.get(d)
        if not S:
            continue
        T = max((ed(exp) - date.fromisoformat(d)).days, 1) / 365.0
        byk = defaultdict(float)
        for sd, K, v, c in legs:
            if sd == "P" and K < S:
                byk[K] += v
        far = [(K, v) for K, v in byk.items()
               if math.log(S / K) / (ivc * math.sqrt(T)) >= 2.0]
        near = [v for K, v in byk.items()
                if math.log(S / K) / (ivc * math.sqrt(T)) < 2.0]
        for K, v in far:
            if any(min(v, x) / max(v, x) >= 0.8 for x in near):
                continue
            fired = True
    obs.append(dict(sym=k[0], date=anch, down=gap < 0, trace=fired, iv=ivc))

med = st.median([o["iv"] for o in obs])
for o in obs:
    o["sig"] = o["trace"] and o["iv"] >= med

n = len(obs); nd = sum(1 for o in obs if o["down"])
print(f"  CONFIRMATION SAMPLE - calendar 2025, scored once")
print(f"  {n} cases   {nd} DOWN / {n-nd} UP   IV median {med:.2f}\n")
tp = sum(1 for o in obs if o["down"] and o["sig"])
fp = sum(1 for o in obs if not o["down"] and o["sig"])
fn = nd - tp; tn = (n - nd) - fp
print(f"            {'DOWN':>7}{'UP':>7}")
print(f"  fired   {tp:>7}{fp:>7}")
print(f"  quiet   {fn:>7}{tn:>7}")


def lr(s):
    d = [o["sig"] for o in s if o["down"]]; u = [o["sig"] for o in s if not o["down"]]
    if not d or not u:
        return None
    a = sum(d) / len(d); b = sum(u) / len(u)
    if b == 0:
        b = 0.5 / len(u)
    return a / b if a > 0 else None


pt = lr(obs)
bydate = defaultdict(list)
for o in obs:
    bydate[o["date"]].append(o)
dates = list(bydate)
rnd = random.Random(11); bs = []
for _ in range(6000):
    s = []
    for _ in range(len(dates)):
        s += bydate[dates[rnd.randrange(len(dates))]]
    v = lr(s)
    if v is not None:
        bs.append(v)
bs.sort()
lo, hi = bs[int(.025 * len(bs))], bs[int(.975 * len(bs))]
print(f"\n  {len(dates)} distinct anchor dates")
print(f"  LR+ {pt:.2f}   cluster-robust 95% CI [{lo:.2f}, {hi:.2f}]")
print(f"  training was LR 1.92 [1.17, 3.47]")
print(f"\n  PASS line: LR+ >= 1.5 with the CI excluding 1")
print(f"  VERDICT: {'PASS' if (pt >= 1.5 and lo > 1.0) else 'FAIL'}")
for lbl, f in (("leg 1 alone (2-sigma trace)", lambda o: o["trace"]),
               ("leg 2 alone (high IV)", lambda o: o["iv"] >= med)):
    d = [f(o) for o in obs if o["down"]]; u = [f(o) for o in obs if not o["down"]]
    a = sum(d) / len(d); b = sum(u) / len(u) or 0.5 / len(u)
    print(f"    {lbl:<30} LR {a/b if b else 0:.2f}   fires {sum(1 for o in obs if f(o))}/{n}")
