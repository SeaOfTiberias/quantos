#!/usr/bin/env python3
"""
Intraday level plan, with-trend only, NIFTY and BANKNIFTY (pre-registration
docs/INTRADAY_LEVEL_PLAN_PREREG_2026-12-01.md, signed off 2026-12-01). Rules: core/intraday/level_plan.py.

    python scripts/measure_intraday_level_plan.py --check    # counts only, no P&L
    python scripts/measure_intraday_level_plan.py --worked   # 5 days in full, no averages
    python scripts/measure_intraday_level_plan.py            # the single full run (with the placebo)

Trend: data_cache/intraday_trend.json (research/intraday/build_trend_cache.py: map_read(sym, as_of=D),
i.e. the L1 map's daily structure from bars before D).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.intraday import level_plan as lp  # noqa: E402

SYMS = ("NIFTY", "BANKNIFTY")
DATA = Path("data_cache/index_5m")
TREND = Path("data_cache/intraday_trend.json")
HALF = date(2023, 1, 1)
T_PASS = 2.5
N_PLACEBO, SEED, SHIFT = 200, 20261201, 0.005
MIN_MONTH = 3
WORKED = (("NIFTY", "2019-06-12"), ("NIFTY", "2022-06-16"), ("BANKNIFTY", "2023-03-14"),
          ("NIFTY", "2025-04-08"), ("BANKNIFTY", "2026-11-26"))


def load(sym: str) -> dict:
    by = defaultdict(list)
    with open(DATA / f"{sym}.csv") as fh:
        for r in csv.DictReader(fh):
            ts = datetime.strptime(r["ts_ist"], "%Y-%m-%d %H:%M")
            by[ts.date()].append(lp.Bar(ts, float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"])))
    return by


def prepare(sym: str, trend: dict) -> list:
    """[(day, bars, levels, atr, trend)] for every session with a prior day."""
    by = load(sym)
    daily = lp.daily_bars([b for d in sorted(by) for b in by[d]])
    keep = {x.d for x in daily}
    out = []
    for d in sorted(keep):
        lv = lp.levels_for(d, daily)
        if not lv:
            continue
        out.append((d, by[d], lv, lp.atr(daily, d), (trend.get(sym, {}).get(d.isoformat()) or [None])[0]))
    return out


def run(prep: dict, cost: float = lp.COST_PCT, shift: dict | None = None) -> list:
    """[(sym, day, Result)]; shift: (sym, day) -> factor for the placebo."""
    out = []
    for sym, days in prep.items():
        for d, bars, lv, a, tr in days:
            levels = lp.shift_bands(lv, shift[(sym, d)]) if shift else lv
            out.append((sym, d, lp.session(bars, lp.clusters(levels), tr, a, cost)))
    return out


def tstat(xs: list) -> float:
    if len(xs) < 3:
        return float("nan")
    sd = statistics.stdev(xs)
    return statistics.mean(xs) / (sd / math.sqrt(len(xs))) if sd else float("nan")


def monthly(pairs: list) -> list:
    by = defaultdict(list)
    for d, v in pairs:
        by[(d.year, d.month)].append(v)
    return [statistics.mean(v) for v in by.values() if len(v) >= MIN_MONTH]


def trades(res: list) -> list:
    return [(s, d, r) for s, d, r in res if r.status == "trade"]


def mean(xs):
    return statistics.mean(xs) if xs else float("nan")


def check_report(prep: dict, res: list) -> list:
    out = ["# Intraday level plan: data check (counts only, no P&L)", ""]
    for sym, days in prep.items():
        tr = Counter(t for *_, t in days)
        out.append(f"{sym}: {len(days)} sessions {days[0][0]} .. {days[-1][0]}; trend {dict(tr)}; "
                   f"no ATR {sum(1 for x in days if not x[3])}")
    st = Counter((s, r.status) for s, _, r in res)
    out += ["", "Outcome per session (no P&L):"] + [f"- {s}: {k}: {v}" for (s, k), v in sorted(st.items())]
    sk = Counter(why.split(" ")[0] + " " + why.split(" ")[1] for _, _, r in res for _, why in r.skipped)
    out += ["", "Triggers turned down: " + ", ".join(f"{k} {v}" for k, v in sk.most_common())]
    bands = [len(lp.clusters(lv)) for days in prep.values() for _, _, lv, _, _ in days]
    out += [f"Clusters per session: median {statistics.median(bands)}, max {max(bands)}"]
    t = trades(res)
    yrs = Counter((s, d.year) for s, d, _ in t)
    out += ["", "Trades by index and year: " + ", ".join(f"{s} {y} {n}" for (s, y), n in sorted(yrs.items()))]
    return out


def worked(prep: dict) -> list:
    out = ["# Intraday level plan: worked days (mechanics, no averages)", ""]
    for sym, ds in WORKED:
        row = next((x for x in prep[sym] if x[0].isoformat() == ds), None)
        if row is None:
            out += [f"## {sym} {ds}: not a session in the data", ""]
            continue
        d, bars, lv, a, tr = row
        cl = lp.clusters(lv)
        r = lp.session(bars, cl, tr, a)
        op = [b for b in bars if b.ts.time() < lp.OR_END]
        out += [f"## {sym} {ds}", f"trend (D, bars before the day): {tr}; ATR {a:.1f}; opening range {min(b.l for b in op):.1f}-"
                f"{max(b.h for b in op):.1f}; 09:45 price {op[-1].c:.1f}",
                "levels: " + ", ".join(f"{n} {p:.1f}" for n, p in sorted(lv, key=lambda x: x[1])),
                "clusters: " + "; ".join(f"{c['lo']:.1f}-{c['hi']:.1f} ({'+'.join(c['members'])})" for c in cl),
                f"result: {r.status}" + (f", {r.side} band {r.band['lo']:.1f}-{r.band['hi']:.1f}, trigger {r.trigger_ts:%H:%M}, "
                                        f"entry {r.entry:.1f} at {r.entry_ts:%H:%M}, stop {r.stop:.1f}, target {r.target:.1f}, "
                                        f"exit {r.exit:.1f} at {r.exit_ts:%H:%M} ({r.reason})" if r.status == "trade" else "")]
        if r.skipped:
            out.append("turned down: " + "; ".join(f"{t:%H:%M} {w}" for t, w in r.skipped))
        out.append("")
    return out


def full_report(prep: dict) -> list:
    res = run(prep)
    t = trades(res)
    nr = [(d, r.net_r) for _, d, r in t]
    m = monthly(nr)
    by_sym = {s: [r.net_r for ss, _, r in t if ss == s] for s in SYMS}
    h1 = [v for d, v in nr if d < HALF]
    h2 = [v for d, v in nr if d >= HALF]
    t2 = trades(run(prep, cost=2 * lp.COST_PCT))
    mean2 = mean([r.net_r for *_, r in t2])
    rng = random.Random(SEED)
    keys = [(s, d) for s, days in prep.items() for d, *_ in days]
    pl = []
    for i in range(N_PLACEBO):
        sh = {k: 1 + rng.uniform(-SHIFT, SHIFT) for k in keys}
        pl.append(mean([r.net_r for *_, r in trades(run(prep, shift=sh))]))
        if i % 20 == 0:
            print(f"placebo {i}/{N_PLACEBO}", file=sys.stderr, flush=True)
    pl.sort()
    p95 = pl[int(0.95 * len(pl)) - 1]
    real = mean([v for _, v in nr])
    checks = {"1 mean net R > 0, t >= 2.5 (monthly, pooled)": real > 0 and tstat(m) >= T_PASS,
              "2 NIFTY > 0 and BANKNIFTY > 0": all(mean(v) > 0 for v in by_sym.values()),
              "3 both halves > 0": mean(h1) > 0 and mean(h2) > 0,
              "4 > 0 at 2x costs": mean2 > 0,
              "5 above the level placebo's 95th percentile": real > p95}
    out = ["# Intraday level plan: full run", "",
           f"trades {len(t)} ({', '.join(f'{s} {len(v)}' for s, v in by_sym.items())}); mean net R {real:+.3f} "
           f"(t {tstat(m):.2f} on {len(m)} months); NIFTY {mean(by_sym['NIFTY']):+.3f}, BANKNIFTY {mean(by_sym['BANKNIFTY']):+.3f}; "
           f"halves {mean(h1):+.3f} / {mean(h2):+.3f}; at 2x costs {mean2:+.3f}",
           f"placebo ({N_PLACEBO} seeds, levels x U(1-{SHIFT}, 1+{SHIFT})): median {pl[len(pl) // 2]:+.3f}, 95th pct {p95:+.3f}", ""]
    out += [f"- {k}: {'holds' if ok else 'FAILS'}" for k, ok in checks.items()]
    out += ["", f"**VERDICT: {'PASS' if all(checks.values()) else 'FAIL'}**", "",
            "| Index | Year | Trades | Net R | Win rate | Mean win | Mean loss | Gross R |", "|---|---|---|---|---|---|---|---|"]
    for s in SYMS:
        yrs = defaultdict(list)
        for ss, d, r in t:
            if ss == s:
                yrs[d.year].append(r)
        for y, rs in sorted(yrs.items()):
            w = [r.net_r for r in rs if r.net_r > 0]
            lo = [r.net_r for r in rs if r.net_r <= 0]
            out.append(f"| {s} | {y} | {len(rs)} | {mean([r.net_r for r in rs]):+.3f} | {len(w) / len(rs):.0%} | "
                       f"{mean(w):+.2f} | {mean(lo):+.2f} | {mean([r.gross_r for r in rs]):+.3f} |")
    out += ["", "Exits: " + ", ".join(f"{k} {v}" for k, v in Counter(r.reason for *_, r in t).most_common()),
            "Sessions: " + ", ".join(f"{k} {v}" for k, v in Counter(r.status for *_, r in res).most_common()),
            f"Mean minutes in trade: {mean([(r.exit_ts - r.entry_ts).total_seconds() / 60 for *_, r in t]):.0f}"]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--worked", action="store_true")
    a = ap.parse_args(argv)
    trend = json.loads(TREND.read_text()) if TREND.exists() else {}
    prep = {s: prepare(s, trend) for s in SYMS}
    if a.worked:
        out = worked(prep)
    elif a.check:
        out = check_report(prep, run(prep))
    else:
        out = full_report(prep)
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
