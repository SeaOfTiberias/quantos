"""ST-RSI-R1-BB-v2 engine (rules: docs/ST_RSI_R1_BB_V2_PREREG_2026-12-12.md, signed off 2026-12-12).

Indicators are causal and computed on the continuous 5-minute index series across session boundaries,
as TradingView computes them:
  - Supertrend(10, 3): ta.supertrend(3, 10); dir -1 = uptrend ("rising").
  - RSI(14): Wilder (RMA seeded by the SMA of the first 14 changes).
  - Bollinger upper: SMA(20) + 1.0 x population SD(20) of closes.
Daily (from the 5-minute bars of each session): pivot R1 of D-1 = 2P - L, P = (H+L+C)/3; Wilder ATR(14) to D-1.

Timestamps in the CSVs are bar starts (IST). A bar's close is at start + 5 minutes."""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, time
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
IDX5 = ROOT / "data_cache/index_5m"
MIN_SESSION_BARS = 60
SIG_FIRST = time(9, 25)     # bar starts 09:25 .. 13:25 -> closes 09:30 .. 13:30
SIG_LAST = time(13, 25)
EOD_BAR = time(15, 10)      # bar 15:10-15:15; its close is the 15:15 exit


def rma(x: np.ndarray, n: int) -> np.ndarray:
    """Wilder RMA as TradingView ta.rma: seeded with the SMA of the first n valid values."""
    out = np.full(len(x), np.nan)
    valid = np.where(~np.isnan(x))[0]
    if len(valid) < n:
        return out
    s = valid[0]
    out[s + n - 1] = np.mean(x[s:s + n])
    a = 1.0 / n
    for i in range(s + n, len(x)):
        out[i] = a * x[i] + (1 - a) * out[i - 1]
    return out


def true_range(h, l, c) -> np.ndarray:
    pc = np.roll(c, 1)
    tr = np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc)))
    tr[0] = h[0] - l[0]
    return tr


def supertrend_dir(h, l, c, period: int = 10, mult: float = 3.0) -> np.ndarray:
    """TradingView ta.supertrend direction: -1 uptrend, +1 downtrend (nan before ATR exists)."""
    atr = rma(true_range(h, l, c), period)
    src = (h + l) / 2
    n = len(c)
    lower = np.full(n, np.nan)
    upper = np.full(n, np.nan)
    st = np.full(n, np.nan)
    d = np.full(n, np.nan)
    for i in range(n):
        if math.isnan(atr[i]):
            continue
        lb = src[i] - mult * atr[i]
        ub = src[i] + mult * atr[i]
        pl = lower[i - 1] if i > 0 and not math.isnan(lower[i - 1]) else 0.0
        pu = upper[i - 1] if i > 0 and not math.isnan(upper[i - 1]) else 0.0
        lb = lb if (lb > pl or c[i - 1] < pl) else pl
        ub = ub if (ub < pu or c[i - 1] > pu) else pu
        lower[i], upper[i] = lb, ub
        if i == 0 or math.isnan(atr[i - 1]):
            di = 1.0
        elif st[i - 1] == pu:
            di = -1.0 if c[i] > ub else 1.0
        else:
            di = 1.0 if c[i] < lb else -1.0
        d[i] = di
        st[i] = lb if di == -1 else ub
    return d


def rsi(c: np.ndarray, n: int = 14) -> np.ndarray:
    ch = np.diff(c, prepend=np.nan)
    up = rma(np.where(np.isnan(ch), np.nan, np.maximum(ch, 0.0)), n)
    dn = rma(np.where(np.isnan(ch), np.nan, np.maximum(-ch, 0.0)), n)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = 100 - 100 / (1 + up / dn)
    r = np.where(dn == 0, 100.0, r)
    r = np.where(up == 0, 0.0, r)
    return r


def bb_upper(c: np.ndarray, n: int = 20, k: float = 1.0) -> np.ndarray:
    s = pd.Series(c)
    return (s.rolling(n).mean() + k * s.rolling(n).std(ddof=0)).to_numpy()


def load_bars(index: str) -> pd.DataFrame:
    df = pd.read_csv(IDX5 / f"{index}.csv")
    df["ts"] = pd.to_datetime(df["ts_ist"])
    df = df.drop(columns="ts_ist").sort_values("ts").reset_index(drop=True)
    df["d"] = df["ts"].dt.date
    df["t"] = df["ts"].dt.time
    h, l, c = (df[k].to_numpy(float) for k in ("high", "low", "close"))
    df["st_dir"] = supertrend_dir(h, l, c)
    df["rsi"] = rsi(c)
    df["bbu"] = bb_upper(c)
    return df


def daily(df: pd.DataFrame) -> pd.DataFrame:
    """One row per session: OHLC, bar count, and the D-1 values the rule uses (r1, atr)."""
    g = df.groupby("d")
    dd = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
                       "close": g["close"].last(), "nbars": g.size()})
    p = (dd["high"] + dd["low"] + dd["close"]) / 3
    r1 = 2 * p - dd["low"]
    atr = rma(true_range(dd["high"].to_numpy(), dd["low"].to_numpy(), dd["close"].to_numpy()), 14)
    dd["r1"] = r1.shift(1)                      # D-1 pivot R1, used on D
    dd["atr"] = pd.Series(atr, index=dd.index).shift(1)   # Wilder ATR(14) to D-1
    dd["prev_d"] = pd.Series(dd.index, index=dd.index).shift(1)
    return dd


@dataclass
class Signal:
    index: str
    d: date
    i_sig: int          # row of the signal bar
    sig_close: float
    t_sig_close: str


def signals(df: pd.DataFrame, dd: pd.DataFrame, index: str, first: time = SIG_FIRST,
            last: time = SIG_LAST) -> dict[date, Signal]:
    """First qualifying bar per session in [first, last] (bar starts). Session/skip filters are the caller's."""
    r1 = df["d"].map(dd["r1"])
    ok = ((df["st_dir"] == -1) & (df["rsi"] > 70) & (df["close"] > r1) & (df["close"] > df["bbu"])
          & (df["t"] >= first) & (df["t"] <= last))
    out = {}
    for i in np.flatnonzero(ok.to_numpy()):
        d = df.at[i, "d"]
        if d in out:
            continue
        ts = df.at[i, "ts"] + pd.Timedelta(minutes=5)
        out[d] = Signal(index, d, int(i), float(df.at[i, "close"]), ts.strftime("%H:%M"))
    return out


def eod_close(df: pd.DataFrame, d: date, rows: Optional[dict] = None) -> Optional[float]:
    m = df[(df["d"] == d) & (df["t"] == EOD_BAR)] if rows is None else None
    if rows is not None:
        i = rows.get(d)
        return None if i is None else float(df.at[i, "close"])
    return None if m.empty else float(m["close"].iloc[0])
