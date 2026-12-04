#!/usr/bin/env python3
"""
Trade list for the momentum_v1 backtest: the exact configuration of scripts/momentum_round2.py
("none" / no buffer, next-session open fills, upper-circuit skip, 0.225% per side), 2011-02 .. 2026-10.

The backtest is an equal-weight book rebalanced every month, so a "trade" is one stretch of consecutive
months a name stays in the top 30: bought at the open of the first session of its first month, sold at the
open of the first session of the month it leaves (or its last close if it stops trading).

Rupees use a notional Rs 10,00,000 start: each month a name gets 1/N of that month's book equity, so a
trade's rupee P&L is the sum of its monthly P&L (it is resized to 1/N each month, like the backtest).
Prices are split/bonus-adjusted, so old prices differ from the prices printed on the day.

Before writing, the monthly net returns rebuilt from the holdings are checked against momentum_round2.run().

    python scripts/momentum_v1_trades.py                # corporate-action corrected panels (default, 2026-12-04)
    python scripts/momentum_v1_trades.py --uncorrected  # the original panels behind the round-2 numbers

Corrected = the snapshot's actions.json plus the splits/bonuses/demergers inferred from the store's own gap log
(scripts/infer_gap_actions.py). The panels are rebuilt into separate files, so the original ones are kept.
    -> research/lab/trades/momentum_v1.csv          one row per trade (Strategy Lab format)
       research/momentum/momentum_v1_holdings.csv   one row per name per month
       research/momentum/momentum_v1_monthly.csv    one row per month (return, equity)
"""
from __future__ import annotations

import argparse
import math
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import conditions_grid_long as g  # noqa: E402
import momentum_round2 as r2  # noqa: E402
import momentum_tuning as mt  # noqa: E402
from infer_gap_actions import load_overlay  # noqa: E402

START_EQ = 1_000_000.0
OUT_TRADES = ROOT / "research" / "lab" / "trades" / "momentum_v1.csv"
OUT_HOLD = ROOT / "research" / "momentum" / "momentum_v1_holdings.csv"
OUT_MONTH = ROOT / "research" / "momentum" / "momentum_v1_monthly.csv"

PANEL_CORP = mt.PANEL.with_name("momentum_panel_corp.pkl")
PANEL2_CORP = r2.PANEL2.with_name("momentum_panel_open_corp.pkl")

# --uncorrected only: holding-months whose loss is a corporate action the store did not adjust (labelled on the trade).
DATA_FLAGS = {
    ("JSWSTEEL", "2016-12"): "unadjusted 1:10 split (1729 -> 167)",
    ("GFLLIMITED", "2019-07"): "demerger (holders received the new company's shares)",
    ("PHILIPCARB", "2018-03"): "likely unadjusted 1:5 split (1208 -> 229)",
}


def first_sessions() -> dict:
    """{Period M: date of M's first NSE session}, from a few always-traded large caps."""
    st = g.Store(g.SNAP)
    days = set()
    for sym in ("RELIANCE", "HDFCBANK", "INFY", "ITC", "SBIN"):
        df, _ = st.adjusted(sym)
        if df is not None:
            days |= set(pd.to_datetime(df["date"]))
    idx = pd.DatetimeIndex(sorted(days))
    return pd.Series(idx, index=idx).groupby(idx.to_period("M")).first().dt.date.to_dict()


def holdings(P, S, vprev, ranks) -> list[tuple]:
    """Same selection as momentum_round2.run(("none", False)) with circuit=True, fill="open"."""
    N, UNI = r2.N, r2.UNI
    months = sorted(m for m in ranks if mt.IS[0] <= m <= mt.CHK[1])
    held, out = [], []
    for m in months:
        uni = ranks[m][:UNI]
        sc = (mt.row(S["12-1"], m, uni) / mt.row(vprev, m, uni)).replace([np.inf, -np.inf], np.nan).dropna()
        sc = sc.sort_values(ascending=False)
        rank = {s: i + 1 for i, s in enumerate(sc.index)}
        new, skipped = [], []
        for s in sc.index:
            if len(new) >= N:
                break
            if s not in held and r2.locked_up(P, m, s):
                skipped.append(s)
                continue
            new.append(s)
        out.append((m, new, held, rank, skipped))
        held = new
    return out


def panels(corrected: bool):
    if not corrected:
        return pickle.loads(r2.PANEL2.read_bytes()), pickle.loads(mt.PANEL.read_bytes())
    if not (PANEL_CORP.exists() and PANEL2_CORP.exists()):
        acts = load_overlay()
        PANEL_CORP.write_bytes(pickle.dumps(mt.build_panel(acts)))
        PANEL2_CORP.write_bytes(pickle.dumps(r2.build_open_panel(acts)))
    return pickle.loads(PANEL2_CORP.read_bytes()), pickle.loads(PANEL_CORP.read_bytes())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--uncorrected", action="store_true")
    a = ap.parse_args()
    flags = DATA_FLAGS if a.uncorrected else {}
    sfx = "_uncorrected" if a.uncorrected else ""
    out_trades, out_hold, out_month = (p.with_name(p.stem + sfx + p.suffix) for p in (OUT_TRADES, OUT_HOLD, OUT_MONTH))
    P, (C, R, VOL, ranks) = panels(not a.uncorrected)
    S, vprev = mt.scores(R, VOL)
    T = g.load_table()
    ref = r2.run(("none", False), P, S, vprev, ranks, T)          # the backtest's own monthly net

    days = first_sessions()
    hold_rows, month_rows = [], []
    eq = START_EQ
    for m, new, prev, rank, skipped in holdings(P, S, vprev, ranks):
        o0, o1, cl = mt.row(P["O1"], m, new), mt.row(P["O1"], m + 1, new), mt.row(P["CL"], m, new)
        end = o1.where(o1.notna(), cl)
        ret = (end / o0 - 1).fillna(0.0)
        n = max(len(new), 1)
        gross = ret.mean() if new else 0.0
        n_in, n_out = len(set(new) - set(prev)), len(set(prev) - set(new))
        net = gross - (n_in + n_out) / n * r2.SIDE
        assert abs(net - ref.at[m, "net"]) < 1e-12, (m, net, ref.at[m, "net"])
        alloc = eq / n
        for s in new:
            hold_rows.append(dict(month=str(m), symbol=s, rank=rank.get(s), new=s not in prev,
                                  open_price=round(float(o0[s]), 2) if pd.notna(o0[s]) else None,
                                  exit_price=round(float(end[s]), 2) if pd.notna(end[s]) else None,
                                  exit_is_last_close=bool(pd.isna(o1[s]) and pd.notna(cl[s])),
                                  ret=float(ret[s]), alloc=alloc, pnl=alloc * float(ret[s])))
        month_rows.append(dict(month=str(m), first_session=days.get(m), names=len(new), bought=n_in, sold=n_out,
                               circuit_skipped=";".join(skipped), gross=gross, cost=gross - net, net=net,
                               equity_start=eq, equity_end=eq * (1 + net)))
        eq *= 1 + net

    H = pd.DataFrame(hold_rows)
    M = pd.DataFrame(month_rows)

    # group consecutive months of the same name into trades
    H["mp"] = pd.PeriodIndex(H.month, freq="M")
    H = H.sort_values(["symbol", "mp"])
    H["mi"] = H.mp.map(lambda p: p.ordinal)
    H["run"] = H.groupby("symbol").mi.transform(lambda x: (x.diff() != 1).cumsum())
    trades = []
    last_m = M.month.iloc[-1]
    for (sym, _), t in H.groupby(["symbol", "run"], sort=False):
        t = t.sort_values("mp")
        m0, m1 = t.mp.iloc[0], t.mp.iloc[-1]
        open_trade = str(m1) == last_m
        entry_px = t.open_price.iloc[0]
        exit_px = t.exit_price.iloc[-1]
        cost_in = t.alloc.iloc[0] * r2.SIDE
        cost_out = 0.0 if open_trade else t.alloc.iloc[-1] * (1 + t.ret.iloc[-1]) * r2.SIDE
        gross = float(t.pnl.sum())
        exit_day = days.get(m1 + 1)
        notes = [f"{len(t)} month{'s' if len(t) > 1 else ''}", f"entry rank {int(t['rank'].iloc[0])}"]
        if t.exit_is_last_close.iloc[-1]:
            notes.append("stopped trading: exit at last close")
            exit_day = None
        for mm in t.month:
            if (sym, mm) in flags:
                notes.append(f"DATA: {flags[(sym, mm)]} in {mm}; the loss is not real (backtest understated)")
        if open_trade:
            notes.append("still held at backtest end (marked at 2026-11 open)")
        trades.append(dict(entry_time=days.get(m0), symbol=sym, side="long", entry_price=entry_px,
                           exit_time=exit_day or f"{m1} last close", exit_price=exit_px,
                           qty=math.floor(t.alloc.iloc[0] / entry_px) if entry_px else 0,
                           months=len(t), ret_pct=round((float(np.prod(1 + t.ret)) - 1) * 100, 2),
                           gross=round(gross, 2), cost=round(cost_in + cost_out, 2),
                           net=round(gross - cost_in - cost_out, 2), chart_symbol=sym, note="; ".join(notes)))
    TR = pd.DataFrame(trades).sort_values(["entry_time", "symbol"], key=lambda c: c.astype(str)).reset_index(drop=True)
    TR.insert(0, "trade_id", np.arange(1, len(TR) + 1))
    cols = ["trade_id", "symbol", "side", "entry_time", "entry_price", "exit_time", "exit_price", "qty",
            "gross", "cost", "net", "chart_symbol", "note", "months", "ret_pct"]
    TR[cols].to_csv(out_trades, index=False)

    H.drop(columns=["mp", "mi", "run"]).sort_values(["month", "rank"]).assign(
        ret=lambda d: d.ret.round(6), alloc=lambda d: d.alloc.round(2), pnl=lambda d: d.pnl.round(2)
    ).to_csv(out_hold, index=False)
    M.round({"gross": 6, "cost": 6, "net": 6, "equity_start": 2, "equity_end": 2}).to_csv(out_month, index=False)

    # rupee check: trade nets add up to the equity change (resizing of staying names is free in the backtest)
    tot = TR.net.sum()
    print(f"months {len(M)}  trades {len(TR)}  winners {(TR.net > 0).mean():.1%}  "
          f"equity {START_EQ:,.0f} -> {eq:,.0f}  sum of trade net {tot:,.0f} vs equity change {eq - START_EQ:,.0f}")
    net = ref["net"]
    for name, (lo, hi) in (("in-sample 2011-02..2018-12", mt.IS), ("check 2019-01..2026-10", mt.CHK), ("all", (mt.IS[0], mt.CHK[1]))):
        print(f"{name}: {mt.fmt(mt.stats(net.loc[lo:hi]))}")
    print(f"wrote {out_trades.relative_to(ROOT)}, {out_hold.relative_to(ROOT)}, {out_month.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
