"""Chain lookup for the universe: strike spacing, and which names are optionable.

968 of the 1,080 in-band names have no cached strike grid. The chain call
answers two things at once: the real strike spacing (never guessed from the
price level - that was the bug that silently zeroed a third of the first
sample), and whether the name has listed options at all. Most small caps do
not.

Writes data/strike_conv.json (merged) and universe_optionable.json
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, json, pathlib, statistics, sys
sys.path.insert(0,FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.instruments import get_option_chain

H=pathlib.Path(__file__).parent; D=H/"data"

async def main():
    need=json.loads((H/"universe_need_grid.json").read_text())
    conv=json.loads((D/"strike_conv.json").read_text())
    print(f"{len(need)} names need a chain lookup\n")
    s=await fdj.get_session()
    got=noopt=err=0
    for i,sym in enumerate(need,1):
        try:
            ch=await get_option_chain(s,sym)
        except Exception:
            err+=1; conv[sym]=None; continue
        ks=sorted({float(o.strike_price) for v in ch.values() for o in v})
        if len(ks)<4:
            noopt+=1; conv[sym]=None; continue
        diffs=[round(b-a,4) for a,b in zip(ks,ks[1:]) if 0<b-a<1e4]
        st=statistics.mode(diffs) if diffs else None
        if not st:
            noopt+=1; conv[sym]=None; continue
        conv[sym]={"step":st,"nk":len(ks),"nexp":len(ch),
                   "kmin":ks[0],"kmax":ks[-1]}
        got+=1
        if i%100==0:
            print(f"  {i}/{len(need)}  optionable {got}  no options {noopt}  "
                  f"err {err}", flush=True)
            (D/"strike_conv.json").write_text(json.dumps(conv,indent=0))
    (D/"strike_conv.json").write_text(json.dumps(conv,indent=0))
    band=json.loads((H/"universe.json").read_text())
    def step(x):
        c=conv.get(x)
        return None if c is None else ((c.get("step") if isinstance(c,dict) else c) or None)
    opt=sorted(x for x in band if step(x))
    (H/"universe_optionable.json").write_text(json.dumps(opt))
    print(f"\n{got} optionable, {noopt} no listed options, {err} errors")
    print(f"UNIVERSE: {len(opt)} optionable names at >=$5, no ceiling")
    print(f"wrote universe_optionable.json")

if __name__=="__main__":
    asyncio.run(main())
