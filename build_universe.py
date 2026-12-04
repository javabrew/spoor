"""Build the live scan universe: price the EDGAR concentration/dependence list.

The pool we can build from cached files is only the 199 M&A targets - names that
already had their event - because the only price files on disk are the S&P 500
and those targets. Useless for a forward scan.

The right pool is the EDGAR list: companies whose 10-K discloses revenue
concentration or customer dependence. That is small-cap-skewed by nature, and
it serves the short side too (a small company losing its largest customer).

Step 1 here: quotes, to find which sit in $5-$150. Cheap and batched.
Step 2 (chains) runs only on the survivors.

Writes universe_quotes.json and universe.json
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, json, pathlib, sys
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj

H=pathlib.Path(__file__).parent; D=H/"data"
LO,HI=5.0,float("inf")   # ceiling dropped 2026-10-25: share price is not deal likelihood

async def main():
    conc={h["sym"] for h in json.loads((D/"concentration_hits.json").read_text())}
    dep={h["sym"] for h in json.loads((D/"dependence_hits.json").read_text())}
    tgt=set(json.loads((D/"ma_px_big.json").read_text()))
    cands=sorted((conc|dep|tgt) - {""})
    cands=[c for c in cands if c.isalpha() and 1<=len(c)<=5]
    print(f"{len(conc)} concentration + {len(dep)} dependence + {len(tgt)} targets")
    print(f"-> {len(cands)} clean tickers to quote\n")
    s=await fdj.get_session()
    # fdj.fetch_quotes raises pydantic ValidationError on these symbols - the
    # library's MarketData model requires summary-date / prev-close-date and the
    # REST endpoint is not returning them. Use the DXFeed candle path instead,
    # which is what built the price history files in the first place.
    from datetime import date, timedelta
    start = date.today() - timedelta(days=12)
    px={}
    # 35 is the DXFeed candle-subscription ceiling - 150 raised ExceptionGroup
    # on every chunk and returned nothing, which read as 'no prices' rather
    # than 'request too large'.
    CH=35
    for i in range(0,len(cands),CH):
        chunk=cands[i:i+CH]
        try:
            got=await fdj.daily_closes(s, chunk, start, timeout=45, idle=5)
        except Exception as e:
            print(f"  chunk {i}: {type(e).__name__}"); continue
        for sym,ser in (got or {}).items():
            if ser:
                px[sym]=ser[max(ser)]
        print(f"  {min(i+CH,len(cands))}/{len(cands)}  have {len(px)}", flush=True)
    (D/"universe_quotes.json").write_text(json.dumps(px))
    band=sorted(s_ for s_,p in px.items() if LO<=p<=HI)
    (H/"universe.json").write_text(json.dumps(band))
    print(f"\nquoted {len(px)} of {len(cands)}")
    print(f"in band >=${LO:.0f} (no ceiling): {len(band)}")
    conv=json.loads((D/"strike_conv.json").read_text())
    def step(x):
        c=conv.get(x)
        return None if c is None else ((c.get("step") if isinstance(c,dict) else c) or None)
    need=[x for x in band if not step(x)]
    (H/"universe_need_grid.json").write_text(json.dumps(need))
    print(f"  have a strike grid: {len(band)-len(need)}")
    print(f"  need a chain lookup: {len(need)}")
    print(f"\nwrote universe.json, universe_need_grid.json, data/universe_quotes.json")

if __name__=="__main__":
    asyncio.run(main())
