#!/usr/bin/env python3
"""
Tuning round 3 (grid docs/TUNING_ROUNDS_2026-12-02.md, committed 5af0be6 before code or numbers):
short failed Darvas / momentum breakouts in F&O stocks. 32 configurations; pick on in-sample
(2019-02-11 .. 2023-12-31) monthly t; holdout (2024-01 .. 2026-10) computed for the chosen one only.

    python scripts/tune_r3_failed_breakout_short.py --check    # event counts, no P&L
    python scripts/tune_r3_failed_breakout_short.py            # the grid
"""
from __future__ import annotations

import argparse
import random
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date
from itertools import product
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import measure_darvas_intraday_exits as dx  # noqa: E402
from scripts import measure_base_entry_hedged as mh  # noqa: E402

RAW = Path("data_cache/nse_bhavcopy/raw")
START, INS_END, END = date(2019, 2, 11), date(2024, 1, 1), date(2026, 10, 31)
HALF = date(2021, 7, 1)
STK_SIDE, STT_SELL, IDX_SIDE = 0.0003, 0.0005, 0.0001
MOM_N, VOL_MULT, ATR_N, STOP_PAD = 252, 1.5, 14, 0.1
SOURCES, WS, MS, TS, HEDGES = ("darvas", "momentum"), (5, 10), (0.0, 0.5), (10, 20), ("none", "beta")
MIN_INS, N_TRIALS, N_PLACEBO, SEED = 150, 109, 200, 20261203


# ---------------------------------------------------------------- data

def fo_by_month() -> dict:
    from core.fno import bhavcopy_futures as bf
    from core.fno import bhavcopy_options as bo
    first = {}
    for p in sorted(RAW.glob("*.zip")):
        first.setdefault(p.stem[:6], p)
    out = {}
    for ym, p in first.items():
        d = date(int(ym[:4]), int(ym[4:]), int(p.stem[6:]))
        out[(d.year, d.month)] = {r.symbol for r in bf.parse_csv(bo.read_zip_text(p.read_bytes()), d, None, kind="stock")}
    return out


class Stock:
    def __init__(self, sym, daily):
        self.sym = sym
        self.d = [b.timestamp.date() for b in daily]
        self.o = np.array([b.open for b in daily], float)
        self.h = np.array([b.high for b in daily], float)
        self.l = np.array([b.low for b in daily], float)
        self.c = np.array([b.close for b in daily], float)
        self.v = np.array([b.volume for b in daily], float)
        pc = np.concatenate([[self.c[0]], self.c[:-1]])
        tr = np.maximum(self.h - self.l, np.maximum(abs(self.h - pc), abs(self.l - pc)))
        self.atr = np.convolve(tr, np.ones(ATR_N) / ATR_N, "full")[: len(tr)]
        self.atr[: ATR_N - 1] = np.nan
        self.month_idx = defaultdict(list)
        for k, x in enumerate(self.d):
            self.month_idx[(x.year, x.month)].append(k)


def load_stock(sym):
    from core.market_map.l1_store import Store
    from core.market_map.structure import latest_segment
    df, _ = Store(dx.SNAP).adjusted(sym)
    if df is None or len(df) < 300:
        return None
    return Stock(sym, dx.daily_list(latest_segment(df)))


def momentum_events(s: Stock) -> list:
    out = []
    for i in range(MOM_N, len(s.c)):
        lvl = s.h[i - MOM_N:i].max()
        if s.c[i] > lvl and s.c[i] > s.c[i - 1]:
            sm = s.v[max(0, i - 19): i + 1].mean()
            if sm > 0 and s.v[i] / sm >= VOL_MULT:
                out.append((i, float(lvl)))
    return out


def gather():
    """{sym: (Stock, {source: [(i, level)]})} for F&O stocks, breakouts in the window."""
    fo = fo_by_month()
    ever = set().union(*fo.values())
    darvas = {}
    for r in dx.load_all():
        if r["entries"]:
            darvas[r["sym"]] = [(e["i"], float(e["ceiling"])) for e in r["entries"]]
    from core.market_map.l1_store import Store
    syms = sorted(set(Store(dx.SNAP).symbols()) & ever)
    out, cnt = {}, Counter()
    for n, sym in enumerate(syms, 1):
        s = load_stock(sym)
        if s is None:
            cnt["short history"] += 1
            continue
        ev = {"darvas": darvas.get(sym, []), "momentum": momentum_events(s)}
        keep = {}
        for src, xs in ev.items():
            ok = []
            for i, lvl in xs:
                d = s.d[i]
                if d < START or d > END:
                    continue
                if sym not in fo.get((d.year, d.month), ()):
                    cnt[f"{src}: not F&O that month"] += 1
                    continue
                ok.append((i, lvl))
            keep[src] = ok
        out[sym] = (s, keep)
        if n % 100 == 0:
            print(f"{n}/{len(syms)}", file=sys.stderr, flush=True)
    return out, cnt


# ---------------------------------------------------------------- the short

def fut_cost(n_rolls: int, side: float) -> float:
    return (2 + 2 * n_rolls) * side + (1 + n_rolls) * STT_SELL


def walk(s: Stock, e: int, stop: float, T: int):
    """Short from the open of e; cover at a gap open / the stop, else the close of the T-th session."""
    last = min(e + T - 1, len(s.c) - 1)
    for j in range(e, last + 1):
        if j > e and s.o[j] >= stop:
            return j, float(s.o[j]), "stop (gap)"
        if s.h[j] >= stop:
            return j, stop, "stop"
    return last, float(s.c[last]), "time" if last == e + T - 1 else "data end"


def index_exit(why: str, o: float, c: float) -> float:
    if why == "stop (gap)":
        return o
    if why in ("time", "data end"):
        return c
    return min(o, c)


def beta_at(s: Stock, i: int, ix) -> float:
    lo = max(0, i - mh.BETA_N)
    pairs = [(s.c[j], ix.d[s.d[j]][1]) for j in range(lo, i + 1) if s.d[j] in ix.d]
    return mh.beta([p[0] for p in pairs], [p[1] for p in pairs])[0]


def settle(s: Stock, e: int, stop: float, T: int, hedge: str, ix, cost_mult: float = 1.0):
    entry = float(s.o[e])
    R = stop - entry
    j, px, why = walk(s, e, stop, T)
    if s.d[e] not in ix.d or s.d[j] not in ix.d:
        return None
    n_r = mh.rolls(s.d[e], s.d[j])
    r = (entry - px) / R - cost_mult * fut_cost(n_r, STK_SIDE) * entry / R
    if hedge == "beta":
        hb = beta_at(s, e - 1, ix)
        o, c = ix.d[s.d[j]]
        h_ret = index_exit(why, o, c) / ix.d[s.d[e]][0] - 1 - cost_mult * fut_cost(n_r, IDX_SIDE)
        r += hb * entry * h_ret / R
    return dict(sym=s.sym, d=s.d[e], r=r, why=why, pct=R / entry, e=e)


def shorts(data, src, W, m, T, hedge, ix, cost_mult=1.0, cnt=None):
    out = []
    for sym, (s, ev) in data.items():
        busy = -1
        for i, lvl in ev[src]:
            if i <= busy:
                continue
            busy = i + W
            a = s.atr[i]
            if np.isnan(a):
                continue
            k = next((k for k in range(i + 1, min(i + W, len(s.c) - 1) + 1) if s.c[k] < lvl - m * a), None)
            if k is None or k + 1 >= len(s.c):
                continue
            busy = max(busy, k)
            stop = float(s.h[i:k + 1].max() + STOP_PAD * a)
            if s.o[k + 1] >= stop:
                if cnt is not None:
                    cnt["opened at or above the stop"] += 1
                continue
            x = settle(s, k + 1, stop, T, hedge, ix, cost_mult)
            if x:
                out.append(x)
            elif cnt is not None:
                cnt["no NIFTY bar"] += 1
    return out


def placebo(data, real, T, hedge, ix) -> list:
    seeds = []
    for sd in range(N_PLACEBO):
        vals = []
        for x in real:
            s = data[x["sym"]][0]
            cands = [k for k in s.month_idx[(x["d"].year, x["d"].month)] if k > 0]
            k = random.Random(f"{SEED}-{sd}-{x['sym']}-{x['d']}").choice(cands)
            y = settle(s, k, float(s.o[k]) * (1 + x["pct"]), T, hedge, ix)
            if y:
                vals.append(y["r"])
        seeds.append(statistics.mean(vals))
    return sorted(seeds)


# ---------------------------------------------------------------- score

def stats(xs):
    m = dx.monthly([(x["d"], x["r"]) for x in xs])
    return dict(n=len(xs), mean=dx.mean([x["r"] for x in xs]), t=dx.tstat(m), months=len(m), m=m)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    data, cnt = gather()
    ix = mh.Index.load()
    out = ["# Tuning round 3: short failed breakouts in F&O stocks", "",
           "Grid committed 5af0be6 before code or numbers. In-sample = breakouts 2019-02-11 .. 2023-12-31; "
           "holdout 2024-01 .. 2026-10 (chosen configuration only).", "",
           f"F&O stocks with daily bars: {len(data)}; " + ", ".join(f"{k} {v}" for k, v in cnt.most_common()),
           "Breakouts in the window: " + ", ".join(f"{src} {sum(len(ev[src]) for _, ev in data.values())}" for src in SOURCES), ""]
    if a.check:
        for src, W, m in product(SOURCES, WS, MS):
            c2 = Counter()
            xs = shorts(data, src, W, m, 10, "none", ix, cnt=c2)
            out.append(f"- {src} W {W} m {m}: failures shorted {len(xs)} (in-sample {sum(x['d'] < INS_END for x in xs)}); {dict(c2)}")
        sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
        return 0
    from scripts.measure_e4_book import deflated_sharpe
    out += ["| Source | W | m (ATR) | T | Hedge | In-sample shorts | Mean net R | t (monthly) | 2x costs | Halves |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    rows = []
    for src, W, m, T, hg in product(SOURCES, WS, MS, TS, HEDGES):
        xs = [x for x in shorts(data, src, W, m, T, hg, ix) if x["d"] < INS_END]
        x2 = [x for x in shorts(data, src, W, m, T, hg, ix, 2.0) if x["d"] < INS_END]
        v = stats(xs)
        v["c2"] = dx.mean([x["r"] for x in x2])
        v["h1"] = dx.mean([x["r"] for x in xs if x["d"] < HALF])
        v["h2"] = dx.mean([x["r"] for x in xs if x["d"] >= HALF])
        v["xs"] = xs
        rows.append(((src, W, m, T, hg), v))
        out.append(f"| {src} | {W} | {m:g} | {T} | {hg} | {v['n']} | {v['mean']:+.3f} | {v['t']:.2f} | {v['c2']:+.3f} | "
                   f"{v['h1']:+.3f} / {v['h2']:+.3f} |")
    (src, W, m, T, hg), v = max([r for r in rows if r[1]["n"] >= MIN_INS], key=lambda r: r[1]["t"])
    pl = placebo(data, v["xs"], T, hg, ix)
    p95 = pl[int(0.95 * len(pl)) - 1]
    ds = deflated_sharpe(v["m"], N_TRIALS)
    ho = [x for x in shorts(data, src, W, m, T, hg, ix) if x["d"] >= INS_END]
    hv = stats(ho)
    checks = {"1 in-sample t >= 2.5": v["mean"] > 0 and v["t"] >= 2.5, "2 in-sample 2x costs > 0": v["c2"] > 0,
              "3 above placebo p95": v["mean"] > p95, "4 DSR > 0.95 (N 109)": ds["dsr"] > 0.95,
              "5 halves > 0": v["h1"] > 0 and v["h2"] > 0,
              "6 holdout mean > 0, t >= 1.5": hv["mean"] > 0 and hv["t"] >= 1.5}
    out += ["", f"## Chosen on in-sample t: {src}, W {W}, m {m:g}, T {T}, hedge {hg}", "",
            f"in-sample {v['n']} shorts, mean net R {v['mean']:+.3f}, t {v['t']:.2f} on {v['months']} months; "
            f"placebo (same-month random shorts) median {pl[len(pl) // 2]:+.3f}, p95 {p95:+.3f}; DSR {ds['dsr']:.3f}",
            f"holdout {hv['n']} shorts, mean net R {hv['mean']:+.3f}, t {hv['t']:.2f} on {hv['months']} months", ""]
    out += [f"- {k}: {'holds' if ok else 'FAILS'}" for k, ok in checks.items()]
    allx = v["xs"] + ho
    yrs = defaultdict(list)
    for x in allx:
        yrs[x["d"].year].append(x["r"])
    out += ["", "| Year | Shorts | Net R | Win rate |", "|---|---|---|---|"]
    out += [f"| {y} | {len(g)} | {statistics.mean(g):+.3f} | {sum(r > 0 for r in g) / len(g):.0%} |" for y, g in sorted(yrs.items())]
    out += ["", "Exits: " + ", ".join(f"{k} {n}" for k, n in Counter(x['why'] for x in allx).most_common()),
            f"Median stop distance {statistics.median(x['pct'] for x in allx):.1%} of entry",
            "", f"**ROUND 3: {'GOES TO FORWARD PAPER (tuned)' if all(checks.values()) else 'FAIL - nothing goes to forward paper'}**"]
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
