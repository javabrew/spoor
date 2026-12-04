"""THE aggressor rule for an option print against its pre-trade quote. ONE copy,
imported by fill_quotes_all.py (new quotes) and resign_aggr.py (stored rows).

Fixed 2026-11-17. The old rule tested `px >= a - 0.01` FIRST, so wherever both
sides sat within 1c of the print it always answered LONG:
  * 1c-wide market, print AT THE BID   -> LONG   (600 of 92,040 orders; 77% NKE)
  * 2c-wide market, print AT THE MID   -> LONG
Always biased toward LONG, the side the UP detector reads.

  at or through the ask                     LONG
  at or through the bid                     SHORT
  within 1c of exactly one side             that side (unchanged for wide markets)
  within 1c of both: nearer side wins; dead centre -> INSIDE
  locked/crossed quote (a <= b)             INSIDE  (unclassifiable)
  strictly inside, not within 1c            INSIDE
OUTSIDE is kept for compatibility but cannot occur: through-the-quote prints are
assigned to the side they went through.
"""
EPS = 1e-6
TOL = 0.01

def aggr(px, b, a):
    if px is None or b is None or a is None: return ""
    if a - b < EPS: return "INSIDE"                 # locked: no side to hit
    if px >= a - EPS: return "LONG"
    if px <= b + EPS: return "SHORT"
    near_a = px >= a - TOL - EPS
    near_b = px <= b + TOL + EPS
    if near_a and not near_b: return "LONG"
    if near_b and not near_a: return "SHORT"
    if near_a and near_b:
        da, db = a - px, px - b
        if da < db - EPS: return "LONG"
        if db < da - EPS: return "SHORT"
        return "INSIDE"
    return "INSIDE"

if __name__ == "__main__":
    T = [((0.95,0.95,0.96),"SHORT","1c mkt at bid - THE BUG"), ((0.96,0.95,0.96),"LONG","1c at ask"),
         ((0.96,0.95,0.97),"INSIDE","2c mid"), ((0.97,0.95,0.97),"LONG","2c at ask"),
         ((1.49,1.00,1.50),"LONG","wide, 1c under ask"), ((1.01,1.00,1.50),"SHORT","wide, 1c over bid"),
         ((1.25,1.00,1.50),"INSIDE","wide mid"), ((1.55,1.00,1.50),"LONG","through ask"),
         ((0.95,1.00,1.50),"SHORT","through bid"), ((1.50,1.50,1.50),"INSIDE","locked"),
         ((0.39,0.38,0.41),"SHORT","3c, 1c over bid"), ((0.40,0.38,0.41),"LONG","3c, 1c under ask")]
    bad = 0
    for (px,b,a),want,lab in T:
        got = aggr(px,b,a); bad += got != want
        print("%-24s px %.2f  %.2f/%.2f  -> %-6s %s" % (lab, px, b, a, got, "" if got == want else "  <-- WRONG, wanted " + want))
    print("FAILURES:", bad)
