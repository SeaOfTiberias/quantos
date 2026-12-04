#!/usr/bin/env python3
"""
Momentum tuning round (grid committed 3040637 in docs/MOMENTUM_TUNING_2026-12-02.md before this code).

    python scripts/momentum_tuning.py     # writes research/momentum/tuning_results_<date>.md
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
import conditions_grid_long as g  # noqa: E402  (load_stocks, Stock, MED_N)
from measure_e4_book import deflated_sharpe  # noqa: E402

OUT = Path("research/momentum")
PANEL = Path.home() / ".quantos" / "research_tuning" / "momentum_panel.pkl"
SIDE = 0.00225
IS = (pd.Period("2011-02", "M"), pd.Period("2018-12", "M"))
CHK = (pd.Period("2019-01", "M"), pd.Period("2026-10", "M"))
H2H = (pd.Period("2020-11", "M"), pd.Period("2026-10", "M"))
N_TRIALS = 144
GRID = list(product((200, 500), ("12-1", "6-1", "blend"), (False, True), (10, 20, 30), (False, True), ("monthly", "quarterly")))
M30 = [12018.25, 12700.75, 13654.7, 13206.2, 14255.15, 14935.1, 16351.85, 17124.4, 17842.65, 18737.051, 19420.551, 19793.4,
       20399.301, 19942.699, 20774.699, 19897.25, 19335.199, 20314.699, 19443.35, 17969.65, 16361.5, 17906.9, 19405.551,
       19130.551, 20019.85, 20264.301, 19444.949, 18610.65, 17890.949, 18257.051, 19315.75, 20459.9, 21312.9, 22275.85,
       22211.65, 23231.25, 22381.699, 25061.65, 27352.699, 29048.5, 29990.801, 30781.15, 32577.949, 34162.801, 35298.949,
       37012.75, 37102.648, 37588.9, 34516.1, 34248.85, 32825, 29528.55, 26676.7, 28166.9, 29270.6, 30506.1, 31901.15,
       30226.65, 29637.3, 29844.65, 31443.35, 32145.85, 31147.55, 30327.15, 31360.95, 27071.65, 30157.9, 30460.8, 30912.9,
       30600.95, 31351.75, 29518.95, 28565.45, 30847.3, 30357.65]   # TradingView NSE:NIFTY200MOMENTM30 monthly closes from 2020-10


def build_panel(actions: dict | None = None):
    """Month-end close, monthly return (within a segment), 252-day vol, and the ordered liquidity ranks."""
    stocks, V, E = g.load_stocks(actions)
    close, ret, vol = {}, {}, {}
    for key, s in stocks.items():
        idx = pd.DatetimeIndex(s.d)
        per = idx.to_period("M")
        last = pd.Series(np.arange(len(s.d)), index=idx).groupby(per).last()
        c = pd.Series(s.c[last.values], index=last.index)
        lr = np.diff(np.log(s.c), prepend=np.nan)
        v = pd.Series(lr).rolling(252, min_periods=200).std().to_numpy() * np.sqrt(252)
        vv = pd.Series(v[last.values], index=last.index)
        full = pd.period_range(c.index.min(), c.index.max(), freq="M")
        c = c.reindex(full)
        vv = vv.reindex(full)
        r = c / c.shift(1) - 1                                       # NaN across a month with no trading
        for d_, src in ((close, c), (ret, r), (vol, vv)):
            d_.setdefault(s.sym, []).append(src)
    C = pd.DataFrame({k: pd.concat(v).groupby(level=0).last() for k, v in close.items()})
    # 12-1 / 6-1 need the same segment: compute per segment via returns chain
    R = pd.DataFrame({k: pd.concat(v).groupby(level=0).last() for k, v in ret.items()})
    VOL = pd.DataFrame({k: pd.concat(v).groupby(level=0).last() for k, v in vol.items()})
    days = V.index
    me = pd.Series(days, index=days).groupby(days.to_period("M")).last()
    ranks = {}
    for m, d in me.items():
        k = days.get_loc(d)
        if k < g.MED_N:
            continue
        win = V.iloc[k - g.MED_N + 1:k + 1]
        ok = (win.notna().sum() >= g.MED_N) & E.iloc[k].fillna(False).astype(bool)
        ranks[m + 1] = list(win.loc[:, ok].median().sort_values(ascending=False).index[:500])
    return C, R, VOL, ranks


def scores(R: pd.DataFrame, VOL: pd.DataFrame):
    """Score known at the end of month m-1, indexed by m (the month it is used for)."""
    lr = np.log1p(R)
    s12 = lr.shift(1).rolling(11, min_periods=11).sum()      # months m-12 .. m-2  = 12-1
    s6 = lr.shift(1).rolling(5, min_periods=5).sum()         # months m-6 .. m-2   = 6-1
    out = {}
    for name, raw in (("12-1", s12), ("6-1", s6)):
        out[name] = raw.shift(1)                             # ranks for month m use data to end of m-1
    out["blend"] = None
    vprev = VOL.shift(1)
    return out, vprev


def zrow(x: pd.Series) -> pd.Series:
    return (x - x.mean()) / x.std()


def row(df: pd.DataFrame, m, cols) -> pd.Series:
    return df.reindex(index=[m], columns=cols).iloc[0]


def run(cfg, C, R, S, vprev, ranks):
    uni_n, score, vadj, N, buffer, reb = cfg
    months = sorted(m for m in ranks if IS[0] <= m <= CHK[1])
    held, rows = [], []
    for m in months:
        uni = ranks[m][:uni_n]
        if score == "blend":
            sc = (zrow(row(S["12-1"], m, uni)) + zrow(row(S["6-1"], m, uni))) / 2
        else:
            sc = row(S[score], m, uni)
        if vadj:
            sc = sc / row(vprev, m, uni)
        sc = sc.replace([np.inf, -np.inf], np.nan).dropna().sort_values(ascending=False)
        is_reb = reb == "monthly" or m.month in (1, 4, 7, 10) or not held
        if is_reb:
            rank = {s: i for i, s in enumerate(sc.index)}
            keep = [s for s in held if rank.get(s, 10 ** 9) < 2 * N] if buffer else []
            new = keep + [s for s in sc.index if s not in keep][: N - len(keep)]
        else:
            prev_c = row(C, m - 1, held)
            new = [s for s in held if pd.notna(prev_c[s])]
        n_in, n_out = len(set(new) - set(held)), len(set(held) - set(new))
        r = row(R, m, new).fillna(0.0).mean() if new else 0.0
        cost = (n_in + n_out) / max(len(new), 1) * SIDE
        rows.append((m, r - cost, r, n_in + n_out))
        held = new
    return pd.DataFrame(rows, columns=["m", "net", "gross", "chg"]).set_index("m")


def stats(x: pd.Series) -> dict:
    eq = (1 + x).cumprod()
    yrs = len(x) / 12
    return dict(cagr=eq.iloc[-1] ** (1 / yrs) - 1, vol=x.std() * np.sqrt(12),
                sharpe=x.mean() / x.std() * np.sqrt(12) if x.std() > 0 else np.nan, mdd=(eq / eq.cummax() - 1).min())


def fmt(d):
    return f"CAGR {d['cagr']:+.1%}, vol {d['vol']:.1%}, Sharpe {d['sharpe']:.2f}, max DD {d['mdd']:.1%}"


def label(cfg):
    u, s, v, n, b, r = cfg
    return f"top{u} / {s}{' vol-adj' if v else ''} / N{n} / {'buffer' if b else 'no buffer'} / {r}"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    if PANEL.exists():
        C, R, VOL, ranks = pickle.loads(PANEL.read_bytes())
    else:
        C, R, VOL, ranks = build_panel()
        PANEL.write_bytes(pickle.dumps((C, R, VOL, ranks)))
    S, vprev = scores(R, VOL)
    res = {}
    for cfg in GRID:
        df = run(cfg, C, R, S, vprev, ranks)
        res[cfg] = df
    m30 = pd.Series(M30, index=pd.period_range("2020-10", periods=len(M30), freq="M")).pct_change().dropna()
    T = g.load_table()
    nifty = T["nifty"].pct_change()
    tab = []
    for cfg, df in res.items():
        ins = df.loc[IS[0]:IS[1], "net"]
        tab.append(dict(cfg=cfg, **{f"is_{k}": v for k, v in stats(ins).items()}, turnover=df.loc[IS[0]:IS[1], "chg"].mean()))
    tab = pd.DataFrame(tab).sort_values("is_sharpe", ascending=False).reset_index(drop=True)
    best = tab.cfg.iloc[0]
    best200 = tab[tab.cfg.apply(lambda c: c[0] == 200)].cfg.iloc[0]
    base = (500, "12-1", False, 20, False, "monthly")
    out = [f"# Momentum tuning round: results ({date.today()}) - TUNED", "",
           "Grid committed 3040637 before this code. 144 configurations; picked on 2011-02..2018-12 net Sharpe; "
           "net of 0.225% per name entering and leaving; month-end close to close.", ""]
    for name, cfg in (("Pick (best in-sample Sharpe)", best), ("Best top-200 (like-for-like with the index)", best200),
                      ("Baseline (top500 / 12-1 / N20 / monthly)", base)):
        df = res[cfg]
        ins, chk, h2h = df.loc[IS[0]:IS[1], "net"], df.loc[CHK[0]:CHK[1], "net"], df.loc[H2H[0]:H2H[1], "net"]
        dsr = deflated_sharpe(list(ins.values), N_TRIALS)
        mm = m30.loc[H2H[0]:H2H[1]]
        nn = nifty.loc[H2H[0]:H2H[1]]
        diff = h2h - mm
        out += [f"## {name}: {label(cfg)}", "",
                f"- In-sample 2011-02..2018-12: {fmt(stats(ins))}; avg names changed per month {df.loc[IS[0]:IS[1], 'chg'].mean():.1f}",
                f"- Deflated Sharpe (N = {N_TRIALS}): {dsr.get('dsr', float('nan')):.3f}",
                f"- Check 2019-01..2026-10: {fmt(stats(chk))}",
                f"- Head to head 2020-11..2026-10: ours {fmt(stats(h2h))}",
                f"  - Momentum 30 index: {fmt(stats(mm))}",
                f"  - NIFTY: {fmt(stats(nn))}",
                f"  - ours minus index: {diff.mean():+.2%} a month (t {diff.mean() / (diff.std() / np.sqrt(len(diff))):+.2f}), "
                f"ahead in {(diff > 0).mean():.0%} of months", ""]
        yr = pd.DataFrame({"ours": df.loc[CHK[0]:CHK[1], "net"], "m30": m30, "nifty": nifty}).loc[CHK[0]:CHK[1]]
        yy = yr.groupby(yr.index.year).apply(lambda x: (1 + x).prod() - 1)
        out += ["| Year | Ours | Momentum 30 | NIFTY |", "|---|---|---|---|"]
        out += [f"| {y} | {r.ours:+.1%} | {'-' if pd.isna(r.m30) or y < 2021 else f'{r.m30:+.1%}'} | {r.nifty:+.1%} |" for y, r in yy.iterrows()]
        out.append("")
    out += ["## Whole grid, in-sample net Sharpe (top 25)", "", "| # | Configuration | Sharpe | CAGR | Max DD | Names changed/mo |", "|---|---|---|---|---|---|"]
    out += [f"| {i + 1} | {label(r.cfg)} | {r.is_sharpe:.2f} | {r.is_cagr:+.1%} | {r.is_mdd:.1%} | {r.turnover:.1f} |" for i, r in tab.head(25).iterrows()]
    # marginal effect of each knob (mean in-sample Sharpe)
    out += ["", "## What each knob does (mean in-sample Sharpe across the rest of the grid)", ""]
    names = ["universe", "score", "vol-adjusted", "holdings", "buffer", "rebalance"]
    for k, nm in enumerate(names):
        grp = tab.groupby(tab.cfg.apply(lambda c: c[k])).is_sharpe.mean()
        out.append(f"- {nm}: " + ", ".join(f"{a} {b:.2f}" for a, b in grp.items()))
    p = OUT / f"tuning_results_{date.today()}.md"
    p.write_text("\n".join(out) + "\n", encoding="utf-8")
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
