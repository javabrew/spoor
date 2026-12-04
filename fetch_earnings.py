"""SEC filings for the live universe, so the earnings exclusion can be wired.

The scan fired on 68 of 466 eligible names - 15%, unreadable as a morning list -
and the list is visibly full of late-October reporters. But only 9 of the 68 had
earnings history on file, so the contamination could not be measured.

8-K item 2.02 is the earnings release. Free from SEC, incremental, merges into
the existing filings cache.
"""
import json, pathlib, time
from ma_events_big import _get, tickers_by_cik

H=pathlib.Path(__file__).parent; D=H/"data"; F=D/"filings.json"

def main():
    uni=set(json.loads((H/"universe_optionable.json").read_text()))
    cache=json.loads(F.read_text())
    tk=tickers_by_cik()
    cik={}
    for c,ts in tk.items():
        for t in ts: cik.setdefault(t,c)
    todo=sorted(s for s in uni if s not in cache and s in cik)
    nocik=sorted(s for s in uni if s not in cache and s not in cik)
    print(f"universe {len(uni)} | cached {len(uni & set(cache))} | "
          f"to fetch {len(todo)} | no CIK {len(nocik)}\n")
    for i,s in enumerate(todo,1):
        try:
            d=json.loads(_get(f"https://data.sec.gov/submissions/CIK{cik[s]:010d}.json"))
        except Exception as e:
            cache[s]={"err":type(e).__name__}; continue
        r=d.get("filings",{}).get("recent",{})
        f_,it,dt=r.get("form",[]),r.get("items",[]),r.get("filingDate",[])
        it=it or [""]*len(f_)
        cache[s]=[[f_[j],it[j] or "",dt[j]] for j in range(len(f_))]
        time.sleep(0.12)
        if i%100==0:
            print(f"  {i}/{len(todo)}",flush=True); F.write_text(json.dumps(cache))
    F.write_text(json.dumps(cache))
    ok=sum(1 for s in uni if isinstance(cache.get(s),list))
    print(f"\nfilings now cached for {ok}/{len(uni)} universe names")
    if nocik: print(f"no CIK mapping: {' '.join(nocik[:30])}")

if __name__=="__main__":
    main()
