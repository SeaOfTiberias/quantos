#!/usr/bin/env python3
"""
Momentum tuning round 3 (grid committed 9c2e5e7 in docs/MOMENTUM_TUNING_2026-12-02.md before this code).
Ranking signals {v1, residual, 52w high, v1+52w, residual+52w} x overlay {none, trend half}, with round 2's
realism (next-session open fill, upper-circuit skip).

    python scripts/momentum_round3.py     # writes research/momentum/round3_results_<date>.md
"""
from __future__ import annotations

import pickle
import sys
from datetime import date
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import conditions_grid_long as g  # noqa: E402
import momentum_round2 as r2  # noqa: E402
import momentum_tuning as mt  # noqa: E402
from measure_e4_book import deflated_sharpe  # noqa: E402

HI_PANEL = Path.home() / ".quantos" / "research_tuning" / "momentum_panel_52w.pkl"
N, UNI, SIDE = 30, 500, 0.00225
N_TRIALS = 162
SIGNALS = ("v1", "residual", "52w high", "v1 + 52w", "residual + 52w")
GRID = list(product(SIGNALS, ("none", "trend half")))
RES_WIN, RES_MIN = 36, 24


def build_52w_panel() -> pd.DataFrame:
    """Per symbol and month: month-end close / highest daily close of the last 252 sessions (same segment)."""
    stocks, _, _ = g.load_stocks()
    cols = {}
    for key, s in stocks.items():
        idx = pd.DatetimeIndex(s.d)
        c = pd.Series(s.c)
        hi = c.rolling(252, min_periods=200).max().to_numpy()
        last = pd.Series(np.arange(len(s.d)), index=idx).groupby(idx.to_period("M")).last()
        v = pd.Series(s.c[last.values] / hi[last.values], index=last.index)
        full = pd.period_range(v.index.min(), v.index.max(), freq="M")
        cols.setdefault(s.sym, []).append(v.reindex(full))
    return pd.DataFrame({k: pd.concat(v).groupby(level=0).last() for k, v in cols.items()})


def residual_scores(R: pd.DataFrame, f: pd.Series) -> pd.DataFrame:
    """Score used in month m: OLS of each stock's monthly return on NIFTY's over months m-36..m-1 (>= 24),
    residuals for months m-12..m-2 summed and divided by their standard deviation."""
    f = f.reindex(R.index)
    out = pd.DataFrame(np.nan, index=R.index, columns=R.columns)
    Rv = R.to_numpy(float)
    fv = f.to_numpy(float)
    for i in range(RES_WIN, len(R.index)):
        win = slice(i - RES_WIN, i)                     # months m-36 .. m-1 for m = index i
        y = Rv[win]
        x = fv[win]
        okx = ~np.isnan(x)
        ok = ~np.isnan(y) & okx[:, None]
        n = ok.sum(0)
        good = n >= RES_MIN
        if not good.any():
            continue
        X = np.where(ok, x[:, None], np.nan)
        Y = np.where(ok, y, np.nan)
        mx, my = np.nanmean(X, 0), np.nanmean(Y, 0)
        cov = np.nansum((X - mx) * (Y - my), 0)
        var = np.nansum((X - mx) ** 2, 0)
        beta = np.where(var > 0, cov / np.where(var > 0, var, 1), np.nan)
        alpha = my - beta * mx
        e = Y - alpha - beta * X                         # NaN where missing
        last11 = e[-12:-1]                               # months m-12 .. m-2
        k = (~np.isnan(last11)).sum(0)
        sd = np.nanstd(last11, 0, ddof=1)
        sc = np.where(good & (k >= 9) & (sd > 0), np.nansum(last11, 0) / np.where(sd > 0, sd, 1), np.nan)
        out.iloc[i] = sc
    return out


def z(x: pd.Series) -> pd.Series:
    x = x.replace([np.inf, -np.inf], np.nan).dropna()
    return (x - x.mean()) / x.std() if len(x) > 2 and x.std() > 0 else x * np.nan


def score(sig, m, uni, S, vprev, RES, HI):
    v1 = mt.row(S["12-1"], m, uni) / mt.row(vprev, m, uni)
    if sig == "v1":
        return v1
    res = mt.row(RES, m, uni)
    hi = mt.row(HI, m - 1, uni)                       # known at the end of m-1
    if sig == "residual":
        return res
    if sig == "52w high":
        return hi
    a, b = (z(v1), z(hi)) if sig == "v1 + 52w" else (z(res), z(hi))
    both = pd.concat([a, b], axis=1).dropna()        # need both parts
    return both.mean(axis=1)


def run(cfg, P, S, vprev, RES, HI, ranks, T):
    sig, crash = cfg
    months = sorted(m for m in ranks if mt.IS[0] <= m <= mt.CHK[1])
    held, rows, e_prev = [], [], 1.0
    for m in months:
        uni = ranks[m][:UNI]
        sc = score(sig, m, uni, S, vprev, RES, HI).replace([np.inf, -np.inf], np.nan).dropna()
        sc = sc.sort_values(ascending=False)
        new = []
        for s in sc.index:
            if len(new) >= N:
                break
            if s not in held and r2.locked_up(P, m, s):
                continue
            new.append(s)
        r = r2.hold_return(P, m, new).mean() if new else 0.0
        n_chg = len(set(new) ^ set(held))
        r_net_full = r - n_chg / max(len(new), 1) * SIDE
        e = (0.5 if T.at[m - 1, "nifty_vs_sma10"] < 0 else 1.0) if crash == "trend half" else 1.0
        cash = T.at[m - 1, "in10y"] / 1200 if pd.notna(T.at[m - 1, "in10y"]) else 0.0
        net = e * r_net_full + (1 - e) * cash - SIDE * abs(e - e_prev)
        rows.append((m, net, e, len(new)))
        held, e_prev = new, e
    return pd.DataFrame(rows, columns=["m", "net", "e", "n"]).set_index("m")


def label(cfg):
    return f"{cfg[0]} / {cfg[1]}"


def main() -> int:
    P = pickle.loads(r2.PANEL2.read_bytes())
    C, R, VOL, ranks = pickle.loads(mt.PANEL.read_bytes())
    S, vprev = mt.scores(R, VOL)
    T = g.load_table()
    if HI_PANEL.exists():
        HI = pickle.loads(HI_PANEL.read_bytes())
    else:
        HI = build_52w_panel()
        HI_PANEL.write_bytes(pickle.dumps(HI))
    nifty_r = T["nifty"].pct_change()
    RES = residual_scores(R, nifty_r)
    res = {cfg: run(cfg, P, S, vprev, RES, HI, ranks, T) for cfg in GRID}

    out = [f"# Momentum round 3: results ({date.today()}) - TUNED", "",
           "Grid 9c2e5e7, committed before this code. Fixed: top 500, 30 names, monthly, next open + circuit skip.",
           "2019-26 was read in rounds 1-2: it can veto a pick, not choose one. Forward paper is the real test.", "",
           "| Configuration | In-sample 2011-18 | 2019-26 (read before) | Months with < 30 names |", "|---|---|---|---|"]
    tab = []
    for cfg, df in res.items():
        a, b = mt.stats(df.loc[mt.IS[0]:mt.IS[1], "net"]), mt.stats(df.loc[mt.CHK[0]:mt.CHK[1], "net"])
        tab.append((cfg, a, b))
        out.append(f"| {label(cfg)} | {mt.fmt(a)} | {mt.fmt(b)} | {(df.n < N).sum()} |")
    tab.sort(key=lambda x: -x[1]["sharpe"])
    best, a_b, c_b = tab[0]
    base = ("v1", best[1])
    a_v, c_v = (mt.stats(res[base].loc[p[0]:p[1], "net"]) for p in (mt.IS, mt.CHK))
    ins = res[best].loc[mt.IS[0]:mt.IS[1], "net"]
    dsr = deflated_sharpe(list(ins.values), N_TRIALS)
    crit = {"(a) in-sample Sharpe >= v1 + 0.05": a_b["sharpe"] >= a_v["sharpe"] + 0.05,
            "(b) in-sample worst fall no deeper than v1": a_b["mdd"] >= a_v["mdd"],
            "(c) 2019-26 Sharpe >= v1 - 0.10 (veto)": c_b["sharpe"] >= c_v["sharpe"] - 0.10}
    passed = all(crit.values())
    out += ["", f"## Pick: {label(best)} (baseline: {label(base)})", "",
            f"- In-sample: {mt.fmt(a_b)}; DSR (N = {N_TRIALS}) {dsr['dsr']:.3f}",
            f"- v1 same overlay, in-sample: {mt.fmt(a_v)}",
            f"- 2019-26: pick {mt.fmt(c_b)}; v1 {mt.fmt(c_v)}"]
    out += [f"- {k}: **{'yes' if v else 'NO'}**" for k, v in crit.items()]
    out += ["", f"**Verdict: {'PASS -> third paper book (momentum_v2 candidate)' if passed else 'FAIL -> v1 and trend half stay'}**", ""]
    yr = pd.DataFrame({"pick": res[best].net, "v1": res[base].net})
    yy = yr.groupby(yr.index.year).apply(lambda x: (1 + x).prod() - 1)
    out += ["| Year | Pick | v1 (same overlay) |", "|---|---|---|"]
    out += [f"| {y} | {r.pick:+.1%} | {r.v1:+.1%} |" for y, r in yy.iterrows()]
    p = mt.OUT / f"round3_results_{date.today()}.md"
    p.write_text("\n".join(out) + "\n", encoding="utf-8")
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
