"""
Volatility-adjusted 12-1 momentum: the frozen rule and its paper book.

Rule (docs/MOMENTUM_TUNING_2026-12-02.md, tuning round 1 pick, 1921bda; FROZEN 2026-12-02 as momentum_v1):
- Universe: the top 500 NSE EQ stocks by median traded value over 60 sessions (`Store.universe`).
- Score at a month-end session: (close at the end of the previous month / close 11 months before that - 1)
  divided by the 252-session realised volatility of daily log returns (annualised). Latest segment only.
- Hold the top 30, equal weight. Rebalance on the first session of each month at that session's open.
- Costs: 0.225% on each name entering and each name leaving.

Variant momentum_v1_trend_half (2026-12-02, round 2, PICKED AFTER THE CHECK - forward paper is its only test):
the same rule, but hold 50% in cash for the month when NIFTY's close at the signal month-end is below the
mean of its last 10 month-end closes. Cash earns nothing in the paper book (the backtest credited the 10-year
yield, so the paper book is slightly harsher on this variant). Exposure changes cost SIDE_COST on the
equity moved. With exposure 1.0 every step is identical to momentum_v1.

Paper only: nothing here talks to a broker. Position values use split/bonus-adjusted prices, recomputed
from the store every run, so a corporate action between runs cannot distort a position's value.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

TOP_N, N_HOLD, SIDE_COST, VOL_N, VOL_MIN = 500, 30, 0.00225, 252, 200
RULE_ID = "momentum_v1"
VARIANTS = ("v1", "trend_half")
START = date(2026, 12, 3)        # rule frozen the evening of 2026-12-02: first fill is the next open


def _latest_seg(adj: pd.DataFrame) -> pd.DataFrame:
    if "seg" in adj and len(adj):
        adj = adj[adj["seg"] == adj["seg"].iat[-1]]
    return adj.reset_index(drop=True)


def score_symbol(adj: pd.DataFrame, asof: date) -> Optional[dict]:
    """Score from adjusted bars up to `asof` (a month's last session). None if history is short."""
    d = _latest_seg(adj)
    d = d[d["date"] <= pd.Timestamp(asof)]
    if len(d) < VOL_N + 1:
        return None
    per = d["date"].dt.to_period("M")
    me = d.groupby(per)["c"].last()
    m = pd.Period(asof, "M")
    a, b = m - 1, m - 12
    if a not in me.index or b not in me.index:
        return None
    r = float(me[a] / me[b] - 1)
    lr = np.diff(np.log(d["c"].to_numpy(float)[-(VOL_N + 1):]))
    if len(lr) < VOL_MIN:
        return None
    vol = float(np.std(lr, ddof=1) * math.sqrt(252))
    if not vol > 0:
        return None
    return {"r12_1": r, "vol": vol, "score": r / vol}


def universe_asof(store, asof: date, top_n: int = TOP_N, med_n: int = 60) -> list[dict]:
    """`Store.universe`'s rule evaluated on a past session: bars after `asof` are ignored (Store.universe
    needs `asof` to be each stock's last bar, which is false once the next session has been appended)."""
    ts = pd.Timestamp(asof)
    etfs = store.etfs()
    rows = []
    for sym in store.symbols():
        if sym in etfs:
            continue
        g = store.read_raw(sym)
        g = g[g["date"] <= ts]
        if len(g) < med_n or g["date"].iat[-1] != ts or g["series"].iat[-1] != "EQ":
            continue
        rows.append((sym, float(np.median(g["val"].to_numpy()[-med_n:]))))
    rows.sort(key=lambda r: (-r[1], r[0]))
    return [dict(rank=i + 1, sym=s, med_val=v) for i, (s, v) in enumerate(rows[:top_n])]


def rank(store, asof: date, top_n: int = TOP_N) -> list[dict]:
    """Universe members on `asof` ranked by score, best first."""
    rows = []
    for u in universe_asof(store, asof, top_n=top_n):
        adj, _ = store.adjusted(u["sym"])
        s = score_symbol(adj, asof)
        if s:
            rows.append({"sym": u["sym"], **s})
    rows.sort(key=lambda r: (-r["score"], r["sym"]))
    return rows


# ------------------------------------------------------------------ paper book
@dataclass
class Book:
    capital0: float = 1_000_000.0
    cash: float = 1_000_000.0
    positions: dict = field(default_factory=dict)       # sym -> {"entry": "YYYY-MM-DD", "alloc": float}
    last_rebalance: Optional[str] = None                 # "YYYY-MM"
    history: list = field(default_factory=list)          # [{"date", "equity"}]
    trades: list = field(default_factory=list)
    exposure: float = 1.0                                # share of equity in stocks (trend_half variant)

    @classmethod
    def load(cls, path: Path) -> "Book":
        return cls(**json.loads(path.read_text())) if path.exists() else cls()

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.__dict__, indent=1))
        tmp.replace(path)


def _px(adj: pd.DataFrame, d: date, col: str) -> Optional[float]:
    """Adjusted price `col` on session d, or the last close before it if d is missing (stopped trading)."""
    a = _latest_seg(adj)
    row = a[a["date"] == pd.Timestamp(d)]
    if len(row):
        return float(row[col].iat[0])
    prev = a[a["date"] < pd.Timestamp(d)]
    return float(prev["c"].iat[-1]) if len(prev) else None


def position_value(store, sym: str, pos: dict, d: date, col: str) -> float:
    adj, _ = store.adjusted(sym)
    entry = _px(adj, date.fromisoformat(pos["entry"]), "o")
    now = _px(adj, d, col)
    if not entry or now is None:
        return pos["alloc"]
    return pos["alloc"] * now / entry


def equity(store, book: Book, d: date, col: str = "c") -> float:
    return book.cash + sum(position_value(store, s, p, d, col) for s, p in book.positions.items())


def trend_exposure(index_bars: pd.DataFrame, asof: date) -> Optional[float]:
    """trend_half: 0.5 if NIFTY's month-end close at asof's month is below the mean of the last 10
    month-end closes (that month included), else 1.0. None if fewer than 10 month-ends are known
    or asof's month has no bar."""
    d = index_bars[index_bars["date"] <= pd.Timestamp(asof)]
    me = d.groupby(d["date"].dt.to_period("M"))["c"].last()
    if len(me) < 10 or me.index[-1] != pd.Period(asof, "M"):
        return None
    return 0.5 if float(me.iloc[-1]) < float(me.iloc[-10:].mean()) else 1.0


def rebalance(store, book: Book, d: date, asof: date, ranked: list[dict], n_hold: int = N_HOLD,
              exposure: float = 1.0) -> dict:
    """At session d's open: sell names leaving, reset every holding to equal weight, buy names entering.
    Cost SIDE_COST on each name entering and leaving (the backtest's convention), plus SIDE_COST on the
    equity moved when the stock exposure changes (trend_half). Exposure 1.0 = momentum_v1."""
    target = [r["sym"] for r in ranked[:n_hold]]
    vals = {s: position_value(store, s, p, d, "o") for s, p in book.positions.items()}
    eq = book.cash + sum(vals.values())
    leaving = [s for s in book.positions if s not in target]
    entering = [s for s in target if s not in book.positions]
    cost = SIDE_COST * (sum(vals[s] for s in leaving) + len(entering) * (exposure * eq / max(len(target), 1)))
    cost += SIDE_COST * abs(exposure - book.exposure) * eq
    eq_after = eq - cost
    alloc = exposure * eq_after / len(target) if target else 0.0
    book.positions = {s: {"entry": d.isoformat(), "alloc": alloc} for s in target}
    book.cash = eq_after - alloc * len(target)
    book.last_rebalance = d.strftime("%Y-%m")
    book.exposure = exposure
    rec = {"date": d.isoformat(), "signal_asof": asof.isoformat(), "equity_open": round(eq, 2), "cost": round(cost, 2),
           "exposure": exposure,
           "entering": entering, "leaving": leaving, "holdings": target,
           "scores": {r["sym"]: round(r["score"], 4) for r in ranked[:n_hold]}}
    book.trades.append(rec)
    return rec


def run_day(store, book: Book, d: date, prev_session: date, exposure_fn=None) -> dict:
    """Daily step after the close of session d. Rebalances when d is the first session of a month not yet
    rebalanced (signal from prev_session, the previous month's last session), then marks to the close.
    exposure_fn(asof) -> share in stocks (trend_half); None = momentum_v1 (always 1.0). If it returns None
    (index data missing) the rebalance waits for the next run rather than guess."""
    out = {"date": d.isoformat(), "rebalanced": False}
    if d < START:
        out["skipped"] = f"before the book's start {START}"
        return out
    if book.last_rebalance != d.strftime("%Y-%m"):
        asof = prev_session
        if prev_session.strftime("%Y-%m") == d.strftime("%Y-%m"):
            # catching up after a missed first session: signal still from last month's final session
            out["late"] = True
            asof = _last_session_of_prev_month(store, d) or prev_session
        e = 1.0
        if exposure_fn is not None:
            e = exposure_fn(asof)
            if e is None:
                out["error"] = f"no index month-end for {asof}: rebalance deferred"
                return out
        out["rebalance"] = rebalance(store, book, d, asof, rank(store, asof), exposure=e)
        out["rebalanced"] = True
    eq = equity(store, book, d, "c")
    book.history = [h for h in book.history if h["date"] != d.isoformat()] + [{"date": d.isoformat(), "equity": round(eq, 2)}]
    out["equity"] = round(eq, 2)
    return out


def _last_session_of_prev_month(store, d: date) -> Optional[date]:
    raw = store.read_raw("RELIANCE")
    m0 = pd.Timestamp(d.replace(day=1))
    prev = raw[raw["date"] < m0]
    return prev["date"].iat[-1].date() if len(prev) else None
