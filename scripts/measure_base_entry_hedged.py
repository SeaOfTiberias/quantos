#!/usr/bin/env python3
"""
Base entry and turnaround hedged with a NIFTY short (pre-registration
docs/BASE_ENTRY_HEDGED_PREREG_2026-12-01.md, committed 20728e5 before any hedged number).

The trades are scripts/measure_base_entry.py's, unchanged (same scan, seed, costs). Each long gets
a short NIFTY future of beta x its notional at the stock's entry; hedged net R = stock net R minus
the hedge's index move and costs in R.

    python scripts/measure_base_entry_hedged.py --check   # hedge coverage and betas only, no P&L
    python scripts/measure_base_entry_hedged.py           # the single full run
"""

from __future__ import annotations

import argparse
import math
import statistics
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import measure_base_entry as mb  # noqa: E402

BETA_N, BETA_MIN = 252, 200
BETA_LO, BETA_HI = 0.25, 2.5
SIDE_BP, STT_SELL = 0.0001, 0.0005
CARRY = 0.065 - 0.013                      # reported only: risk-free minus NIFTY dividend yield
RECENT = date(2024, 1, 1)
T_PASS = 2.5
INDEX_CSV = Path.home() / ".quantos" / "index_bars" / "NIFTY.csv"
ARMS = (("H5", "arm1", "Arm 1 (VCP base) hedged"), ("H6", "arm1b", "Arm 1b (base + confluence) hedged"),
        ("H7", "arm2", "Arm 2 (turnaround) hedged"))


# ---------------------------------------------------------------- pure pieces

def beta(stock_c: list, index_c: list) -> tuple[float, int]:
    """OLS slope of the stock's close-to-close returns on the index's over paired closes (already
    aligned by date, oldest first). Fewer than BETA_MIN returns -> 1.0. Clipped to [0.25, 2.5]."""
    s, i = np.asarray(stock_c, float), np.asarray(index_c, float)
    if len(s) < 2:
        return 1.0, 0
    rs, ri = s[1:] / s[:-1] - 1, i[1:] / i[:-1] - 1
    n = len(rs)
    if n < BETA_MIN or np.var(ri) == 0:
        return 1.0, n
    b = float(np.cov(rs, ri, ddof=1)[0, 1] / np.var(ri, ddof=1))
    return min(max(b, BETA_LO), BETA_HI), n


def rolls(entry: date, exit_: date) -> int:
    """Month ends strictly between the entry day and the exit day."""
    return max(0, (exit_.year * 12 + exit_.month) - (entry.year * 12 + entry.month))


def hedge_cost(n_rolls: int) -> float:
    """Cost per unit of hedge notional: 1 bp a side, futures STT on every sell."""
    return (2 + 2 * n_rolls) * SIDE_BP + (1 + n_rolls) * STT_SELL


def index_exit(reason: str, o: float, c: float) -> float:
    """NIFTY price at which the short is covered: the open on a gap stop, the close at the time
    limit or data end, and the worse (higher) of open and close on an intraday stop/trail."""
    if reason == "stop (gap)":
        return o
    if reason in ("time", "data end"):
        return c
    return max(o, c)


def hedged_r(net_r: float, entry: float, risk: float, b: float, i_in: float, i_out: float,
             cost: float, carry: float = 0.0) -> float:
    """Stock net R minus the short-hedge result in R (index rise hurts, carry helps)."""
    hedge_ret = -(i_out / i_in - 1) - cost + carry
    return net_r + b * entry * hedge_ret / risk


# ---------------------------------------------------------------- data

@dataclass
class Index:
    d: dict          # date -> (o, c)

    @classmethod
    def load(cls, path: Path = INDEX_CSV) -> "Index":
        df = pd.read_csv(path)
        return cls({pd.Timestamp(r.date).date(): (float(r.o), float(r.c)) for r in df.itertuples()})


@dataclass
class H:
    tr: object
    beta: float
    n_beta: int
    r: float         # hedged net R (scored)
    r_b1: float      # beta = 1 (reported)
    r_carry: float   # carry credited (reported)
    cost: float
    i_move: float


def hedge_trade(tr, bars, ix: Index) -> tuple[Optional[H], str]:
    if tr.entry_date not in ix.d:
        return None, "no NIFTY bar on the entry day"
    if tr.exit_date not in ix.d:
        return None, "no NIFTY bar on the exit day"
    lo = max(0, tr.t - BETA_N)
    pairs = [(bars.c[j], ix.d[bars.d[j]][1]) for j in range(lo, tr.t + 1) if bars.d[j] in ix.d]
    b, n = beta([p[0] for p in pairs], [p[1] for p in pairs])
    i_in = ix.d[tr.entry_date][0]
    o, c = ix.d[tr.exit_date]
    i_out = index_exit(tr.reason, o, c)
    cost = hedge_cost(rolls(tr.entry_date, tr.exit_date))
    carry = CARRY * (tr.exit_date - tr.entry_date).days / 365.0
    return H(tr, b, n, hedged_r(tr.net_r, tr.entry, tr.risk, b, i_in, i_out, cost),
             hedged_r(tr.net_r, tr.entry, tr.risk, 1.0, i_in, i_out, cost),
             hedged_r(tr.net_r, tr.entry, tr.risk, b, i_in, i_out, cost, carry),
             cost, i_out / i_in - 1), ""


def hedge_all(trades: list, get, ix: Index) -> tuple[list, Counter]:
    by = defaultdict(list)
    for tr in trades:
        by[tr.sym].append(tr)
    out, why = [], Counter()
    for sym, ts in by.items():
        bars = get(sym)
        for tr in ts:
            h, w = hedge_trade(tr, bars, ix)
            if h:
                out.append(h)
            else:
                why[w] += 1
    return out, why


# ---------------------------------------------------------------- verdict and report

def claim(hs: list, attr: str = "r") -> dict:
    xs = [(h.tr.entry_date, getattr(h, attr)) for h in hs]
    mm = mb.monthly_dated(xs)
    m = [v for _, v in mm]
    h1 = [v for d, v in xs if d < mb.HALF_SPLIT]
    h2 = [v for d, v in xs if d >= mb.HALF_SPLIT]
    rec = [v for d, v in xs if d >= RECENT]
    lo, hi = mb.boot_ci(m) if len(m) >= 3 else (math.nan, math.nan)
    mean = statistics.mean(v for _, v in xs) if xs else math.nan
    out = dict(n=len(xs), mean=mean, t=mb.tstat(m), months=len(m),
               h1=statistics.mean(h1) if h1 else math.nan, h2=statistics.mean(h2) if h2 else math.nan,
               recent=statistics.mean(rec) if rec else math.nan, n_recent=len(rec), ci=(lo, hi))
    out["checks"] = {"mean > 0, monthly t >= 2.5": mean > 0 and out["t"] >= T_PASS,
                     "> 0 in both halves": out["h1"] > 0 and out["h2"] > 0,
                     "> 0 from 2024": out["recent"] > 0,
                     "bootstrap 95% CI > 0": lo > 0}
    out["holds"] = all(out["checks"].values())
    return out


def check_report(r: dict, hedged: dict, why: dict) -> list:
    out = ["## Hedge check (coverage and betas only, no P&L)", ""]
    for _, arm, name in ARMS:
        hs = hedged[arm]
        bs = [h.beta for h in hs]
        out += [f"- {name}: {len(r[arm])} trades, hedged {len(hs)}; dropped {dict(why[arm])}; "
                f"beta median {statistics.median(bs):.2f}, 10th-90th {np.percentile(bs, 10):.2f}-{np.percentile(bs, 90):.2f}; "
                f"beta=1 fallback {sum(h.n_beta < BETA_MIN for h in hs)}; clipped {sum(h.beta in (BETA_LO, BETA_HI) for h in hs)}; "
                f"mean hedge cost {statistics.mean(h.cost for h in hs) * 1e4:.1f} bp"]
    return out


def full_report(r: dict, hedged: dict, late: list) -> list:
    out = ["## Verdict", "", "| Claim | Trades | Mean hedged net R | t (monthly) | Halves | 2024+ | Bootstrap 95% | Holds |",
           "|---|---|---|---|---|---|---|---|"]
    vs = {}
    for cid, arm, name in ARMS:
        v = vs[cid] = claim(hedged[arm])
        out.append(f"| {cid} {name} | {v['n']} | {v['mean']:+.3f} | {v['t']:.2f} | {v['h1']:+.3f} / {v['h2']:+.3f} | "
                   f"{v['recent']:+.3f} ({v['n_recent']}) | [{v['ci'][0]:+.3f}, {v['ci'][1]:+.3f}] | {'yes' if v['holds'] else 'no'} |")
    out += ["", "Checks: " + "; ".join(f"{c}: " + ", ".join(f"{k} {'ok' if ok else 'FAIL'}" for k, ok in vs[c]['checks'].items()) for c in vs), "",
            "## Reported, not scored", "", "| Arm | Unhedged net R | Hedged (beta) | Beta = 1 | Carry credited | t carry |", "|---|---|---|---|---|---|"]
    for cid, arm, name in ARMS:
        hs = hedged[arm]
        vb, vc = claim(hs, "r_b1"), claim(hs, "r_carry")
        out.append(f"| {name} | {statistics.mean(h.tr.net_r for h in hs):+.3f} | {vs[cid]['mean']:+.3f} | {vb['mean']:+.3f} (t {vb['t']:.2f}) | "
                   f"{vc['mean']:+.3f} | {vc['t']:.2f} |")
    for cid, arm, name in ARMS:
        hs = hedged[arm]
        yrs = defaultdict(list)
        for h in hs:
            yrs[h.tr.entry_date.year].append(h)
        out += ["", f"### {name} by year", "", "| Year | Trades | Unhedged R | Hedged R | Mean beta | NIFTY move | Hedge cost bp |",
                "|---|---|---|---|---|---|---|"]
        for y in sorted(yrs):
            g = yrs[y]
            out.append(f"| {y} | {len(g)} | {statistics.mean(h.tr.net_r for h in g):+.3f} | {statistics.mean(h.r for h in g):+.3f} | "
                       f"{statistics.mean(h.beta for h in g):.2f} | {statistics.mean(h.i_move for h in g):+.2%} | "
                       f"{statistics.mean(h.cost for h in g) * 1e4:.1f} |")
    if late:
        lm = mb.monthly_dated([(h.tr.entry_date, h.r) for h in late])
        out += ["", f"Arm 1b late-entry placebo hedged ({mb.LATE} sessions later): {len(late)} trades, hedged net R "
                f"{statistics.mean(h.r for h in late):+.3f}, t {mb.tstat([v for _, v in lm]):.2f} "
                f"(on time, hedged: {vs['H6']['mean']:+.3f})."]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--store", type=Path, default=Path("data_cache/l1_store"))
    a = ap.parse_args(argv)
    store, get = mb.load_store(a.store)
    from scripts.backtest_darvas_box_width import STRESSED_COST_MODEL
    member = mb.universe_lookup()
    syms = sorted(x for x in store.symbols() if member.names(x) & member.ever)
    r = mb.scan(syms, get, member, STRESSED_COST_MODEL, want_trades=True)
    ix = Index.load()
    hedged, why = {}, {}
    for _, arm, _ in ARMS:
        hedged[arm], why[arm] = hedge_all(r[arm], get, ix)
    out = check_report(r, hedged, why)
    if not a.check:
        late, _ = hedge_all(list(r["late1b"].values()), get, ix)
        out += [""] + full_report(r, hedged, late)
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
