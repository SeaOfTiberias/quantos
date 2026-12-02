#!/usr/bin/env python3
"""Falsification checks on S2 momentum from scripts/conditions_grid_long.py (run after it; reads its trade cache):
outliers, top-20 vs universe equal-weight, random-20 placebo (200 draws), split halves, momentum deciles. Gross close-to-close, NIFTY-hedged."""
import sys, pickle, numpy as np, pandas as pd
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import conditions_grid_long as g
tr, end = pickle.loads(g.CACHE.read_bytes())
m = tr[tr.strat == "S2 Momentum"].copy()
print("top 8 raw stock-months:"); print(m.nlargest(8, "raw")[["sym","entry","exit","raw"]].to_string())
print("bottom 5:"); print(m.nsmallest(5, "raw")[["sym","entry","raw"]].to_string())
m["mo"] = m.entry.dt.to_period("M")
mon = m.groupby("mo").hedged.mean()
print("median stock-month hedged", m.hedged.median(), " trimmed 1% mean", m.hedged.clip(m.hedged.quantile(.01), m.hedged.quantile(.99)).mean())
# placebo: random 20 from same universe each month, same cost convention (round trip charged every month = upper bound on cost)
stocks, V, E = g.load_stocks(); uni = g.universes(V, E); nifty = g.Nifty()
by = {}
for k, s in stocks.items(): by.setdefault(s.sym, []).append(s)
rng = np.random.default_rng(7)
months = sorted(x for x in uni if x >= pd.Period("2011-02","M"))
# per-month: hedged return of every universe stock held the month (close-to-close from prev month-end)
pool = {}
for mo in months:
    pe = (mo-1).to_timestamp(how="end").normalize(); rows=[]
    for sym in uni[mo]:
        for s in by.get(sym, []):
            k = np.searchsorted(s.d, np.datetime64(pe.date()), side="right")-1
            mm = np.nonzero(s.month == mo)[0]
            if k >= 252 and len(mm) and s.d[k] >= np.datetime64((pe-pd.Timedelta(days=7)).date()):
                r = s.c[mm[-1]]/s.c[k]-1
                rows.append((sym, r - nifty.ret(s.d[k],"c",s.d[mm[-1]],"c"), s.c[k-21]/s.c[k-252]-1))
    pool[mo] = pd.DataFrame(rows, columns=["sym","h","mom"]).astype({"h": float, "mom": float})
pool = {k: v for k, v in pool.items() if len(v) >= 40}
print("empty/small months dropped; months", len(pool), min(pool), max(pool))
EW = pd.Series({mo: p.h.mean() for mo, p in pool.items()})
TOP = pd.Series({mo: p.nlargest(20,"mom").h.mean() for mo, p in pool.items()})
print(f"gross close-to-close: top20 mom {TOP.mean():+.2%}/mo, universe equal-weight {EW.mean():+.2%}/mo, diff t {((TOP-EW).mean()/((TOP-EW).std()/np.sqrt(len(EW)))):+.2f}")
draws = [np.mean([p.sample(20, random_state=int(rng.integers(1e9))).h.mean() for p in pool.values()]) for _ in range(200)]
print(f"random-20 placebo: median {np.median(draws):+.2%}/mo, 95th {np.percentile(draws,95):+.2%}; top20 beats {np.mean(np.array(draws) < TOP.mean()):.0%} of draws")
for lo, hi in (("2011-02","2018-12"),("2019-01","2026-11")):
    sl = slice(pd.Period(lo,"M"), pd.Period(hi,"M")); d = (TOP-EW).loc[sl]
    print(lo, hi, f"top20-EW {d.mean():+.2%}/mo t {d.mean()/(d.std()/np.sqrt(len(d))):+.2f}")
# deciles
dec = []
for mo, p in pool.items():
    p = p.copy(); p["q"] = pd.qcut(p.mom.rank(method="first"), 10, labels=False); dec.append(p.groupby("q").h.mean())
print("momentum decile hedged mean/mo (0=worst..9=best):", " ".join(f"{v:+.2%}" for v in pd.concat(dec, axis=1).mean(axis=1)))
