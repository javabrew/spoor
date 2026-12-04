"""CEILING TEST v2 - rebuilt after v1 failed its positive control.

WHY v1 WAS VOID
  v1 gave every selected feature a weight of exactly +1 or -1. A PERFECT
  predictor became one of seven equal votes and was outvoted by six irrelevant
  ones: handed the ANSWER ITSELF it reached only AUC 0.727, while pure noise
  reached 0.586 - above the 0.551 it reported for the real features. Any null
  it produced was an artefact of the harness, not of the data.

WHAT v2 CHANGES
  1. real weight fitting (logistic likelihood, gradient descent) instead of
     +1/-1 votes, so one strong feature can dominate nine weak ones
  2. features standardised, heavy-tailed dollar/count features logged first,
     so scale cannot decide the fit
  3. the bar is the PERMUTED ceiling from the same fitting procedure, not a
     number I chose. Fitting 10 free weights to ~450 cases reaches AUC ~0.62
     on pure noise BY CONSTRUCTION; that is the floor, and the real features
     must clear it, not 0.50.
  4. positive controls run on the same data, every call. A planted perfect
     predictor must come back at ~1.00 or nothing else is reported.
"""
import math, random, statistics as st
exec(open("theme_mine.py").read().split("THEMES = (")[0])

case = {}
for t in ALL:
    if t["case"] not in case or t["prem"] > case[t["case"]]["prem"]:
        case[t["case"]] = t
rows = [dict(v, down=(gap[v["case"]] <= -10)) for v in case.values()]
rnd = random.Random(42)
for r in rows:
    d = 1.0 if r["down"] else 0.0
    r["p_perfect"] = d
    r["p_strong"]  = d + rnd.gauss(0, 0.55)
    r["p_weak"]    = d + rnd.gauss(0, 1.9)
    r["p_none"]    = rnd.gauss(0, 1.0)

REAL  = ["prem", "clip", "cnt", "ask", "iv", "prior", "otm", "dte", "sb"]
HEAVY = {"prem", "clip", "cnt"}


def auc(v, l):
    p = [x for x, y in zip(v, l) if y]; q = [x for x, y in zip(v, l) if not y]
    if not p or not q:
        return None
    return sum(1.0 if a > b else 0.5 if a == b else 0.0
               for a in p for b in q) / (len(p) * len(q))


def design(keys):
    X = [[math.log1p(max(r[k], 0.0)) if k in HEAVY else float(r[k])
          for k in keys] for r in rows]
    for j in range(len(keys)):
        col = [x[j] for x in X]
        m = st.mean(col); s = st.pstdev(col) or 1.0
        for x in X:
            x[j] = (x[j] - m) / s
    return X


def fit(X, y, iters=3000, lr=0.5, l2=1e-4):
    n, d = len(X), len(X[0]); w = [0.0] * d; b = 0.0
    for _ in range(iters):
        gw = [0.0] * d; gb = 0.0
        for xi, yi in zip(X, y):
            z = b + sum(w[j] * xi[j] for j in range(d))
            e = 1 / (1 + math.exp(-max(min(z, 30), -30))) - (1.0 if yi else 0.0)
            for j in range(d):
                gw[j] += e * xi[j]
            gb += e
        for j in range(d):
            w[j] -= lr * (gw[j] / n + l2 * w[j])
        b -= lr * gb / n
    return w, b


def ceiling(keys, lab, X=None):
    X = X if X is not None else design(keys)
    w, b = fit(X, lab)
    return auc([b + sum(w[j] * x[j] for j in range(len(keys))) for x in X], lab), w


lab = [r["down"] for r in rows]
print("  %d cases, %d DOWN (%.0f%%), %d features fitted freely in-sample\n"
      % (len(rows), sum(lab), 100 * sum(lab) / len(rows), len(REAL)))

# ---- the noise floor for THIS design: same fit, labels shuffled -------------
Xr = design(REAL)
rp = random.Random(5); sh = list(lab); null = []
for _ in range(60):
    rp.shuffle(sh)
    null.append(ceiling(REAL, sh, Xr)[0])
null.sort()
floor95 = null[56]
print("  NOISE FLOOR, labels shuffled, same 9 features and same fitting")
print("    median %.3f   75th %.3f   95th %.3f   max %.3f"
      % (null[30], null[45], floor95, null[-1]))
print("    -> an in-sample ceiling below %.3f means NOTHING.\n" % floor95)

# ---- positive controls, on this data ---------------------------------------
print("  POSITIVE CONTROLS (plant added as a 10th feature)")
ctl = {}
for p in ("p_perfect", "p_strong", "p_weak", "p_none"):
    ctl[p] = ceiling(REAL + [p], lab)[0]
    print("    %-10s AUC %.3f" % (p, ctl[p]))
ok = ctl["p_perfect"] >= 0.99 and ctl["p_strong"] >= 0.80 and ctl["p_weak"] > ctl["p_none"]
print("\n  p_perfect %.3f (need >=0.99) | p_strong %.3f (need >=0.80) | "
      "p_weak %.3f > p_none %.3f (%s)"
      % (ctl["p_perfect"], ctl["p_strong"], ctl["p_weak"], ctl["p_none"],
         "yes" if ctl["p_weak"] > ctl["p_none"] else "NO"))
print("  HARNESS %s" % ("VALIDATED" if ok else "STILL BROKEN - nothing below is reportable"))
if not ok:
    raise SystemExit

# ---- the actual ceiling ----------------------------------------------------
a, w = ceiling(REAL, lab, Xr)
p = (sum(1 for x in null if x >= a) + 1) / (len(null) + 1)
print("\n  CEILING on the real forward features   AUC %.3f" % a)
print("  noise floor median %.3f, 95th %.3f  ->  p = %.3f" % (null[30], floor95, p))
print("  v1 reported 0.551 with a harness that could not find a perfect plant.")
print("\n  fitted weights (standardised; sign is toward DOWN)")
for k, wi in sorted(zip(REAL, w), key=lambda t: -abs(t[1])):
    print("    %-8s%+8.3f" % (k, wi))
print("\n  VERDICT: real features %s the noise floor they are fitted against."
      % ("CLEAR" if p <= 0.05 else "DO NOT clear"))
