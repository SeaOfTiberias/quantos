#!/usr/bin/env python3
"""
Momentum tuning round 2 (grid committed 9fd5d4b in docs/MOMENTUM_TUNING_2026-12-02.md before this code).
Next-day open fills + upper-circuit skip on every configuration; crash protection x rank buffer.

    python scripts/momentum_round2.py     # writes research/momentum/round2_results_<date>.md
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
import momentum_tuning as mt  # noqa: E402
from measure_e4_book import deflated_sharpe  # noqa: E402

PANEL2 = Path.home() / ".quantos" / "research_tuning" / "momentum_panel_open.pkl"
N, UNI, SIDE = 30, 500, 0.00225
N_TRIALS = 152
GRID = list(product(("none", "trend half", "vol target", "bear half"), (False, True)))


def build_open_panel(actions: dict | None = None):
    """Per symbol and month: first-session open (O1), its high (H1), the prior session's close (PC1),
    and the last close (CL) for stocks that stop trading."""
    stocks, _, _ = g.load_stocks(actions)
    cols = {"O1": {}, "H1": {}, "PC1": {}, "CL": {}}
    for key, s in stocks.items():
        idx = pd.DatetimeIndex(s.d)
        per = idx.to_period("M")
        pos = pd.Series(np.arange(len(s.d)), index=idx)
        first = pos.groupby(per).first()
        last = pos.groupby(per).last()
        f = first.values
        pc = np.where(f > 0, s.c[np.clip(f - 1, 0, None)], np.nan)
        full = pd.period_range(first.index.min(), first.index.max(), freq="M")
        for name, vals, ix in (("O1", s.o[f], first.index), ("H1", s.h[f], first.index), ("PC1", pc, first.index),
                               ("CL", s.c[last.values], last.index)):
            cols[name].setdefault(s.sym, []).append(pd.Series(vals, index=ix).reindex(full))
    return {k: pd.DataFrame({sym: pd.concat(v).groupby(level=0).last() for sym, v in d.items()}) for k, d in cols.items()}


def hold_return(P, m, syms) -> pd.Series:
    """Open of m's first session to open of m+1's first session; a stock with no m+1 open earns to its last close."""
    o0 = mt.row(P["O1"], m, syms)
    o1 = mt.row(P["O1"], m + 1, syms)
    cl = mt.row(P["CL"], m, syms)
    end = o1.where(o1.notna(), cl)
    return (end / o0 - 1).fillna(0.0)


def locked_up(P, m, sym) -> bool:
    o, h, pc = (P[k].at[m, sym] if (m in P[k].index and sym in P[k].columns) else np.nan for k in ("O1", "H1", "PC1"))
    return bool(pd.notna(o) and pd.notna(pc) and o >= 1.049 * pc and o >= h * 0.9999)


def run(cfg, P, S, vprev, ranks, T, circuit=True, fill="open", C=None, R=None):
    crash, buffer = cfg
    months = sorted(m for m in ranks if mt.IS[0] <= m <= mt.CHK[1])
    held, rows, raw_hist, e_prev = [], [], [], 1.0
    for m in months:
        uni = ranks[m][:UNI]
        sc = (mt.row(S["12-1"], m, uni) / mt.row(vprev, m, uni)).replace([np.inf, -np.inf], np.nan).dropna()
        sc = sc.sort_values(ascending=False)
        rank = {s: i for i, s in enumerate(sc.index)}
        keep = [s for s in held if rank.get(s, 10 ** 9) < 2 * N] if buffer else []
        new = list(keep)
        for s in sc.index:
            if len(new) >= N:
                break
            if s in new:
                continue
            if circuit and fill == "open" and s not in held and locked_up(P, m, s):
                continue
            new.append(s)
        if fill == "open":
            r = hold_return(P, m, new).mean() if new else 0.0
        else:
            r = mt.row(R, m, new).fillna(0.0).mean() if new else 0.0
        n_chg = len(set(new) ^ set(held))
        r_net_full = r - n_chg / max(len(new), 1) * SIDE
        # exposure decided at the signal month-end (m-1)
        sig = m - 1
        if crash == "trend half":
            e = 0.5 if T.at[sig, "nifty_vs_sma10"] < 0 else 1.0
        elif crash == "bear half":
            e = 0.5 if T.at[sig, "nifty_r12"] < 0 else 1.0
        elif crash == "vol target":
            v = np.std(raw_hist[-6:], ddof=1) * np.sqrt(12) if len(raw_hist) >= 6 else np.nan
            e = min(1.0, 0.20 / v) if v and v > 0 else 1.0
        else:
            e = 1.0
        cash = T.at[sig, "in10y"] / 1200 if pd.notna(T.at[sig, "in10y"]) else 0.0
        net = e * r_net_full + (1 - e) * cash - SIDE * abs(e - e_prev)
        rows.append((m, net, e))
        raw_hist.append(r_net_full)
        held, e_prev = new, e
    return pd.DataFrame(rows, columns=["m", "net", "e"]).set_index("m")


def label(cfg):
    return f"{cfg[0]} / {'buffer 60' if cfg[1] else 'no buffer'}"


def main() -> int:
    if PANEL2.exists():
        P = pickle.loads(PANEL2.read_bytes())
    else:
        P = build_open_panel()
        PANEL2.write_bytes(pickle.dumps(P))
    C, R, VOL, ranks = pickle.loads(mt.PANEL.read_bytes())
    S, vprev = mt.scores(R, VOL)
    T = g.load_table()
    m30 = pd.Series(mt.M30, index=pd.period_range("2020-10", periods=len(mt.M30), freq="M")).pct_change().dropna()
    out = [f"# Momentum round 2: results ({date.today()}) - TUNED", "",
           "Grid 9fd5d4b, committed before this code. Fixed: top 500, 12-1 / 252-day vol, 30 names, monthly.", ""]
    # realism cost on momentum_v1
    out += ["## Realism cost on momentum_v1 (no crash protection, no buffer)", "",
            "| Fill | In-sample | Check 2019-26 |", "|---|---|---|"]
    for name, kw in (("Same month-end close (round 1)", dict(fill="close", circuit=False)),
                     ("Next session's open", dict(fill="open", circuit=False)),
                     ("Next open + upper-circuit skip", dict(fill="open", circuit=True))):
        df = run(("none", False), P, S, vprev, ranks, T, C=C, R=R, **kw)
        out.append(f"| {name} | {mt.fmt(mt.stats(df.loc[mt.IS[0]:mt.IS[1], 'net']))} | "
                   f"{mt.fmt(mt.stats(df.loc[mt.CHK[0]:mt.CHK[1], 'net']))} |")
    out.append("")
    res = {cfg: run(cfg, P, S, vprev, ranks, T) for cfg in GRID}
    out += ["## Grid (next open + circuit skip)", "",
            "| Configuration | In-sample | Check 2019-26 | Avg exposure |", "|---|---|---|---|"]
    tab = []
    for cfg, df in res.items():
        a, b = mt.stats(df.loc[mt.IS[0]:mt.IS[1], "net"]), mt.stats(df.loc[mt.CHK[0]:mt.CHK[1], "net"])
        tab.append((cfg, a, b))
        out.append(f"| {label(cfg)} | {mt.fmt(a)} | {mt.fmt(b)} | {df.e.mean():.0%} |")
    tab.sort(key=lambda x: -x[1]["sharpe"])
    best = tab[0][0]
    df = res[best]
    v1 = res[("none", False)]
    ins, chk, h2h = (df.loc[a:b, "net"] for a, b in (mt.IS, mt.CHK, mt.H2H))
    dsr = deflated_sharpe(list(ins.values), N_TRIALS)
    mm = m30.loc[mt.H2H[0]:mt.H2H[1]]
    diff = h2h - mm
    bv = lambda d, p: mt.stats(d.loc[p[0]:p[1], "net"])
    beats = all(bv(df, p)["sharpe"] > bv(v1, p)["sharpe"] and bv(df, p)["mdd"] > bv(v1, p)["mdd"] for p in (mt.IS, mt.CHK))
    out += ["", f"## Pick: {label(best)}", "",
            f"- In-sample: {mt.fmt(mt.stats(ins))}; DSR (N = {N_TRIALS}) {dsr['dsr']:.3f}",
            f"- Check 2019-26: {mt.fmt(mt.stats(chk))}",
            f"- Head to head 2020-11..2026-10: ours {mt.fmt(mt.stats(h2h))}; Momentum 30 index {mt.fmt(mt.stats(mm))}; "
            f"difference {diff.mean():+.2%}/month (t {diff.mean() / (diff.std() / np.sqrt(len(diff))):+.2f})",
            f"- Beats v1 (same realism) on Sharpe AND drawdown in both periods: **{'YES -> momentum_v2 candidate' if beats else 'NO -> v1 stays'}**", ""]
    yr = pd.DataFrame({"pick": df.net, "v1": v1.net, "m30": m30}).loc[mt.CHK[0]:mt.CHK[1]]
    yy = yr.groupby(yr.index.year).apply(lambda x: (1 + x).prod() - 1)
    out += ["| Year | Pick | v1 (next open) | Momentum 30 |", "|---|---|---|---|"]
    out += [f"| {y} | {r.pick:+.1%} | {r.v1:+.1%} | {'-' if y < 2021 else f'{r.m30:+.1%}'} |" for y, r in yy.iterrows()]
    p = mt.OUT / f"round2_results_{date.today()}.md"
    p.write_text("\n".join(out) + "\n", encoding="utf-8")
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
