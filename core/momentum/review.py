"""
Daily review of the momentum paper books (momentum_v1 and momentum_v1 + trend half).

Built 2026-12-03 for the go-live plan (docs/MOMENTUM_GOLIVE_PLAN_2027-01.md): every weekday evening after both
books have stepped, one message that says whether the books ran, what they are worth against NIFTY and the
Nifty200 Momentum 30 index, which holdings moved them, and what January's trend-half exposure would be if the
month ended today. Arithmetic only: nothing here decides a trade.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

import pandas as pd

from core.momentum import vol_momentum as vm


def _close_on_or_before(bars: pd.DataFrame, d: date, col: str = "c") -> Optional[float]:
    b = bars[bars["date"] <= pd.Timestamp(d)]
    return float(b[col].iat[-1]) if len(b) else None


def _bar_on(bars: pd.DataFrame, d: date, col: str) -> Optional[float]:
    b = bars[bars["date"] == pd.Timestamp(d)]
    return float(b[col].iat[0]) if len(b) else None


def index_since(bars: pd.DataFrame, start: date, d: date) -> Optional[float]:
    """Index return from the open of `start` (the books' first fill) to the close of d."""
    o = _bar_on(bars, start, "o")
    c = _close_on_or_before(bars, d)
    if not o or c is None:
        return None
    return c / o - 1


def provisional_trend(bars: pd.DataFrame, d: date) -> Optional[dict]:
    """trend_half's reading if the month ended on d: latest close vs the mean of the last 10 month-end closes
    (this month's provisional close included)."""
    e = vm.trend_exposure(bars, d)
    if e is None:
        return None
    b = bars[bars["date"] <= pd.Timestamp(d)]
    me = b.groupby(b["date"].dt.to_period("M"))["c"].last()
    sma = float(me.iloc[-10:].mean())
    return {"close": float(me.iloc[-1]), "sma10": sma, "gap": float(me.iloc[-1]) / sma - 1, "exposure": e}


def movers(store, book: vm.Book, d: date, prev: date, k: int = 3) -> list[tuple[str, float, float]]:
    """(sym, % move today, rupee contribution today) per holding, biggest rupee moves first.
    On the entry day the move is measured from that day's open (the fill)."""
    out = []
    for sym, pos in book.positions.items():
        now = vm.position_value(store, sym, pos, d, "c")
        if pos["entry"] == d.isoformat():
            before = pos["alloc"]
        else:
            before = vm.position_value(store, sym, pos, prev, "c")
        if before:
            out.append((sym, now / before - 1, now - before))
    out.sort(key=lambda x: -abs(x[2]))
    return out[:k]


def book_summary(store, name: str, book: vm.Book, d: date, prev: date) -> dict:
    s = {"name": name, "stepped": bool(book.history) and book.history[-1]["date"] == d.isoformat()}
    if not book.history:
        return s
    eq = book.history[-1]["equity"]
    eq_prev = next((h["equity"] for h in reversed(book.history) if h["date"] < d.isoformat()), book.capital0)
    s.update(equity=eq, day=eq / eq_prev - 1, since=eq / book.capital0 - 1, exposure=book.exposure,
             n=len(book.positions), last_rebalance=book.last_rebalance,
             movers=movers(store, book, d, prev) if s["stepped"] else [])
    return s


def next_first_session(d: date) -> date:
    """First weekday of the next month (holidays not known here: the books handle a late rebalance)."""
    m = pd.Timestamp(d).to_period("M") + 1
    x = m.to_timestamp()
    while x.weekday() >= 5:
        x += pd.Timedelta(days=1)
    return x.date()


def build(store, books: dict[str, vm.Book], nifty: pd.DataFrame, mom30: pd.DataFrame, d: date, prev: date,
          golive: Optional[date] = None) -> dict:
    r = {"date": d.isoformat(), "books": [book_summary(store, n, b, d, prev) for n, b in books.items()],
         "nifty_since": index_since(nifty, vm.START, d), "mom30_since": index_since(mom30, vm.START, d),
         "nifty_day": None, "trend": provisional_trend(nifty, d), "next_rebalance": next_first_session(d).isoformat()}
    c, p = _bar_on(nifty, d, "c"), _bar_on(nifty, prev, "c")
    if c and p:
        r["nifty_day"] = c / p - 1
    hs = [set(b.positions) for b in books.values()]
    r["same_holdings"] = len(hs) > 1 and all(h == hs[0] for h in hs)
    if golive:
        r["golive"] = golive.isoformat()
        r["golive_days"] = (golive - d).days
    return r


def fmt(r: dict) -> str:
    pct = lambda x: "n/a" if x is None else f"{x:+.2%}"  # noqa: E731
    lines = [f"MOMENTUM PAPER REVIEW {r['date']}"]
    for b in r["books"]:
        if "equity" not in b:
            lines.append(f"- {b['name']}: no history yet")
            continue
        flag = "" if b["stepped"] else "  !! DID NOT STEP TONIGHT"
        lines.append(f"- {b['name']}: Rs{b['equity']:,.0f}  day {pct(b['day'])}  since start {pct(b['since'])}  "
                     f"in stocks {b['exposure']:.0%} ({b['n']} names){flag}")
        if b["movers"]:
            lines.append("    movers: " + ", ".join(f"{s} {m:+.1%} (Rs{v:+,.0f})" for s, m, v in b["movers"]))
    lines.append(f"- NIFTY day {pct(r['nifty_day'])}, since 3 Dec open {pct(r['nifty_since'])}; "
                 f"Momentum 30 index since 3 Dec open {pct(r['mom30_since'])}")
    t = r["trend"]
    if t:
        lines.append(f"- Trend signal if the month ended today: NIFTY {t['close']:,.0f} vs 10-month avg {t['sma10']:,.0f} "
                     f"({t['gap']:+.1%}) -> trend half {t['exposure']:.0%} in stocks")
    lines.append(f"- Books hold the same names: {'yes' if r['same_holdings'] else 'no'}; next rebalance {r['next_rebalance']}")
    if r.get("golive"):
        lines.append(f"- Go-live target {r['golive']}: {r['golive_days']} days")
    return "\n".join(lines)
