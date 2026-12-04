"""Strike grids for the remaining names, from the live chain. Small pull.

38 of the 123 dated events have no cached strike spacing. Most are still listed,
so get_option_chain returns a real grid. The handful that are fully delisted
(ANSS DFS MRO USM) have no chain and stay uncollectable - DXFeed serves expired
OPTIONS but not delisted EQUITIES.

Spacing is LEARNED from the chain, never guessed from the price level.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, json, pathlib, statistics, sys
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.instruments import get_option_chain

D = pathlib.Path(__file__).parent / "data"


async def main():
    ev = json.loads((pathlib.Path(__file__).parent / "events_final.json").read_text())
    conv = json.loads((D / "strike_conv.json").read_text())

    def step(s):
        c = conv.get(s)
        if c is None:
            return None
        return (c.get("step") if isinstance(c, dict) else c) or None

    todo = sorted(s for s in ev if not step(s))
    print(f"{len(todo)} names need a strike grid\n")
    session = await fdj.get_session()
    got = fail = 0
    for s in todo:
        try:
            ch = await get_option_chain(session, s)
        except Exception as e:
            print(f"  {s:<7}{type(e).__name__}")
            fail += 1
            continue
        ks = sorted({float(o.strike_price) for v in ch.values() for o in v})
        if len(ks) < 4:
            print(f"  {s:<7}only {len(ks)} strikes")
            fail += 1
            continue
        diffs = [round(b - a, 4) for a, b in zip(ks, ks[1:]) if 0 < b - a < 1e4]
        st = statistics.mode(diffs) if diffs else None
        if not st:
            fail += 1
            continue
        conv[s] = {"step": st, "nk": len(ks), "kmin": ks[0], "kmax": ks[-1]}
        got += 1
        print(f"  {s:<7}step {st:<6} {len(ks):>3} strikes  {ks[0]:g} .. {ks[-1]:g}")
    (D / "strike_conv.json").write_text(json.dumps(conv, indent=0))
    print(f"\n{got} recovered, {fail} still without a grid")
    left = sorted(s for s in ev if not step(s))
    print(f"uncollectable for want of a grid: {' '.join(left)}")


if __name__ == "__main__":
    asyncio.run(main())
