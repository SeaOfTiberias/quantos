"""Intraday funnel backtest engine (docs/INTRADAY_FUNNEL_PREREG_2026-12-18.md). Pure functions, no I/O.

  exits        the frozen v2 exits on the stock's 5-minute path from the entry bar (stop 0.25 ATR intrabar, the
               0.60 ATR profit-lock trail to entry + 0.50 x peak from the next bar, the Supertrend flip at the next
               open, 15:15 close)
  option fills from Breeze 1-minute bars (only traded minutes exist):
               entry / a next-open exit: the open of the first traded minute inside that 5-minute bar;
               an intrabar stop / the 15:15 exit: the close of the last traded minute inside that 5-minute bar
               (the stock's minute of the stop is not known; fixed 2026-12-18 before any P&L)
  structure    the live watcher's W.pick_spread on entry prices +/- half the bid-ask, at the day's lot
  lot          new-format bhavcopy prints it; old format: the GCD of OI and change in OI (prereg)
  charges      2026 rates (research/st_rsi/round_f.leg_costs): sale pays STT, purchase pays stamp
"""
from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Optional

from core.ops import intraday_watch as W

STOP_ATR, LOCK_AT_ATR, LOCK_SHARE = 0.25, 0.60, 0.50
EOD_BAR = time(15, 10)                         # its close (15:15) is the day's last exit
COST_DATE = date(2026, 4, 1)                   # 2026 charges on every year (prereg)


@dataclass
class Exit:
    i: int                  # index of the 5-minute bar where the exit happens
    reason: str             # stop | trail | flip | eod
    at: str                 # "close" (inside / at the end of bar i) or "open" (at bar i's open)
    stock_px: float


def exits(bars: list, k: int, side: str, atr: float, st: list) -> Exit:
    """bars: the day's 5-minute bars (W.Bar), entry at bars[k].o; st: Supertrend direction per bar (-1 up, +1 down),
    aligned with bars. Checked on each bar from k: stop (intrabar), then the trail update (from the next bar),
    then the flip (exit at the next open), then 15:15."""
    sg = 1 if side == "long" else -1
    entry = bars[k].o
    stop = entry - sg * STOP_ATR * atr
    peak = 0.0
    pending_stop = None
    for i in range(k, len(bars)):
        b = bars[i]
        if pending_stop is not None:
            stop = max(stop, pending_stop) if sg == 1 else min(stop, pending_stop)
            pending_stop = None
        o, adverse = b.o, (b.l if sg == 1 else b.h)
        if sg * (adverse - stop) <= 0:
            px = o if sg * (o - stop) <= 0 else stop
            return Exit(i, "trail" if sg * (stop - entry) > 0 else "stop", "close", px)
        fav = (b.h - entry) if sg == 1 else (entry - b.l)
        peak = max(peak, fav)
        if peak >= LOCK_AT_ATR * atr:
            pending_stop = entry + sg * LOCK_SHARE * peak
        flipped = i > 0 and st[i] == (1 if sg == 1 else -1) and st[i - 1] == (-1 if sg == 1 else 1)
        if b.start.time() >= EOD_BAR:
            return Exit(i, "eod", "close", b.c)
        if flipped and i + 1 < len(bars):
            return Exit(i + 1, "flip", "open", bars[i + 1].o)
    last = len(bars) - 1
    return Exit(last, "eod", "close", bars[last].c)


# ─── option fills ────────────────────────────────────────────────────────────

def _in_bar(rows: list[dict], bar_start: datetime) -> list[dict]:
    end = bar_start + timedelta(minutes=5)
    return [r for r in rows if bar_start <= r["t"] < end]


def fill_open(rows: list[dict], bar_start: datetime) -> Optional[tuple[float, str]]:
    """(price, minute) at the open of the first traded minute inside the 5-minute bar, else None."""
    xs = sorted(_in_bar(rows, bar_start), key=lambda r: r["t"])
    return (xs[0]["o"], xs[0]["t"].strftime("%H:%M")) if xs else None


def fill_close(rows: list[dict], bar_start: datetime) -> Optional[tuple[float, str]]:
    """(price, minute) at the close of the last traded minute inside the bar; else the next traded minute after it
    (an exit always fills; the delay is reported)."""
    xs = sorted(_in_bar(rows, bar_start), key=lambda r: r["t"])
    if xs:
        return xs[-1]["c"], xs[-1]["t"].strftime("%H:%M")
    later = sorted((r for r in rows if r["t"] >= bar_start + timedelta(minutes=5)), key=lambda r: r["t"])
    return (later[0]["o"], later[0]["t"].strftime("%H:%M") + " (late)") if later else None


# ─── contracts ───────────────────────────────────────────────────────────────

def monthly_expiry(expiries: list[date], d: date, min_days: int = 3) -> Optional[date]:
    """The nearest monthly (the last listed expiry of its calendar month) at least `min_days` after d."""
    ex = sorted(set(expiries))
    monthly = [e for e in ex if not any(e2 > e and (e2.year, e2.month) == (e.year, e.month) for e2 in ex)]
    for e in monthly:
        if (e - d).days >= min_days:
            return e
    return None


def candidate_strikes(listed: list[float], side: str, px: float, atr: float) -> list[float]:
    """Listed strikes from the first at/beyond the price out to 1.5 ATR beyond it (the long leg + short candidates)."""
    sg = 1 if side == "long" else -1
    return sorted((k for k in set(listed) if 0 <= sg * (k - px) <= 1.5 * atr), key=lambda k: sg * k)


def lot_gcd(text: str, sym: str) -> Optional[int]:
    """Old-format bhavcopy: the lot = GCD of OPEN_INT and CHG_IN_OI over the stock's futures and options."""
    g = 0
    for r in csv.DictReader(io.StringIO(text)):
        if (r.get("SYMBOL") or "").strip() != sym or (r.get("INSTRUMENT") or "").strip() not in ("FUTSTK", "OPTSTK"):
            continue
        for key in ("OPEN_INT", "CHG_IN_OI"):
            v = abs(int(float(r.get(key) or 0)))
            if v:
                g = math.gcd(g, v)
    return g or None


def lot_new(text: str, sym: str) -> Optional[int]:
    for r in csv.DictReader(io.StringIO(text)):
        if r.get("TckrSymb", "").strip() == sym and r.get("FinInstrmTp") in ("STF", "STO") and r.get("NewBrdLotQty"):
            return int(float(r["NewBrdLotQty"]))
    return None


# ─── the spread trade ────────────────────────────────────────────────────────

def leg_costs(p_open: float, p_close: float, short: bool) -> float:
    """Charges in points per option at 2026 rates (the sale pays STT, the purchase pays stamp)."""
    from research.st_rsi.round_f import leg_costs as lc
    return lc(p_open, p_close, short, COST_DATE)


def choose_spread(entry_px: dict[float, float], side: str, spot: float, atr: float, lot: int, half_spread,
                  cap: float = W.CAP_RS) -> Optional[dict]:
    """entry_px: strike -> traded entry price (first traded minute). The live rule on bid/ask = px -/+ half spread.
    half_spread: a fraction for every strike, or a function strike -> fraction (the calibrated bucket)."""
    hs = half_spread if callable(half_spread) else (lambda k: half_spread)
    right = "CE" if side == "long" else "PE"
    rows = [dict(strike=k, right=right, bid=p * (1 - hs(k)), ask=p * (1 + hs(k)))
            for k, p in entry_px.items() if p and p > 0]
    return W.pick_spread(rows, side, spot, atr, lot, cap)


def spread_pnl(sp: dict, long_in: float, short_in: float, long_out: float, short_out: float, half_spread,
               cost_x: float = 1.0) -> dict:
    """Per share and per lot, net of half the bid-ask on every fill and charges (cost_x scales both).
    half_spread: one fraction for all four fills, or (long in, short in, long out, short out)."""
    hli, hsi, hlo, hso = (half_spread,) * 4 if not isinstance(half_spread, (tuple, list)) else half_spread
    li, si = long_in * (1 + hli * cost_x), short_in * (1 - hsi * cost_x)
    lo, so = long_out * (1 - hlo * cost_x), short_out * (1 + hso * cost_x)
    gross = (lo - li) - (so - si)
    charges = cost_x * (leg_costs(li, lo, False) + leg_costs(si, so, True))
    net = gross - charges
    risk = li - si
    return dict(debit=round(risk, 2), gross=round(gross, 2), charges=round(charges, 3), net=round(net, 2),
                net_rs=round(net * sp["lot"]), risk_rs=round(risk * sp["lot"]), R=round(net / risk, 3) if risk > 0 else None)


def single_pnl(long_in: float, long_out: float, h_in: float, h_out: float, cost_x: float = 1.0) -> dict:
    """One bought option: R = net / the premium paid (its maximum loss)."""
    li, lo = long_in * (1 + h_in * cost_x), long_out * (1 - h_out * cost_x)
    net = (lo - li) - cost_x * leg_costs(li, lo, False)
    return dict(paid=round(li, 2), net=round(net, 2), R=round(net / li, 3) if li > 0 else None)
