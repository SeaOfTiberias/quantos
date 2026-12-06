"""ATR-30m-VWAP-v2 engine (rules: docs/ATR_30M_VWAP_PREREG_2026-12-06.md, revision 3).

Pure functions. Prices are the NIFTY 50 / NIFTY BANK index 5-minute bars; VWAP is weighted by the
continuous front-month future's 5-minute volume, matched on timestamp. P&L is in bps of the entry
price (the index as the futures proxy)."""
from __future__ import annotations

import csv
import math
import statistics
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

OPEN_T = (9, 15)
EOD_MIN = 6 * 60          # 15:15 is 360 minutes after 09:15
MIN_SESSION_BARS = 60     # 5-minute bars; Muhurat and half days fall below


@dataclass
class Bar:
    start: int            # minutes after 09:15
    o: float
    h: float
    l: float
    c: float
    v: float

    @property
    def end(self) -> int:
        return self.start + self.span

    span: int = 5


@dataclass
class Session:
    d: date
    bars5: list[Bar]
    open: float
    high: float
    low: float
    close: float
    atr: float = float("nan")      # Wilder ATR(14) of daily bars to D-1
    prev_close: float = float("nan")
    sma20: float = float("nan")    # SMA of daily closes to D-1
    vol_missing: int = 0


@dataclass(frozen=True)
class Config:
    k: float = 0.4
    stop: float = 0.25
    vwap_exit: bool = True
    last_cp: int = 330            # minutes after 09:15 of the last checkpoint bar close (14:45)
    trend: bool = False
    tf: int = 30
    gap: float = 0.6
    trail_at: float = 0.0         # profit-lock trail armed once the best move reaches this many ATR (0 = off)
    trail_gap: float = 0.30       # then the stop trails the best price by this many ATR

    def label(self) -> str:
        hh = 9 * 60 + 15 + self.last_cp
        ex = {(0.25, True): "a", (0.5, True): "b", (0.25, False): "c", (0.5, False): "d"}[(self.stop, self.vwap_exit)]
        if self.trail_at:
            ex = "e" if ex == "a" else ex + "+trail"
        return f"k{self.k:g}/{ex}/{hh // 60:02d}:{hh % 60:02d}/{'trend' if self.trend else 'none'}/{self.tf}m"


@dataclass
class Trade:
    index: str
    d: date
    side: int
    signal_min: int       # signal bar close, minutes after 09:15
    entry: float
    exit: float
    exit_min: int
    reason: str           # stop / vwap / eod
    atr: float
    gross_bps: float
    mfe_atr: float
    mae_atr: float
    later_1atr: Optional[bool] = None   # stopped trades: did price later reach entry + 1 ATR its way by 15:15?
    extra: dict = field(default_factory=dict)


def hhmm(m: int) -> str:
    t = 9 * 60 + 15 + m
    return f"{t // 60:02d}:{t % 60:02d}"


# ---------------------------------------------------------------- loading

def load_sessions(index_csv: Path, fut_csv: Path) -> list[Session]:
    vol: dict[str, float] = {}
    with open(fut_csv, newline="") as f:
        for r in csv.DictReader(f):
            vol[r["ts_ist"]] = float(r["volume"])
    by_day: dict[date, list[Bar]] = {}
    missing: dict[date, int] = {}
    with open(index_csv, newline="") as f:
        for r in csv.DictReader(f):
            ts = r["ts_ist"]
            t = datetime.strptime(ts, "%Y-%m-%d %H:%M")
            m = (t.hour * 60 + t.minute) - (9 * 60 + 15)
            if m < 0 or m > 370:          # keep 09:15 .. 15:25 bar starts
                continue
            v = vol.get(ts)
            if v is None:
                missing[t.date()] = missing.get(t.date(), 0) + 1
                v = 0.0
            by_day.setdefault(t.date(), []).append(
                Bar(m, float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]), v))
    out = []
    for d in sorted(by_day):
        b = sorted(by_day[d], key=lambda x: x.start)
        if len(b) < MIN_SESSION_BARS or b[0].start != 0:
            continue
        out.append(Session(d, b, b[0].o, max(x.h for x in b), min(x.l for x in b), b[-1].c,
                           vol_missing=missing.get(d, 0)))
    add_daily_indicators(out)
    return out


def add_daily_indicators(ss: list[Session], n: int = 14) -> None:
    """Wilder ATR(n) as TradingView's ta.atr (RMA of true range, seeded with the SMA of the first n),
    and the 20-session SMA of closes; both to D-1, stored on day D."""
    atr = None
    trs: list[float] = []
    for i, s in enumerate(ss):
        if i > 0:
            p = ss[i - 1]
            s.prev_close = p.close
            s.atr = atr if atr is not None else float("nan")
            if i >= 20:
                s.sma20 = sum(x.close for x in ss[i - 20:i]) / 20
        pc = ss[i - 1].close if i > 0 else None
        tr = s.high - s.low if pc is None else max(s.high - s.low, abs(s.high - pc), abs(s.low - pc))
        trs.append(tr)
        if atr is None:
            if len(trs) == n:
                atr = sum(trs) / n
        else:
            atr = (atr * (n - 1) + tr) / n


def aggregate(bars5: list[Bar], tf: int) -> list[Bar]:
    if tf == 5:
        return [Bar(b.start, b.o, b.h, b.l, b.c, b.v, 5) for b in bars5]
    groups: dict[int, list[Bar]] = {}
    for b in bars5:
        groups.setdefault(b.start // tf * tf, []).append(b)
    return [Bar(s, g[0].o, max(x.h for x in g), min(x.l for x in g), g[-1].c, sum(x.v for x in g), tf)
            for s, g in sorted(groups.items())]


def vwaps(bars: list[Bar]) -> list[float]:
    pv = vv = 0.0
    out = []
    for b in bars:
        tp = (b.h + b.l + b.c) / 3
        pv += tp * b.v
        vv += b.v
        out.append(pv / vv if vv > 0 else tp)
    return out


def price_at(bars5: list[Bar], minute: int) -> float:
    """Open of the 5-minute bar starting at `minute`, else the last close before it."""
    last = None
    for b in bars5:
        if b.start == minute:
            return b.o
        if b.start < minute:
            last = b.c
    return last


# ---------------------------------------------------------------- one session

def signal(s: Session, cfg: Config, bars: list[Bar], vw: list[float]) -> Optional[tuple[int, int]]:
    """(bar index of the signal bar, side) for the first checkpoint that fires, else None."""
    if not (s.atr > 0) or math.isnan(s.prev_close):
        return None
    if abs(s.open - s.prev_close) > cfg.gap * s.atr:
        return None
    up, lo = s.open + cfg.k * s.atr, s.open - cfg.k * s.atr
    for i, b in enumerate(bars):
        if b.end < 30 or b.end > cfg.last_cp or b.end >= EOD_MIN:
            continue
        side = 0
        if b.c > up and b.c > vw[i]:
            side = 1
        elif b.c < lo and b.c < vw[i]:
            side = -1
        if side and cfg.trend:
            if math.isnan(s.sma20) or (side > 0) != (s.prev_close > s.sma20):
                side = 0
        if side:
            return i, side
    return None


def walk(s: Session, cfg: Config, bars: list[Bar], vw: list[float], i: int, side: int, index: str) -> Trade:
    """Enter at the open of bar i+1 in `side`; stop (intrabar, gap-aware), VWAP close exit at the next
    bar's open, EOD at 15:15."""
    atr = s.atr
    entry = bars[i + 1].o
    stop = entry - side * cfg.stop * atr
    eod_px = price_at(s.bars5, EOD_MIN)
    best = worst = 0.0
    trailed = False
    exit_px = exit_min = reason = None
    j = i + 1
    while j < len(bars) and bars[j].end <= EOD_MIN:
        b = bars[j]
        fav = (b.h - entry) if side > 0 else (entry - b.l)
        adv = (entry - b.l) if side > 0 else (b.h - entry)
        if side * (b.o - stop) <= 0:
            exit_px, exit_min, reason = b.o, b.start, "trail" if trailed else "stop"
            worst = max(worst, side * (entry - b.o))
            break
        if (side > 0 and b.l <= stop) or (side < 0 and b.h >= stop):
            exit_px, exit_min, reason = stop, b.start, "trail" if trailed else "stop"
            best = max(best, fav)
            worst = max(worst, side * (entry - stop))
            break
        best, worst = max(best, fav), max(worst, adv)
        if cfg.vwap_exit and side * (b.c - vw[j]) < 0:
            nxt = b.end
            exit_px = price_at(s.bars5, nxt) if nxt < EOD_MIN else eod_px
            exit_min, reason = min(nxt, EOD_MIN), "vwap"
            break
        if cfg.trail_at and best >= cfg.trail_at * atr:
            new = entry + side * (best - cfg.trail_gap * atr)
            if side * (new - stop) > 0:
                stop, trailed = new, True
        j += 1
    if reason is None:
        exit_px, exit_min, reason = eod_px, EOD_MIN, "eod"
    later = None
    if reason == "stop":
        target = entry + side * atr
        later = any((x.h >= target if side > 0 else x.l <= target)
                    for x in s.bars5 if exit_min <= x.start < EOD_MIN)
    gross = side * (exit_px - entry) / entry * 1e4
    return Trade(index, s.d, side, bars[i].end, entry, exit_px, exit_min, reason, atr, gross,
                 best / atr, worst / atr, later)


def run_session(s: Session, cfg: Config, index: str, placebo_flip: bool = False) -> Optional[tuple[Trade, Trade]]:
    """The real trade and its time-matched opposite-direction twin (for the placebo)."""
    bars = aggregate(s.bars5, cfg.tf)
    vw = vwaps(bars)
    sig = signal(s, cfg, bars, vw)
    if sig is None:
        return None
    i, side = sig
    if i + 1 >= len(bars):
        return None
    return walk(s, cfg, bars, vw, i, side, index), walk(s, cfg, bars, vw, i, -side, index)


def run(sessions: dict[str, list[Session]], cfg: Config, start: date, end: date, skip: Optional[set] = None):
    """skip: (index, date) pairs not traded (round B2: that index's option expiry days)."""
    real, twin = [], []
    for index, ss in sessions.items():
        for s in ss:
            if start <= s.d <= end and not (skip and (index, s.d) in skip):
                r = run_session(s, cfg, index)
                if r:
                    real.append(r[0])
                    twin.append(r[1])
    order = sorted(range(len(real)), key=lambda k: (real[k].d, real[k].index))
    return [real[k] for k in order], [twin[k] for k in order]


# ---------------------------------------------------------------- costs and metrics

SLIP_ENTRY, SLIP_EXIT, SLIP_STOP = 1.0, 1.0, 2.0


def cost_bps(t: Trade, charges_fn, mult: float = 1.0) -> float:
    slip = SLIP_ENTRY + (SLIP_STOP if t.reason == "stop" else SLIP_EXIT)
    return mult * (charges_fn(t.index, t.entry) + slip)


def pf(xs: list[float]) -> float:
    w = sum(x for x in xs if x > 0)
    l = -sum(x for x in xs if x < 0)
    return w / l if l > 0 else float("inf")


def sharpe_trades(xs: list[float], first: date, last: date) -> float:
    """core/backtest/parser.py convention: per-trade Sharpe annualised by the set's own frequency."""
    if len(xs) < 2:
        return 0.0
    days = max((last - first).days, 1)
    per_year = len(xs) / (days / 365.25)
    sd = statistics.stdev(xs)
    return statistics.mean(xs) / sd * math.sqrt(per_year) if sd > 1e-12 else 0.0


def months_between(a: date, b: date) -> list[str]:
    out, y, m = [], a.year, a.month
    while (y, m) <= (b.year, b.month):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def monthly_returns(trades: list[Trade], nets: list[float], a: date, b: date, n_sleeves: int = 2) -> dict[str, float]:
    """Monthly return of an equal-notional book of one sleeve per index (1x, unlevered): the sum of
    the month's net bps divided by the number of sleeves. Months with no trade are 0."""
    out = {m: 0.0 for m in months_between(a, b)}
    for t, x in zip(trades, nets):
        out[t.d.strftime("%Y-%m")] += x / 1e4 / n_sleeves
    return out


def ann_sharpe_monthly(rs: list[float]) -> float:
    if len(rs) < 3:
        return float("nan")
    sd = statistics.stdev(rs)
    return statistics.mean(rs) / sd * math.sqrt(12) if sd > 0 else float("nan")


def cagr(rs: list[float]) -> float:
    g = 1.0
    for r in rs:
        g *= 1 + r
    return g ** (12 / len(rs)) - 1 if rs else float("nan")
