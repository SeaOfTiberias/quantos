"""Daily-trend cache for the intraday level-plan test: map_read(sym, as_of=D) (bars before D) ->
l1 tf D state, for every session D in the 5-minute data. Writes data_cache/intraday_trend.json."""
import csv, json, sys
from datetime import date
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, ".")
ROOT = Path("data_cache/index_bars_snapshot")


def one(job):
    sym, d = job
    from core.market_map.read import map_read
    r = map_read(sym, as_of=date.fromisoformat(d), index_root=ROOT)
    if "error" in r:
        return sym, d, None, r["error"][:80]
    tf = (r.get("l1") or {}).get("tf", {}).get("D", {})
    return sym, d, tf.get("state"), tf.get("last_bar")


if __name__ == "__main__":
    jobs = []
    for sym in ("NIFTY", "BANKNIFTY"):
        days = sorted({r["ts_ist"][:10] for r in csv.DictReader(open(f"data_cache/index_5m/{sym}.csv"))})
        jobs += [(sym, d) for d in days]
    out = {}
    with Pool(4) as p:
        for i, (sym, d, st, lb) in enumerate(p.imap_unordered(one, jobs, chunksize=20)):
            out.setdefault(sym, {})[d] = [st, lb]
            if i % 200 == 0:
                print(i, len(jobs), flush=True)
    Path("data_cache/intraday_trend.json").write_text(json.dumps(out))
    print("done", {k: len(v) for k, v in out.items()})
