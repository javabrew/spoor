"""Phase-2 discriminator 6: does the SECTOR explain this name's move?

The only discriminator that looks at the UNDERLYING rather than the option
chain, which is why it is the one that can genuinely multiply with phase 1 -
correlated evidence does not compound, and discriminators 1, 3 and 4 are all
functions of the same tape mb34 already reads.

FIX, 2026-10-26, is the case it was built from. +7.5% off the 23rd looked
name-specific until the peer group was quoted: GEV +5.1, POWL +4.9, PWR +4.1,
VRT +3.2, MTZ +1.3 against SPY +0.7. FIX fell 1.7x the peer average into the
23rd and bounced 2.0x out of it - the SAME ratio both directions, which is
plain beta. It was also still 11% below its Oct-21 level, so the "breakout" was
half a retrace of a 17% two-session fall.

PEERS ARE DERIVED, NOT LOOKED UP. No sector map: for each name the peer set is
the most-correlated names in the universe over the trailing year, on daily
returns. A static classification would have put FIX under "construction" and
missed that it trades as a data-centre power name.

WHAT THIS CANNOT SEE: a genuine event that happens to hit a whole sector at
once - a regulatory ruling, a commodity move. Those will look "explained" and
be wrongly discounted. The residual is evidence, not a verdict.

Writes data/peers.json (cached, rebuilt with --rebuild) and sector_check.csv.

Usage:  python3.12 study/spoor/sector_check.py [--rebuild]
"""
import csv
import json
import pathlib
import sys

import numpy as np

H = pathlib.Path(__file__).parent
D = H / "data"
PEERS = D / "peers.json"
N_PEERS, LOOKBACK, MIN_OVERLAP = 8, 250, 120
MOVE_WIN = 3            # sessions of move to explain


def series(eq, s):
    return {k: (v[0] if isinstance(v, list) else v)
            for k, v in (eq.get(s) or {}).items()
            if (v[0] if isinstance(v, list) else v) and len(k) == 10
            and k <= "2099-01-01"}


def build_peers(eq, names):
    """most-correlated names on daily returns, trailing LOOKBACK sessions"""
    ser, dates = {}, set()
    for s in names:
        d = series(eq, s)
        ks = sorted(d)[-(LOOKBACK + 1):]
        if len(ks) < MIN_OVERLAP:
            continue
        ser[s] = {ks[i]: np.log(d[ks[i]] / d[ks[i - 1]])
                  for i in range(1, len(ks))}
        dates |= set(ser[s])
    cal = sorted(dates)[-LOOKBACK:]
    ix = {d: i for i, d in enumerate(cal)}
    M = np.full((len(ser), len(cal)), np.nan)
    syms = sorted(ser)
    for r, s in enumerate(syms):
        for d, v in ser[s].items():
            if d in ix:
                M[r, ix[d]] = v
    ok = np.isfinite(M)
    M0 = np.where(ok, M, 0.0)
    n = ok.sum(1)
    mu = M0.sum(1) / np.maximum(n, 1)
    Mc = np.where(ok, M - mu[:, None], 0.0)
    sd = np.sqrt((Mc ** 2).sum(1) / np.maximum(n - 1, 1))
    sd[sd == 0] = 1e-9
    Z = Mc / sd[:, None]
    C = (Z @ Z.T) / np.maximum((ok.astype(float) @ ok.astype(float).T) - 1, 1)
    out = {}
    for i, s in enumerate(syms):
        c = C[i].copy()
        c[i] = -np.inf
        c[(ok[i] & ok).sum(1) < MIN_OVERLAP] = -np.inf
        top = np.argsort(c)[::-1][:N_PEERS]
        out[s] = [[syms[j], round(float(c[j]), 3)] for j in top
                  if np.isfinite(c[j]) and c[j] > 0.2]
    return out


def main():
    eq = json.loads((D / "equity_daily.json").read_text())
    uni = sorted(set(json.loads((H / "universe_optionable.json").read_text())))
    if "--rebuild" in sys.argv or not PEERS.exists():
        print(f"  building peer sets for {len(uni)} names ...", flush=True)
        p = build_peers(eq, uni)
        PEERS.write_text(json.dumps(p))
        print(f"  wrote {PEERS.name}: {sum(1 for v in p.values() if v)} names "
              f"with peers")
    peers = json.loads(PEERS.read_text())

    fires = list(csv.DictReader((H / "snapshots" / "fires.csv").open()))
    if not fires:
        print("  no fires")
        return
    rows = []
    for f in fires:
        s = f["sym"]
        pr = peers.get(s) or []
        d = series(eq, s)
        ks = sorted(d)
        if len(ks) < MOVE_WIN + 1 or not pr:
            rows.append((s, None, None, None, None, "no peers" if not pr
                         else "no price history"))
            continue
        mv = d[ks[-1]] / d[ks[-1 - MOVE_WIN]] - 1
        pm = []
        for q, _ in pr:
            dq = series(eq, q)
            kq = sorted(dq)
            if len(kq) < MOVE_WIN + 1:
                continue
            if kq[-1] != ks[-1]:
                continue                       # must be the same sessions
            pm.append(dq[kq[-1]] / dq[kq[-1 - MOVE_WIN]] - 1)
        if len(pm) < 3:
            rows.append((s, mv, None, None, None, "too few peers priced"))
            continue
        med = float(np.median(pm))
        sd = float(np.std(pm)) or 1e-9
        resid = mv - med
        z = resid / sd
        verdict = ("SECTOR - move is the group" if abs(z) < 1.0 else
                   "idiosyncratic" if abs(z) >= 2.0 else "partly sector")
        rows.append((s, mv, med, resid, z, verdict))

    rows.sort(key=lambda r: (-(abs(r[4]) if r[4] is not None else -1)))
    print(f"\n  SECTOR CHECK - {MOVE_WIN}-session move vs derived peer group\n")
    print(f"  {'sym':<7}{'move':>9}{'peers':>9}{'resid':>9}{'z':>7}  verdict")
    print("  " + "-" * 62)
    for s, mv, med, rs, z, v in rows:
        print(f"  {s:<7}{(f'{mv:+.1%}' if mv is not None else '-'):>9}"
              f"{(f'{med:+.1%}' if med is not None else '-'):>9}"
              f"{(f'{rs:+.1%}' if rs is not None else '-'):>9}"
              f"{(f'{z:+.1f}' if z is not None else '-'):>7}  {v}")
    with (H / "sector_check.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["sym", "move", "peer_median", "residual", "z", "verdict"])
        w.writerows(rows)
    n_sec = sum(1 for r in rows if r[5].startswith("SECTOR"))
    print(f"\n  {n_sec} of {len(rows)} fires have moves their peer group explains")
    print(f"  -> evidence, NOT a verdict: a regulatory ruling or commodity move")
    print(f"     hits a whole sector at once and would read as 'explained'.")


if __name__ == "__main__":
    main()
