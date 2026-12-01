"""
Darvas entries managed on 15-minute bars, with or without pyramiding
(docs/DARVAS_INTRADAY_EXITS_PREREG_2026-12-01.md, signed off 2026-12-01). Pure functions: no I/O,
no orders. Used by scripts/measure_darvas_intraday_exits.py.

A trade is a list of Sessions from the entry session on. Each Session holds its 15-minute bars
(o, h, l, c), or its daily bar as a single bar when no intraday data exists, and the confirmed
Darvas box `analyse_symbol` reports after that session's close (None if none is confirmed).

Order on each bar: a pending lock and a pending add take effect at the bar's open, then the stop
is checked (fill = min(open, stop)), then the bar's close may arm the lock or trigger an add.
At each session close a new box (ceiling above the highest seen) raises the stop to its floor
from the next session, and after the lock it allows one add.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional

LOCK_TRIGGER = 1.08       # a 15-min close at entry x 1.08 arms the lock
LOCK_LEVEL = 1.05         # ... and the stop rises to at least entry x 1.05 from the next bar
ADD_UNIT = 0.5
MAX_ADDS = 2
MAX_RISK_R = 1.0
COST_SIDE = 0.0015        # 0.15% of notional on each buy and each sale


@dataclass
class Session:
    d: date
    bars: list                         # [(o, h, l, c)], 15-minute, chronological
    box: Optional[tuple] = None        # (ceiling, floor) confirmed after this close
    fallback: bool = False             # True: one daily bar stands in (no intraday data)

    def __post_init__(self):
        self.h = max(b[1] for b in self.bars)
        self.l = min(b[2] for b in self.bars)


@dataclass
class Trade:
    entry: float
    stop0: float
    r0: float
    units: list = field(default_factory=list)      # [(units, fill price, date)]
    exit: float = 0.0
    exit_d: Optional[date] = None
    reason: str = ""
    lock_d: Optional[date] = None
    adds_skipped: int = 0
    sessions: int = 0
    fallback_sessions: int = 0
    gross_r: float = 0.0
    cost_r: float = 0.0
    gross_pct: float = 0.0
    cost_pct: float = 0.0

    def net_r(self, cost_mult: float = 1.0) -> float:
        return self.gross_r - cost_mult * self.cost_r

    def net_pct(self, cost_mult: float = 1.0) -> float:
        return self.gross_pct - cost_mult * self.cost_pct


def manage(sessions: list, entry: float, stop0: float, seen_ceiling: float, pyramid: bool,
           cost_side: float = COST_SIDE) -> Trade:
    """Run one trade. `entry` is the first session's first bar open; the stop must be below it."""
    r0 = entry - stop0
    if r0 <= 0:
        raise ValueError("stop at or above entry")
    t = Trade(entry, stop0, r0, units=[(1.0, entry, sessions[0].d)])
    stop, kind = stop0, "initial stop"
    armed, pend_lock, pend_add = False, False, False
    add_level: Optional[float] = None
    trigger, lock_px = entry * LOCK_TRIGGER, entry * LOCK_LEVEL
    for s in sessions:
        t.sessions += 1
        t.fallback_sessions += s.fallback
        quiet = (not pend_lock and not pend_add and s.l > stop and (armed or s.h < trigger)
                 and (add_level is None or s.h <= add_level))
        if not quiet:
            for o, h, l, c in s.bars:
                if pend_lock:
                    pend_lock = False
                    if lock_px > stop:
                        stop, kind = lock_px, "lock"
                if pend_add:
                    pend_add = False
                    risk = sum(u * (f - stop) for u, f, _ in t.units) + ADD_UNIT * (o - stop)
                    if o > stop and risk <= MAX_RISK_R * r0:
                        t.units.append((ADD_UNIT, o, s.d))
                    else:
                        t.adds_skipped += 1
                if l <= stop:
                    return _close(t, min(o, stop), s.d, kind, cost_side)
                if not armed and c >= trigger:
                    armed, pend_lock, t.lock_d = True, True, s.d
                if pyramid and armed and add_level is not None and c > add_level:
                    pend_add, add_level = True, None
        if s.box:
            ceil, floor = s.box
            if ceil > seen_ceiling:
                seen_ceiling = ceil
                if floor > stop:
                    stop, kind = floor, "box trail"
                if pyramid and armed and len(t.units) - 1 + pend_add < MAX_ADDS:
                    add_level = ceil
    last = sessions[-1]
    return _close(t, last.bars[-1][3], last.d, "data end", cost_side)


def _close(t: Trade, px: float, d: date, why: str, cost_side: float) -> Trade:
    t.exit, t.exit_d, t.reason = px, d, why
    t.gross_r = sum(u * (px - f) for u, f, _ in t.units) / t.r0
    t.cost_r = sum(u * (f + px) * cost_side for u, f, _ in t.units) / t.r0
    t.gross_pct = sum(u * (px - f) for u, f, _ in t.units) / t.entry
    t.cost_pct = sum(u * (f + px) * cost_side for u, f, _ in t.units) / t.entry
    return t


# ---------------------------------------------------------------- bars

def to_15m(rows) -> dict:
    """{date: [(o, h, l, c)]} from 5-minute rows (datetime, o, h, l, c) stamped with their start
    time; 09:15-aligned 15-minute buckets, bars from 15:30 on dropped."""
    out: dict = {}
    cur_key, cur = None, None
    for ts, o, h, l, c in rows:
        m = ts.hour * 60 + ts.minute
        if m < 555 or m >= 930:
            continue
        key = (ts.date(), (m - 555) // 15)
        if key != cur_key:
            if cur is not None:
                out.setdefault(cur_key[0], []).append(tuple(cur))
            cur_key, cur = key, [o, h, l, c]
        else:
            cur[1] = max(cur[1], h)
            cur[2] = min(cur[2], l)
            cur[3] = c
    if cur is not None:
        out.setdefault(cur_key[0], []).append(tuple(cur))
    return out


def weekly_fast(daily: list) -> list:
    """Exact replacement for core.darvas.weekly_discovery._to_weekly (W-FRI resample) without
    pandas: bars grouped by the Friday that ends their week, labelled with that Friday."""
    from datetime import timedelta
    from core.brokers.base import OHLCV
    out, key, o, h, l, c, v = [], None, 0.0, 0.0, 0.0, 0.0, 0
    for b in daily:
        ts = b.timestamp
        fri = (ts + timedelta(days=(4 - ts.weekday()) % 7)).replace(hour=0, minute=0, second=0, microsecond=0)
        if fri != key:
            if key is not None:
                out.append(OHLCV(timestamp=key, open=o, high=h, low=l, close=c, volume=v))
            key, o, h, l, c, v = fri, float(b.open), float(b.high), float(b.low), float(b.close), int(b.volume)
        else:
            h, l, c, v = max(h, float(b.high)), min(l, float(b.low)), float(b.close), v + int(b.volume)
    if key is not None:
        out.append(OHLCV(timestamp=key, open=o, high=h, low=l, close=c, volume=v))
    return out
