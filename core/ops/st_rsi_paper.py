"""ST-RSI round-C pick, NIFTY forward paper (docs/ST_RSI_ROUND_C_RESULTS_2026-12-12.md, "What happens next").

The frozen rule (tuned; forward paper is its holdout), on 3-minute NIFTY 50 index bars:
  entry  the first 3-minute close from 09:18 to 15:00 IST with close > Supertrend(10, 2), RSI(14) > 70
         and close > D-1 high; one trade a session; buy the current-week ATM CE.
  exit   the first later close below Supertrend; or an index stop at entry close - 0.25 x D-1 ATR(14),
         touched by a completed bar's low; or 15:15.
Paper fills on live quotes: buy at the ask, sell at the bid, when the job sees the bar (up to ~3 minutes
after a stop touch). Review at 40 closed trades; no means are shown before that.

Pure functions only (the job is scripts/st_rsi_paper.py). A paper record, never an order."""
from __future__ import annotations

import json
import math
import statistics
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Optional

import numpy as np

from research.st_rsi import engine as E

FIRST_CLOSE, LAST_CLOSE, EOD = time(9, 18), time(15, 0), time(15, 15)
STOP_ATR = 0.25
LOT = 65                      # NIFTY lot from 2026 (a parameter of the rupee figure only)
STEP = 50
REVIEW_AT = 40


@dataclass
class Bar:
    start: datetime           # IST, naive
    o: float
    h: float
    l: float
    c: float

    @property
    def close_t(self) -> datetime:
        return self.start + timedelta(minutes=3)


# A signal first seen more than this long after its bar closed is MISSED, not traded: the backtest enters at the
# bar's close, and a fill after an outage (dead token, 12-15: 9.5 min) is a different trade (user, 2026-12-16).
# The timer runs every 3 minutes, 25 s after the bar closes, so an on-time run is ~0.5-1 min late; 4 min allows one slow run.
MAX_LATE_MIN = 4.0


def entry_or_missed(late_min: float) -> str:
    return "missed" if late_min > MAX_LATE_MIN else "enter"


def completed(bars: list[Bar], now: datetime) -> list[Bar]:
    """Bars whose 3 minutes are over at `now` (the forming bar is dropped)."""
    return [b for b in bars if b.close_t <= now]


def indicators(bars: list[Bar]) -> tuple[np.ndarray, np.ndarray]:
    h = np.array([b.h for b in bars]); l = np.array([b.l for b in bars]); c = np.array([b.c for b in bars])
    return E.supertrend_dir(h, l, c, 10, 2.0), E.rsi(c, 14)


def wilder_atr(daily: list[tuple[float, float, float]], n: int = 14) -> Optional[float]:
    if len(daily) < n + 1:
        return None
    trs = []
    for i, (h, l, c) in enumerate(daily):
        trs.append(h - l if i == 0 else max(h - l, abs(h - daily[i - 1][2]), abs(l - daily[i - 1][2])))
    atr = sum(trs[:n]) / n
    for tr in trs[n:]:
        atr = (atr * (n - 1) + tr) / n
    return atr


def new_state(d: date) -> dict:
    return dict(date=d.isoformat(), traded=False, position=None, last_bar=None)


def decide(state: dict, bars: list[Bar], prev_high: float, atr: float, now: datetime) -> Optional[dict]:
    """The next action for today's session, from completed bars after state['last_bar'] (bars: oldest first,
    several sessions so the indicators are warm). Returns None, {"action": "enter", ...} or {"action": "exit", ...}.
    Updates state['last_bar'] to the last bar examined. A signal seen more than MAX_LATE_MIN after its bar closed
    comes back as {"action": "missed", ...}: the job logs it and takes no trade (the day's one trade is used up)."""
    if state.get("pending_exit"):              # an exit decided earlier that had no quote: retry it first
        return state["pending_exit"]
    d = date.fromisoformat(state["date"])
    bars = completed(bars, now)
    if not bars:
        return None
    st, r = indicators(bars)
    last = state.get("last_bar")
    pos = state.get("position")
    for i, b in enumerate(bars):
        if b.start.date() != d or (last and b.start.strftime("%H:%M") <= last):
            continue
        state["last_bar"] = b.start.strftime("%H:%M")
        ct = b.close_t.time()
        if pos:
            if b.l <= pos["stop"]:
                return dict(action="exit", reason="stop", bar=b.start.strftime("%H:%M"), index=pos["stop"])
            if st[i] == 1:
                return dict(action="exit", reason="st", bar=b.start.strftime("%H:%M"), index=b.c)
            if ct >= EOD:
                return dict(action="exit", reason="eod", bar=b.start.strftime("%H:%M"), index=b.c)
        elif not state["traded"] and FIRST_CLOSE <= ct <= LAST_CLOSE:
            if st[i] == -1 and r[i] > 70 and b.c > prev_high:
                late = round((now - b.close_t).total_seconds() / 60, 1)
                return dict(action=entry_or_missed(late), bar=b.start.strftime("%H:%M"), close=b.c, rsi=round(float(r[i]), 1),
                            stop=round(b.c - STOP_ATR * atr, 2), strike=int(round(b.c / STEP) * STEP), late_min=late)
    if pos and now.time() >= EOD:
        return dict(action="exit", reason="eod", bar=bars[-1].start.strftime("%H:%M"), index=bars[-1].c)
    return None


def current_week(expiries: list[date], today: date) -> Optional[date]:
    xs = sorted(x for x in expiries if x >= today)
    return xs[0] if xs else None


def pick_row(rows: list[dict], strike: int, right: str = "CE") -> Optional[dict]:
    """The chain row (recorder.flatten shape) of the strike nearest `strike`."""
    rs = [r for r in rows if r.get("option_type") == right and r.get("strike") is not None]
    if not rs:
        return None
    return min(rs, key=lambda r: abs(float(r["strike"]) - strike))


def fill(row: dict, side: str) -> tuple[Optional[float], str]:
    """Paper fill: buy at the ask, sell at the bid; the LTP only if that side is empty (flagged)."""
    px = row.get("ask") if side == "buy" else row.get("bid")
    if px and float(px) > 0:
        return float(px), side == "buy" and "ask" or "bid"
    ltp = row.get("ltp")
    return (float(ltp), "ltp (no quote)") if ltp else (None, "no price")


def charges(p0: float, p1: float) -> float:
    """2026 option charges per unit (buy + sell, STT on the sale), as in the backtest."""
    from core.options.vrp.costs import entry_leg_cost
    d = date(2026, 4, 1)
    b = entry_leg_cost(p0, d)
    return b.total - b.stt + 0.00003 * p0 + entry_leg_cost(p1, d).total


def close_trade(pos: dict, exit_px: float, exit_how: str, act: dict, now: datetime) -> dict:
    cost = charges(pos["entry_px"], exit_px)
    pts = exit_px - pos["entry_px"] - cost
    return pos | dict(exit_bar=act["bar"], exit_time=now.strftime("%H:%M:%S"), exit_reason=act["reason"],
                      exit_index=round(act["index"], 2), exit_px=exit_px, exit_how=exit_how, cost_pts=round(cost, 2),
                      net_pts=round(pts, 2), net_bps=round(pts / pos["index"] * 1e4, 2), net_rs_lot=round(pts * LOT, 0))


def read_journal(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def brief_lines(trades: list[dict], state: Optional[dict], session: str, missed: Optional[list[dict]] = None) -> list[str]:
    missed = missed or []
    L = ["", f"ST-RSI NIFTY paper (round-C pick, tuned; paper only, never an order; review at {REVIEW_AT} trades):"]
    today = [t for t in trades if t["date"] == session]
    for t in today:
        L.append(f"  {session}: CE {t['strike']} {t['expiry']} bought {t['entry_time'][:5]} at {t['entry_px']:.2f} ({t['entry_how']}), "
                 f"sold {t['exit_time'][:5]} at {t['exit_px']:.2f} ({t['exit_reason']}); net {t['net_pts']:+.2f} pts = Rs {t['net_rs_lot']:+,.0f}/lot")
    for m in missed:
        if m["date"] == session:
            L.append(f"  {session}: MISSED signal on the {m['signal_bar']} bar (seen {m['late_min']:.1f} min late, job down); not traded")
    if not today:
        if state and state.get("date") == session and state.get("position"):
            L.append(f"  {session}: position still open in the state file (check the job)")
        else:
            L.append(f"  {session}: no trade")
    n = len(trades)
    if n >= REVIEW_AT:
        xs = [t["net_bps"] for t in trades]
        sd = statistics.stdev(xs) if n > 1 else 0
        L.append(f"  {n} closed trades: mean {statistics.mean(xs):+.2f} bps of index, t {statistics.mean(xs) / (sd / math.sqrt(n)) if sd else 0:+.2f}: REVIEW DUE")
    else:
        L.append(f"  {n} of {REVIEW_AT} closed trades (no means until then)" + (f"; {len(missed)} missed signals" if missed else ""))
    return L
