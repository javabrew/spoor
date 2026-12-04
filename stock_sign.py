"""Infer WHOSE option trade it was, from the dealer's stock hedge.

THE MECHANISM. The informed trader only ever BUYS the option. The dealer must
neutralise delta with stock and can only neutralise vega and gamma with another
option, so the dealer's STOCK leg leaks which side the customer took:

    CALL purchase + stock BOUGHT   -> dealer short a call   -> a real BULL
    CALL purchase + stock SOLD     -> hedging a sold PUT    -> the actor was a BEAR
    PUT  purchase + stock SOLD     -> dealer short a put    -> a real BEAR
    PUT  purchase + stock BOUGHT   -> hedging a sold CALL   -> the actor was a BULL

One field disambiguates four cases. See AMENDMENT 6 of FROZEN_conflict.md.

WHY THIS IS A CLASSIFIER, NOT A FILTER. On the six October fires, 5 of 6
preceded a >=3% move and only the SIGN was wrong on two (STT -4.1%, FIX -9.0%).
Those are not noise; on this reading they are informed PUT buying seen through
the dealer's offsetting call purchase. A filter would discard them. A classifier
CONVERTS them - 3 of 6 monetisable becomes potentially 5 of 6. That is the
difference between +47% and roughly double it per fire.

PRICE WILL NOT DO THIS and that is measured and closed: the hedge is 840 shares
(FTAI, 21 lots) to 12,000 (FLEX, 299 lots) against names trading millions a day,
so 2-5bp of impact inside 50bp of scatter - 10-20x below the noise floor
([[hedge-footprint-not-in-price]]). Signed FLOW is observable where price is not.

=============================================================================
THRESHOLDS, DECLARED 2026-11-14 BEFORE ANY DATA EXISTS. NOT FITTED.
=============================================================================
The equity stream started 2026-11-16, so NOTHING below has been scored. Each
number is an argument, and the alternates are REGISTERED so they cannot be
chosen later and presented as the primary.

WINDOW = the print's own minute, plus one minute either side (3 minutes).
    Argument: a dealer hedges delta immediately - it is the one leg they cannot
    defer. Wider windows admit more unrelated flow for no gain in the hedge
    they are trying to see.
    REGISTERED ALTERNATES: 1 minute (the print's only), and 11 minutes (+/-5).

STATISTIC = a ROBUST Z of the net signed imbalance, scaled by that name's own
    per-minute imbalance distribution:
        imb(minute)  = (buy_vol - sell_vol)
        z            = (sum imb over window - 3 * median_imb) / (3 * IQR_imb)
    Argument: the raw imbalance cannot be compared across names - 840 shares is
    24% of a minute on FLEX and 1.7% on a liquid mega-cap. Scaling by the name's
    OWN dispersion makes it comparable, and the median subtraction removes a
    name's standing drift. Median and IQR rather than mean and sd because
    per-minute equity imbalance has fat tails.

FIRE = |z| >= 1.0, direction from sign(z). Below that, ABSTAIN.
    Argument: 1.0 is one interquartile width of that name's own minute-to-minute
    variation. It is the weakest threshold that is not noise, chosen to favour
    RECALL because abstention costs us a case while a wrong sign costs a stake.
    REGISTERED ALTERNATES: 0.5 and 2.0.

ABSTAIN also when: fewer than 2 of the 3 minutes carry any equity rows, or more
    than 40% of the window's volume is UNDEFINED aggressor.

=============================================================================
Usage:  python3.12 stock_sign.py --selftest
        python3.12 stock_sign.py <orders.csv>      once equity flow exists
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, statistics as st, sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

H    = pathlib.Path(SPOOR_HOME)
FLOW = H / "DX_eqflow_permin_fwd.csv"
WINDOW_MIN   = 1       # minutes either side of the print's own minute
Z_FIRE       = 1.0
MIN_MINUTES  = 2       # of the 3 in the window
MAX_UNDEF    = 0.40

def load_flow(path=FLOW):
    """{sym: {minute: (buy, sell, undef)}} plus per-name median/IQR of imbalance."""
    per = defaultdict(dict)
    if not pathlib.Path(path).exists():
        return per, {}
    for r in csv.DictReader(open(path)):
        def g(k):
            try: return float(r.get(k) or 0)
            except Exception: return 0.0
        per[r["sym"]][r["minute_utc"][:16]] = (g("buy_vol"), g("sell_vol"), g("undef_vol"))
    stats = {}
    for s, d in per.items():
        imb = [b - sv for b, sv, _ in d.values()]
        if len(imb) < 30:            # too little to scale against
            stats[s] = None; continue
        q = sorted(imb)
        med = st.median(q)
        iqr = q[int(.75*len(q))] - q[int(.25*len(q))]
        stats[s] = (med, iqr if iqr > 0 else None)
    return per, stats

def classify(sym, opt_side, ts_utc, per, stats, window=WINDOW_MIN, zfire=Z_FIRE):
    """opt_side: 'C' or 'P'. Returns (verdict, z, detail).
    verdict in {BULL, BEAR, ABSTAIN} - the view of the CUSTOMER, not the dealer."""
    sstat = stats.get(sym)
    if not sstat or sstat[1] is None:
        return "ABSTAIN", None, "no per-name scale"
    med, iqr = sstat
    try:
        t = datetime.fromisoformat(str(ts_utc).replace("Z", "+00:00")).astimezone(timezone.utc)
    except Exception:
        return "ABSTAIN", None, "unparseable timestamp"
    mins = [(t + timedelta(minutes=d)).strftime("%Y-%m-%dT%H:%M")
            for d in range(-window, window + 1)]
    rowsd = [per.get(sym, {}).get(m) for m in mins]
    present = [x for x in rowsd if x]
    if len(present) < MIN_MINUTES:
        return "ABSTAIN", None, "only %d of %d minutes have flow" % (len(present), len(mins))
    bv = sum(x[0] for x in present); sv = sum(x[1] for x in present)
    uv = sum(x[2] for x in present)
    if bv + sv + uv <= 0:
        return "ABSTAIN", None, "no volume"
    if uv / (bv + sv + uv) > MAX_UNDEF:
        return "ABSTAIN", None, "%.0f%% of volume unsigned" % (100*uv/(bv+sv+uv))
    n = len(mins)
    z = ((bv - sv) - n*med) / (n*iqr)
    if abs(z) < zfire:
        return "ABSTAIN", z, "|z| below %.1f" % zfire
    stock_bought = z > 0
    # the dealer's stock leg, read back to the customer's view
    if opt_side == "C":
        return ("BULL" if stock_bought else "BEAR"), z, "call + stock %s" % ("bought" if stock_bought else "sold")
    else:
        return ("BEAR" if not stock_bought else "BULL"), z, "put + stock %s" % ("bought" if stock_bought else "sold")

def selftest():
    """Plant known answers. If these fail the logic is wrong, whatever the data says."""
    per = defaultdict(dict); 
    # a name with a tight imbalance distribution: median 0, IQR 1000
    import random
    random.seed(1)
    base = "2026-11-16T15:%02d"
    for i in range(60):
        v = random.gauss(0, 500)
        per["TEST"][base % i] = (50000 + v/2, 50000 - v/2, 0.0)
    stats = {"TEST": (0.0, 1000.0)}
    def plant(minute, net):
        per["TEST"][minute] = (50000 + net/2, 50000 - net/2, 0.0)
    cases = [
        # (option side, planted net stock flow, expected customer view)
        ("C", +9000, "BULL"),   # call bought, dealer buying stock  -> real bull
        ("C", -9000, "BEAR"),   # call bought, dealer SELLING stock -> hedging a sold put
        ("P", -9000, "BEAR"),   # put bought, dealer selling stock  -> real bear
        ("P", +9000, "BULL"),   # put bought, dealer BUYING stock   -> hedging a sold call
        ("C",   +100, "ABSTAIN"),  # below threshold
    ]
    print("SELF-TEST - planted answers, %d cases" % len(cases))
    ok = True
    for i,(side, net, want) in enumerate(cases):
        m = "2026-11-16T16:%02d" % (10+i*3)
        for d in (-1,0,1):
            mm = "2026-11-16T16:%02d" % (10+i*3+d)
            plant(mm, net/3.0)
        got, z, why = classify("TEST", side, m+":00+00:00", per, stats)
        flag = "OK " if got==want else "FAIL"
        if got!=want: ok=False
        print("  %s  side %s  net %+6.0f -> %-8s (want %-8s) z=%s  %s"
              % (flag, side, net, got, want, ("%+.2f"%z) if z is not None else "  -", why))
    print("  %s" % ("ALL PASS - the direction logic is correct" if ok else "FAILURES ABOVE"))
    return ok

if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(0 if selftest() else 1)
    per, stats = load_flow()
    tot = sum(len(v) for v in per.values())
    print("  %s: %d symbol-minutes across %d names" % (FLOW.name, tot, len(per)))
    if tot == 0:
        print("  NO EQUITY FLOW YET. Collection started 2026-11-16; this module is")
        print("  pre-registered and unscored. Run --selftest to check the logic.")
