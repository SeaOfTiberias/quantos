#!/usr/bin/env python3
"""
Tuning round 1 (grid docs/TUNING_ROUNDS_2026-12-02.md, committed a5d5c07 before any number):
Darvas Bucket B trades with 15-minute exits (arms A and B, cached), filtered by a market trigger
read at the breakout day's close. 17 triggers x 2 arms; pick on in-sample (< 2024) monthly t.

    python scripts/tune_r1_darvas_trigger.py --breadth   # build the breadth series (cached)
    python scripts/tune_r1_darvas_trigger.py             # the grid
"""
from __future__ import annotations

import argparse
import json
import sys
from bisect import bisect_right
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import measure_darvas_intraday_exits as dx  # noqa: E402

INS_END, HALF, SEEN_END = date(2024, 1, 1), date(2021, 1, 1), date(2026, 10, 31)
MIN_INS, N_TRIALS = 150, 77
BREADTH_JSON = dx.CACHE.parent / "research_tuning" / "breadth_top500_sma200.json"
NIFTY_CSV = Path.home() / ".quantos" / "index_bars" / "NIFTY.csv"


# ---------------------------------------------------------------- series

def build_breadth() -> dict:
    from core.market_map.l1_store import Store
    from core.market_map.structure import latest_segment
    from scripts.measure_base_entry import universe_lookup
    member = universe_lookup()
    st = Store(dx.SNAP)
    above, total = {}, {}
    syms = [s for s in st.symbols() if member.names(s) & member.ever]
    for n, s in enumerate(syms, 1):
        df, _ = st.adjusted(s)
        if df is None or len(df) < 201:
            continue
        seg = latest_segment(df)
        c = seg["c"].astype(float).to_numpy()
        sma = pd.Series(c).rolling(200).mean().to_numpy()
        for d, x, m in zip(seg["date"], c, sma):
            d = pd.Timestamp(d).date()
            if d < date(2017, 1, 1) or np.isnan(m) or not member(s, d):
                continue
            k = d.isoformat()
            total[k] = total.get(k, 0) + 1
            above[k] = above.get(k, 0) + (x > m)
        if n % 100 == 0:
            print(f"{n}/{len(syms)}", file=sys.stderr, flush=True)
    out = {k: [above[k] / total[k], total[k]] for k in sorted(total)}
    BREADTH_JSON.parent.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(BREADTH_JSON, "w"))
    return out


def load_series():
    br = {date.fromisoformat(k): v[0] for k, v in json.load(open(BREADTH_JSON)).items()}
    bd = sorted(br)
    df = pd.read_csv(NIFTY_CSV)
    nd = [pd.Timestamp(x).date() for x in df["date"]]
    nc = df["c"].astype(float).to_numpy()
    sma = pd.Series(nc).rolling(200).mean().to_numpy()
    r252 = np.full(len(nc), np.nan)
    r252[252:] = nc[252:] / nc[:-252] - 1
    return bd, br, nd, nc, sma, r252


def at(dates: list, d: date) -> int:
    """Index of the last series date <= d (-1 if none)."""
    return bisect_right(dates, d) - 1


# ---------------------------------------------------------------- triggers

def market_triggers(series):
    bd, br, nd, nc, sma, r252 = series

    def b_at(d, back=0):
        i = at(bd, d) - back
        return br[bd[i]] if i >= 0 else np.nan

    def n_at(d):
        return at(nd, d)

    T = {}
    for x in (0.40, 0.50, 0.60, 0.70):
        T[f"breadth >= {x:.0%}"] = lambda d, x=x: b_at(d) >= x
    T["breadth rising (vs 20 sessions ago)"] = lambda d: b_at(d) > b_at(d, 20)
    T["NIFTY > SMA200"] = lambda d: nc[n_at(d)] > sma[n_at(d)]
    for y in (0.10, 0.20, 0.30):
        T[f"NIFTY 252d return <= {y:.0%}"] = lambda d, y=y: r252[n_at(d)] <= y
    for z in (0.05, 0.10):
        T[f"NIFTY / SMA200 - 1 <= {z:.0%}"] = lambda d, z=z: nc[n_at(d)] / sma[n_at(d)] - 1 <= z
    return T


def hit_rate_trigger(feed: list, arm: str, n: int):
    """feed: trades (dicts) with arm results; on day d, mean net R of the last n closed by d > 0."""
    closed = sorted((t[arm].exit_d, t[arm].net_r()) for t in feed)
    ds = [c[0] for c in closed]
    vs = [c[1] for c in closed]

    def f(d):
        k = bisect_right(ds, d)
        if k < n:
            return True
        return sum(vs[k - n:k]) / n > 0
    return f


# ---------------------------------------------------------------- scoring

def score(kept: list, arm: str, ai: int, plac: dict) -> dict:
    from scripts.measure_e4_book import deflated_sharpe
    ins = [t for t in kept if t["entry_d"] < INS_END]
    seen = [t for t in kept if t["entry_d"] >= INS_END]
    nr = [(t["entry_d"], t[arm].net_r()) for t in ins]
    m = dx.monthly(nr)
    real = dx.mean([v for _, v in nr])
    seeds = []
    for s in range(dx.N_PLACEBO):
        vals = [plac[(t["sym"], t["entry_d"])][s] for t in ins]
        seeds.append(dx.mean([v[ai] for v in vals if v is not None]))
    seeds.sort()
    p95 = seeds[int(0.95 * len(seeds)) - 1] if seeds else float("nan")
    ds = deflated_sharpe(m, N_TRIALS) if len(m) >= 3 else {"dsr": float("nan")}
    out = dict(n=len(ins), n_seen=len(seen), mean=real, t=dx.tstat(m), months=len(m),
               c2=dx.mean([t[arm].net_r(2.0) for t in ins]), p95=p95, pmed=seeds[len(seeds) // 2] if seeds else float("nan"),
               dsr=ds["dsr"], h1=dx.mean([v for d, v in nr if d < HALF]), h2=dx.mean([v for d, v in nr if d >= HALF]),
               seen=dx.mean([t[arm].net_r() for t in seen]),
               seen_pct=dx.mean([t[arm].net_pct() for t in seen]), ins_pct=dx.mean([t[arm].net_pct() for t in ins]))
    out["checks"] = {"1 t >= 2.5": out["mean"] > 0 and out["t"] >= dx.T_PASS, "2 2x costs > 0": out["c2"] > 0,
                     "3 > placebo p95": out["mean"] > out["p95"], "4 DSR > 0.95 (N 77)": out["dsr"] > dx.DSR_PASS,
                     "5 halves > 0": out["h1"] > 0 and out["h2"] > 0, "6 2024+ > 0": out["seen"] > 0}
    return out


def run() -> list:
    res = dx.load_all()
    ok = [t for r in res for t in r["trades"] if t["bucket_b"] and t["status"] == "ok"]
    allw = [t for r in res for t in r["trades"] if t["status"] == "ok"]
    plac = {k: v for r in res for k, v in r["placebo"].items()}
    T = market_triggers(load_series())
    rows = []
    for ai, arm in enumerate(("A", "B")):
        trig = dict(T)
        for n in (10, 20, 40):
            trig[f"hit rate last {n} (Bucket B) > 0"] = hit_rate_trigger(ok, arm, n)
        for n in (20, 50, 100):
            trig[f"hit rate last {n} (all widths) > 0"] = hit_rate_trigger(allw, arm, n)
        base = score(ok, arm, ai, plac)
        rows.append((arm, "(no trigger: base)", base, True))
        for name, f in trig.items():
            kept = [t for t in ok if f(t["breakout"])]
            rows.append((arm, name, score(kept, arm, ai, plac), False))
    return rows


def report(rows: list) -> list:
    out = ["# Tuning round 1: Darvas 15-minute exits + market trigger", "",
           "Grid committed a5d5c07 before any number. In-sample = entries before 2024-01-01; seen = 2024-01 .. 2026-10.", "",
           "| Arm | Trigger | In-sample trades | Mean net R | t | 2x costs | Placebo med / p95 | DSR (N 77) | Halves | 2024+ trades | 2024+ net R | Checks |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for arm, name, s, _ in rows:
        n_ok = sum(s["checks"].values())
        out.append(f"| {arm} | {name} | {s['n']} | {s['mean']:+.3f} | {s['t']:.2f} | {s['c2']:+.3f} | {s['pmed']:+.3f} / {s['p95']:+.3f} | "
                   f"{s['dsr']:.3f} | {s['h1']:+.3f} / {s['h2']:+.3f} | {s['n_seen']} | {s['seen']:+.3f} | {n_ok}/6 |")
    cands = [(arm, name, s) for arm, name, s, base in rows if not base and s["n"] >= MIN_INS]
    arm, name, s = max(cands, key=lambda x: x[2]["t"])
    out += ["", f"## Chosen on in-sample t (>= {MIN_INS} trades): arm {arm}, {name}", "",
            f"in-sample {s['n']} trades, mean net R {s['mean']:+.3f} ({s['ins_pct']:+.2%} per trade), t {s['t']:.2f} on {s['months']} months; "
            f"2024+ {s['n_seen']} trades, {s['seen']:+.3f} R ({s['seen_pct']:+.2%})", ""]
    out += [f"- {k}: {'holds' if v else 'FAILS'}" for k, v in s["checks"].items()]
    passed = all(s["checks"].values())
    out += ["", f"**ROUND 1: {'GOES TO FORWARD PAPER (tuned)' if passed else 'FAIL - nothing goes to forward paper'}**"]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--breadth", action="store_true")
    a = ap.parse_args(argv)
    if a.breadth or not BREADTH_JSON.exists():
        b = build_breadth()
        ks = sorted(b)
        print(f"breadth days {len(ks)}: {ks[0]} .. {ks[-1]}; members median {sorted(v[1] for v in b.values())[len(b) // 2]}",
              file=sys.stderr)
        if a.breadth:
            return 0
    sys.stdout.buffer.write(("\n".join(report(run())) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
