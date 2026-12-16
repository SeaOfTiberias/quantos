"""ST-RSI round F forward paper: the user's Quantman four-condition rule (docs/ST_RSI_ROUND_F_RESULTS_2026-12-13.md).

The rule (confirmation pass; forward paper is the holdout), on 3-minute index bars, NIFTY and BANKNIFTY:
  entry  a 3-minute close from 09:18 to 15:00 IST with close > Supertrend(10, 2), RSI(14) > 70,
         close > D-1 Traditional R1 (2P - L) and close > upper BB(20, 2); up to 3 entries a session,
         each on a close after the previous exit (version B); version A is the session's first trade.
  exit   the first later close below Supertrend, or 15:15.
  legs   on every signal both legs are recorded: buy the current-week ATM CE, and sell the current-week ATM PE.
Paper cells (round F passes): NIFTY CE A/B, NIFTY PE A/B, BANKNIFTY CE B, BANKNIFTY PE A/B.
BANKNIFTY CE A failed (G5) and is not a cell; its first trades still count in BANKNIFTY CE B.
Paper fills on live quotes: buy at the ask, sell at the bid. Review each cell at 40 closed trades; no means before.

Pure functions only (the job is scripts/st_rsi_paper.py). A paper record, never an order."""
from __future__ import annotations

import math
import statistics
from collections import defaultdict
from datetime import date, datetime, time
from typing import Optional

import numpy as np

from core.ops.st_rsi_paper import MAX_LATE_MIN, Bar, completed, entry_or_missed  # noqa: F401  (re-exported for the job)
from research.st_rsi import engine as E

FIRST_CLOSE, LAST_CLOSE, EOD = time(9, 18), time(15, 0), time(15, 15)
MAX_TRADES = 3
REVIEW_AT = 40
INDEX = {
    "NIFTY": dict(hist="NIFTY 50", chain="NSE:NIFTY50-INDEX", step=50, lot=65),
    "BANKNIFTY": dict(hist="NIFTY BANK", chain="NSE:NIFTYBANK-INDEX", step=100, lot=30),
}
LEGS = {"CE": "buy", "PE": "sell"}          # the opening side of each leg
FAILED_CELLS = {("BANKNIFTY", "CE", "A")}


def indicators(bars: list[Bar]):
    h = np.array([b.h for b in bars]); l = np.array([b.l for b in bars]); c = np.array([b.c for b in bars])
    return E.supertrend_dir(h, l, c, 10, 2.0), E.rsi(c, 14), E.bb_upper(c, 20, 2.0)


def pivot_r1(prev_h: float, prev_l: float, prev_c: float) -> float:
    """Traditional floor pivot R1 of the previous session: 2P - L, P = (H + L + C) / 3."""
    return 2 * (prev_h + prev_l + prev_c) / 3 - prev_l


def new_state(d: date) -> dict:
    return dict(date=d.isoformat(), n_trades=0, position=None, last_bar=None)


def decide(state: dict, bars: list[Bar], r1: float, step: int, now: datetime) -> Optional[dict]:
    """The next action for today's session from completed bars after state['last_bar'] (oldest first, several
    sessions so the indicators are warm): None, {"action": "enter", ...} or {"action": "exit", ...}.
    {"action": "missed", ...} is a signal seen more than MAX_LATE_MIN after its bar closed: the job holds it as a
    ghost position (no fills, counts toward the 3 a session) until its exit, as the backtest would have."""
    if state.get("pending_exit"):
        return state["pending_exit"]
    d = date.fromisoformat(state["date"])
    bars = completed(bars, now)
    if not bars:
        return None
    st, r, bbu = indicators(bars)
    last = state.get("last_bar")
    pos = state.get("position")
    for i, b in enumerate(bars):
        if b.start.date() != d or (last and b.start.strftime("%H:%M") <= last):
            continue
        state["last_bar"] = b.start.strftime("%H:%M")
        ct = b.close_t.time()
        if pos:
            if st[i] == 1:
                return dict(action="exit", reason="st", bar=b.start.strftime("%H:%M"), index=b.c)
            if ct >= EOD:
                return dict(action="exit", reason="eod", bar=b.start.strftime("%H:%M"), index=b.c)
        elif state["n_trades"] < MAX_TRADES and FIRST_CLOSE <= ct <= LAST_CLOSE:
            if st[i] == -1 and r[i] > 70 and b.c > r1 and not math.isnan(bbu[i]) and b.c > bbu[i]:
                late = round((now - b.close_t).total_seconds() / 60, 1)
                return dict(action=entry_or_missed(late), bar=b.start.strftime("%H:%M"), close=b.c, rsi=round(float(r[i]), 1),
                            bb_upper=round(float(bbu[i]), 2), r1=round(r1, 2), strike=int(round(b.c / step) * step),
                            late_min=late)
    if pos and now.time() >= EOD:
        return dict(action="exit", reason="eod", bar=bars[-1].start.strftime("%H:%M"), index=bars[-1].c)
    return None


def leg_fill(row: dict, right: str, opening: bool) -> tuple[Optional[float], str]:
    """CE: buy to open at the ask, sell to close at the bid. PE: sell to open at the bid, buy to close at the ask.
    The LTP only if that side of the book is empty (flagged)."""
    buy = (LEGS[right] == "buy") == opening
    px = row.get("ask") if buy else row.get("bid")
    if px and float(px) > 0:
        return float(px), "ask" if buy else "bid"
    ltp = row.get("ltp")
    return (float(ltp), "ltp (no quote)") if ltp else (None, "no price")


def charges(sell_px: float, buy_px: float) -> float:
    """2026 option charges per unit for one round trip: the sale pays STT; the purchase pays stamp (as the backtest)."""
    from core.options.vrp.costs import entry_leg_cost
    d = date(2026, 4, 1)
    s, b = entry_leg_cost(sell_px, d), entry_leg_cost(buy_px, d)
    return s.total + (b.total - b.stt) + 0.00003 * buy_px


def cells(index: str, right: str, n_in_day: int) -> list[str]:
    out = (["A", "B"] if n_in_day == 1 else ["B"])
    return [v for v in out if (index, right, v) not in FAILED_CELLS]


def close_leg(index: str, pos: dict, right: str, exit_px: float, exit_how: str, act: dict, now: datetime) -> dict:
    leg = pos["legs"][right]
    entry = leg["entry_px"]
    if LEGS[right] == "buy":
        gross, cost = exit_px - entry, charges(exit_px, entry)
    else:
        gross, cost = entry - exit_px, charges(entry, exit_px)
    pts = gross - cost
    lot = INDEX[index]["lot"]
    base = {k: v for k, v in pos.items() if k != "legs"}
    return base | leg | dict(index_name=index, right=right, side="long" if LEGS[right] == "buy" else "short",
                             cells=cells(index, right, pos["n_in_day"]), exit_bar=act["bar"],
                             exit_time=now.strftime("%H:%M:%S"), exit_reason=act["reason"], exit_index=round(act["index"], 2),
                             exit_px=exit_px, exit_how=exit_how, cost_pts=round(cost, 2), net_pts=round(pts, 2),
                             net_bps=round(pts / pos["index"] * 1e4, 2), net_rs_lot=round(pts * lot, 0))


def brief_lines(trades: list[dict], states: dict, session: str, missed: Optional[list[dict]] = None) -> list[str]:
    missed = missed or []
    L = ["", f"ST-RSI round F paper (your Quantman 4-condition rule; buy CE / sell PE; paper only, never an order; "
             f"review each cell at {REVIEW_AT}):"]
    today = [t for t in trades if t["date"] == session]
    for t in today:
        verb = ("bought", "sold") if t["side"] == "long" else ("sold", "bought back")
        L.append(f"  {t['index_name']} #{t['n_in_day']} {t['right']} {t['strike']} {t['expiry']}: {verb[0]} {t['entry_time'][:5]} at "
                 f"{t['entry_px']:.2f}, {verb[1]} {t['exit_time'][:5]} at {t['exit_px']:.2f} ({t['exit_reason']}); "
                 f"net {t['net_pts']:+.2f} pts = Rs {t['net_rs_lot']:+,.0f}/lot")
    for m in missed:
        if m["date"] == session:
            L.append(f"  {m['index_name']} #{m['n_in_day']}: MISSED signal on the {m['signal_bar']} bar "
                     f"(seen {m['late_min']:.1f} min late, job down); not traded")
    for name, st in states.items():
        if st and st.get("date") == session and st.get("position") and not st["position"].get("ghost"):
            L.append(f"  {name}: position still open in the state file (check the job)")
    if not today and not any(m["date"] == session for m in missed):
        L.append(f"  {session}: no trade")
    by = defaultdict(list)
    for t in trades:
        for v in t["cells"]:
            by[(t["index_name"], t["right"], v)].append(t["net_bps"])
    parts = []
    for (n, r, v), xs in sorted(by.items()):
        if len(xs) >= REVIEW_AT:
            sd = statistics.stdev(xs)
            tt = statistics.mean(xs) / (sd / math.sqrt(len(xs))) if sd else 0
            parts.append(f"{n} {r} {v}: {len(xs)}, mean {statistics.mean(xs):+.2f} bps t {tt:+.2f} REVIEW DUE")
        else:
            parts.append(f"{n} {r} {v}: {len(xs)}/{REVIEW_AT}")
    L.append("  closed trades per cell (no means before review): " + ("; ".join(parts) if parts else "none yet")
             + (f"; {len(missed)} missed signals (not traded)" if missed else ""))
    return L
