#!/usr/bin/env python3
"""
Base entry and turnaround (pre-registration docs/BASE_ENTRY_PREREG_2026-11-30.md, signed off
2026-11-30). Arm 1: buy a Stage-2 base inside the base on a volume trigger; H2 splits Arm 1 by
the RSI/CCI/OBV confluence. Arm 2: after a 40% fall, buy the first confirmed CHoCH up.

    python scripts/measure_base_entry.py --check    # funnel and trade counts only, no P&L
    python scripts/measure_base_entry.py --worked   # LAURUSLABS 2026-01..05 and the Arm 2 cases (mechanics only)
    python scripts/measure_base_entry.py            # the full measurement (after sign-off)

Everything at signal bar t uses bars <= t; entries are at the open of t+1. R = entry - initial
stop. Exits: stop (gap at the open), break-even at a close >= +1R, then a trail under the
latest confirmed 3/3 swing low - 0.1 ATR, no target, time exit at the 120th session.
"""

from __future__ import annotations

import argparse
import math
import random
import statistics
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

START, END = date(2018, 2, 1), date(2026, 10, 31)
HALF_SPLIT = date(2022, 7, 1)
TOP_N = 500
T_PASS = 2.5                     # Bonferroni over four claims (amendment 2: Arm 1b)
MIN_MONTH = 3                    # trades per month for a monthly mean
MIN_CONFLUENCE = 100             # H2 testable only with at least this many confluence trades
SEED = 20261130
NOTIONAL = 100_000.0

# Arm 1
SWING_K = 5                      # base high: 5 lower highs each side
BASE_MIN, BASE_LOOKBACK = 20, 252
MAX_DEPTH = 0.22
TIGHT_N, TIGHT_FRAC = 10, 0.50
DRY_FRAC, TRIG_FRAC = 0.85, 1.25
TOP_FRAC = 0.65                  # close in the top 35% of the bar's range
# confluence
RSI_BAND, CCI_BAND, CROSS_GAP = (45.0, 62.0), (-20.0, 100.0), 3
# Arm 2
DD_FRAC, DD_WINDOW, DD_LOOKBACK = 0.60, 60, 252
# exits
STOP_ATR, TRAIL_K, MAX_HOLD = 0.1, 3, 120
CTRL_WINDOW, CTRL_CLEAR, C3_CLEAR = 60, 5, 10


# ---------------------------------------------------------------- indicators (pure)

def sma(x: np.ndarray, n: int) -> np.ndarray:
    s = pd.Series(x).rolling(n, min_periods=n).mean()
    return s.to_numpy(float)


def ema(x: np.ndarray, n: int) -> np.ndarray:
    return pd.Series(x).ewm(span=n, adjust=False, min_periods=n).mean().to_numpy(float)


def wilder(x: np.ndarray, n: int) -> np.ndarray:
    out = np.full(len(x), np.nan)
    v = pd.Series(x)
    first = v.iloc[1:n + 1].mean() if len(x) > n else np.nan
    if len(x) > n:
        out[n] = first
        for i in range(n + 1, len(x)):
            out[i] = (out[i - 1] * (n - 1) + x[i]) / n
    return out


def rsi(c: np.ndarray, n: int = 14) -> np.ndarray:
    d = np.diff(c, prepend=np.nan)
    up, dn = np.where(d > 0, d, 0.0), np.where(d < 0, -d, 0.0)
    au, ad = wilder(up, n), wilder(dn, n)
    with np.errstate(divide="ignore", invalid="ignore"):
        rs = au / ad
        out = 100 - 100 / (1 + rs)
    out[(ad == 0) & ~np.isnan(au)] = 100.0
    return out


def cci(h: np.ndarray, l: np.ndarray, c: np.ndarray, n: int = 34) -> np.ndarray:
    tp = pd.Series((h + l + c) / 3)
    m = tp.rolling(n, min_periods=n).mean()
    md = tp.rolling(n, min_periods=n).apply(lambda w: np.mean(np.abs(w - w.mean())), raw=True)
    return ((tp - m) / (0.015 * md)).to_numpy(float)


def obv(c: np.ndarray, v: np.ndarray) -> np.ndarray:
    s = np.sign(np.diff(c, prepend=c[0]))
    return np.cumsum(s * v)


def atr(h: np.ndarray, l: np.ndarray, c: np.ndarray, n: int = 14) -> np.ndarray:
    pc = np.concatenate([[np.nan], c[:-1]])
    tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)
    tr[0] = h[0] - l[0]
    return wilder(tr, n)


def pivots_high(h: np.ndarray, k: int) -> np.ndarray:
    """Indices i with h[i] above each of the k highs on both sides (confirmed at i + k)."""
    out = []
    for i in range(k, len(h) - k):
        if h[i] > h[i - k:i].max() and h[i] > h[i + 1:i + k + 1].max():
            out.append(i)
    return np.array(out, int)


def pivots_low(l: np.ndarray, k: int) -> np.ndarray:
    out = []
    for i in range(k, len(l) - k):
        if l[i] < l[i - k:i].min() and l[i] < l[i + 1:i + k + 1].min():
            out.append(i)
    return np.array(out, int)


def last_up_cross(a: np.ndarray, b: np.ndarray, t: int) -> Optional[int]:
    """Latest j <= t with a[j] > b[j] and a[j-1] <= b[j-1]."""
    for j in range(t, 0, -1):
        if a[j] > b[j] and a[j - 1] <= b[j - 1]:
            return j
    return None


# ---------------------------------------------------------------- per-stock frame

@dataclass
class Bars:
    sym: str
    d: list
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    v: np.ndarray

    def __post_init__(self):
        self.sma200, self.sma50 = sma(self.c, 200), sma(self.c, 50)
        self.vsma50 = sma(self.v, 50)
        self.atr = atr(self.h, self.l, self.c)
        self.rsi = rsi(self.c)
        self.rsi_ma = sma(self.rsi, 21)
        self.cci = cci(self.h, self.l, self.c)
        self.cci_ma = sma(self.cci, 52)
        self.obv = obv(self.c, self.v)
        self.obv_ema = ema(self.obv, 20)
        self.ph = pivots_high(self.h, SWING_K)
        self.pl = pivots_low(self.l, TRAIL_K)


def from_frame(sym: str, df: pd.DataFrame) -> Bars:
    df = df.dropna(subset=["o", "h", "l", "c"]).reset_index(drop=True)
    return Bars(sym, [pd.Timestamp(x).date() for x in df["date"]], *(df[x].to_numpy(float) for x in ("o", "h", "l", "c")),
                df["vol"].fillna(0).to_numpy(float))


# ---------------------------------------------------------------- Arm 1

def trend_ok(b: Bars, t: int) -> bool:
    return t >= 20 and not np.isnan(b.sma200[t - 20]) and b.c[t] > b.sma200[t] and b.sma200[t] > b.sma200[t - 20]


def base_high(b: Bars, t: int) -> Optional[int]:
    """Amendment 1: the base high is the HIGHEST confirmed 5/5 swing high in the last 252 sessions
    with no close above it since (the most recent one would reset on every lower high inside a VCP)."""
    best = None
    for p in b.ph:
        if p + SWING_K > t:
            break
        if p < t - BASE_LOOKBACK:
            continue
        if b.c[p + 1:t + 1].max(initial=-np.inf) > b.h[p]:
            continue
        if best is None or b.h[p] > b.h[best]:
            best = p
    return best


def arm1_funnel(b: Bars, t: int) -> tuple[str, Optional[dict]]:
    """First rule that fails at t ('setup' if all pass), and the setup."""
    if not trend_ok(b, t):
        return "1 trend", None
    p = base_high(b, t)
    if p is None:
        return "2a no base high", None
    if t - p < BASE_MIN:
        return "2b base < 20 sessions", None
    H, L = b.h[p], b.l[p:t].min()
    if not H > L or (H - L) / H > MAX_DEPTH:
        return "2c depth > 22%", None
    if t < TIGHT_N + 50 or np.isnan(b.vsma50[t - 1]):
        return "0 history", None
    w = slice(t - TIGHT_N, t)
    if b.h[w].max() - b.l[w].min() >= TIGHT_FRAC * (H - L):
        return "3 not tight", None
    if b.v[w].mean() >= DRY_FRAC * b.vsma50[t - 1]:
        return "4 no dry-up", None
    if b.v[t] <= TRIG_FRAC * b.vsma50[t - 1]:
        return "5a trigger volume", None
    if not b.h[t] > b.l[t] or (b.c[t] - b.l[t]) / (b.h[t] - b.l[t]) < TOP_FRAC:
        return "5b close not in top 35%", None
    if b.c[t] > H:
        return "5c closed above the base", None
    stop = b.l[t - TIGHT_N:t + 1].min() - STOP_ATR * b.atr[t]
    return "setup", dict(t=t, base_i=int(p), H=float(H), L=float(L), stop=float(stop), confluence=confluence(b, t))


def arm1b_setup(b: Bars, t: int) -> tuple[str, Optional[dict]]:
    """Amendment 2: trend + base (no tightening or dry-up), close inside the base, and the user's
    confluence turning true on t (true at t, not at t-1). Stop as Arm 1."""
    if not trend_ok(b, t):
        return "1 trend", None
    p = base_high(b, t)
    if p is None:
        return "2a no base high", None
    if t - p < BASE_MIN:
        return "2b base < 20 sessions", None
    H, L = b.h[p], b.l[p:t].min()
    if not H > L or (H - L) / H > MAX_DEPTH:
        return "2c depth > 22%", None
    if b.c[t] > H:
        return "3 closed above the base", None
    if t < TIGHT_N + 1 or not confluence(b, t):
        return "4 no confluence", None
    if confluence(b, t - 1):
        return "5 confluence already on", None
    stop = b.l[t - TIGHT_N:t + 1].min() - STOP_ATR * b.atr[t]
    return "setup", dict(t=t, base_i=int(p), H=float(H), L=float(L), stop=float(stop), confluence=True)


def confluence(b: Bars, t: int) -> bool:
    r, rm, k, km = b.rsi[t], b.rsi_ma[t], b.cci[t], b.cci_ma[t]
    if any(np.isnan(x) for x in (r, rm, k, km, b.obv_ema[t])):
        return False
    if not (r > rm and RSI_BAND[0] <= r <= RSI_BAND[1] and k > km and CCI_BAND[0] <= k <= CCI_BAND[1]):
        return False
    jr, jk = last_up_cross(b.rsi, b.rsi_ma, t), last_up_cross(b.cci, b.cci_ma, t)
    if jr is None or jk is None or abs(jr - jk) > CROSS_GAP:
        return False
    return bool(b.obv[t] > b.obv_ema[t])


# ---------------------------------------------------------------- Arm 2

def drawdown_bar(b: Bars, t: int) -> Optional[int]:
    """Latest d in t-60..t whose low is <= 60% of the highest high of the 252 sessions before d."""
    for d in range(t, max(t - DD_WINDOW, DD_LOOKBACK) - 1, -1):
        if b.l[d] <= DD_FRAC * b.h[d - DD_LOOKBACK:d].max():
            return d
    return None


def choch_up(b: Bars) -> dict:
    """t -> protected (higher-low) bar index, for every CHoCH up in the map's daily structure,
    run once bar by bar (point in time: core/market_map/structure.run)."""
    from core.market_map import structure as st
    df = pd.DataFrame(dict(h=b.h, l=b.l, c=b.c, o=b.o))
    s = st.run(df, st.TF_K["D"])
    return {e["i"]: e["prot_i"] for e in s.events if e["type"] == "CHoCH" and e["direction"] == "up" and "prot_i" in e}


def arm2_setup(b: Bars, t: int, ch: dict) -> tuple[str, Optional[dict]]:
    if t not in ch:
        return "b no CHoCH up", None
    d = drawdown_bar(b, t)
    if d is None:
        return "a no 40% drawdown", None
    pi = ch[t]
    if not b.l[pi] > b.l[max(t - DD_WINDOW, 0):pi].min(initial=np.inf):
        return "c no higher low", None
    if np.isnan(b.sma50[t]) or b.c[t] <= b.sma50[t]:
        return "d close <= SMA50", None
    return "setup", dict(t=t, dd_i=int(d), prot_i=int(pi), stop=float(b.l[pi] - STOP_ATR * b.atr[t]))


# ---------------------------------------------------------------- the trade

@dataclass
class Trade:
    sym: str
    arm: str
    t: int
    entry_date: date
    entry: float
    stop0: float
    exit: float = math.nan
    exit_date: Optional[date] = None
    exit_i: int = -1
    reason: str = ""
    net_r: float = math.nan
    gross_r: float = math.nan
    mfe: float = 0.0
    mae: float = 0.0
    confluence: bool = False
    ctl_of: Optional[int] = None

    @property
    def risk(self) -> float:
        return self.entry - self.stop0


def walk(b: Bars, t: int, stop0: float, arm: str, cost_model) -> Optional[Trade]:
    """Enter at the open of t+1; None if there is no t+1 or it opens at or below the stop."""
    e = t + 1
    if e >= len(b.c) or b.o[e] <= stop0:
        return None
    tr = Trade(b.sym, arm, t, b.d[e], float(b.o[e]), float(stop0))
    R, stop, be = tr.risk, stop0, False
    for k in range(e, len(b.c)):
        o, h, l, c = b.o[k], b.h[k], b.l[k], b.c[k]
        if k > e and o <= stop:
            tr.exit, tr.reason = o, "stop (gap)"
        elif l <= stop:
            tr.exit, tr.reason = stop, ("break-even" if be and stop == tr.entry else ("trail" if be else "stop"))
        tr.mfe = max(tr.mfe, (h - tr.entry) / R)
        tr.mae = min(tr.mae, (l - tr.entry) / R)
        if tr.reason:
            tr.exit_i = k
            break
        if k - e + 1 >= MAX_HOLD:
            tr.exit, tr.reason, tr.exit_i = c, "time", k
            break
        if not be and c >= tr.entry + R:
            be, stop = True, max(stop, tr.entry)
        if be:
            conf = [j for j in b.pl if j + TRAIL_K <= k]
            if conf:
                stop = max(stop, b.l[conf[-1]] - STOP_ATR * b.atr[k])
    if not tr.reason:
        tr.exit, tr.reason, tr.exit_i = b.c[-1], "data end", len(b.c) - 1
    tr.exit_date = b.d[tr.exit_i]
    qty = max(1, int(NOTIONAL // tr.entry))
    cost = cost_model.cost_of(tr.entry, tr.exit, qty, "BUY") / (R * qty)
    tr.gross_r = (tr.exit - tr.entry) / R
    tr.net_r = tr.gross_r - cost
    return tr


# ---------------------------------------------------------------- universe and data

def universe_lookup():
    from scripts.measure_largecap_condor import load_amfi, amfi_list_for, names
    lists = load_amfi()
    top = {k: {s for r, s in v if r <= TOP_N} for k, v in lists.items()}

    def member(sym: str, d: date) -> bool:
        s = top.get(amfi_list_for(d))
        return bool(s) and bool(names(sym) & s)
    member.ever = set().union(*top.values())
    member.names = names
    return member


def load_store(path: Path):
    from core.market_map.l1_store import Store
    from core.market_map.structure import latest_segment
    store = Store(path)

    def get(sym: str) -> Optional[Bars]:
        df, _ = store.adjusted(sym)
        if df is None or len(df) < 300:
            return None
        return from_frame(sym, latest_segment(df))
    return store, get


def idx_window(b: Bars) -> range:
    lo = next((i for i, x in enumerate(b.d) if x >= START), len(b.d))
    hi = next((i for i, x in enumerate(b.d) if x > END), len(b.d))
    return range(max(lo, 1), hi)


# ---------------------------------------------------------------- statistics

def tstat(xs: list) -> float:
    if len(xs) < 3:
        return float("nan")
    sd = statistics.stdev(xs)
    return statistics.mean(xs) / (sd / math.sqrt(len(xs))) if sd > 0 else float("nan")


def monthly(pairs: list) -> list:
    """[(date, value)] -> monthly means of months with >= MIN_MONTH values."""
    by = defaultdict(list)
    for d, v in pairs:
        by[(d.year, d.month)].append(v)
    return [statistics.mean(v) for v in by.values() if len(v) >= MIN_MONTH]


def claim(trades: list, ctl: dict) -> dict:
    """Mean net R (t on monthly means), halves, and excess over the paired controls."""
    xs = [(tr.entry_date, tr.net_r) for tr in trades]
    m = monthly(xs)
    h1 = [v for d, v in xs if d < HALF_SPLIT]
    h2 = [v for d, v in xs if d >= HALF_SPLIT]
    ex = [(tr.entry_date, tr.net_r - ctl[id(tr)].net_r) for tr in trades if id(tr) in ctl]
    me = monthly(ex)
    out = dict(n=len(xs), mean=statistics.mean(v for _, v in xs) if xs else math.nan, t=tstat(m), months=len(m),
               h1=statistics.mean(h1) if h1 else math.nan, h2=statistics.mean(h2) if h2 else math.nan,
               n_ctl=len(ex), excess=statistics.mean(v for _, v in ex) if ex else math.nan, t_excess=tstat(me))
    out["checks"] = {"mean net R > 0, t >= 2.4": out["mean"] > 0 and out["t"] >= T_PASS,
                     "> 0 in both halves": out["h1"] > 0 and out["h2"] > 0,
                     "excess over control > 0, t >= 2.4": out["excess"] > 0 and out["t_excess"] >= T_PASS}
    out["holds"] = all(out["checks"].values())
    return out


def h2_claim(arm1: list) -> dict:
    yes = [tr for tr in arm1 if tr.confluence]
    no = [tr for tr in arm1 if not tr.confluence]
    by = defaultdict(lambda: ([], []))
    for tr in yes:
        by[(tr.entry_date.year, tr.entry_date.month)][0].append(tr.net_r)
    for tr in no:
        by[(tr.entry_date.year, tr.entry_date.month)][1].append(tr.net_r)
    diffs = [(date(y, m_, 1), statistics.mean(a) - statistics.mean(b)) for (y, m_), (a, b) in by.items() if len(a) >= 2 and len(b) >= 2]
    mean_d = (statistics.mean(t.net_r for t in yes) - statistics.mean(t.net_r for t in no)) if yes and no else math.nan
    def half(lo, hi):
        return [t for t in yes if lo <= t.entry_date < hi], [t for t in no if lo <= t.entry_date < hi]
    hd = []
    for lo, hi in ((date(1900, 1, 1), HALF_SPLIT), (HALF_SPLIT, date(2100, 1, 1))):
        a, b_ = half(lo, hi)
        hd.append(statistics.mean(x.net_r for x in a) - statistics.mean(x.net_r for x in b_) if a and b_ else math.nan)
    td = tstat([v for _, v in diffs])
    out = dict(n_yes=len(yes), n_no=len(no), diff=mean_d, t=td, months=len(diffs), h1=hd[0], h2=hd[1])
    if len(yes) < MIN_CONFLUENCE:
        out.update(holds=None, verdict=f"untestable ({len(yes)} confluence trades < {MIN_CONFLUENCE})")
        return out
    out["checks"] = {"difference > 0, t >= 2.4": mean_d > 0 and td >= T_PASS, "> 0 in both halves": hd[0] > 0 and hd[1] > 0}
    out["holds"] = all(out["checks"].values())
    out["verdict"] = "holds" if out["holds"] else "fails"
    return out


# ---------------------------------------------------------------- the run

def scan(symbols: list, get, member, cost_model, want_trades: bool) -> dict:
    rng = random.Random(SEED)
    last_date = {}
    funnel1, funnel2 = Counter(), Counter()
    arm1, arm2, c1, c3 = [], [], {}, {}
    funnel1b, arm1b, c1b, late1b = Counter(), [], {}, {}
    skipped = Counter()
    for n_sym, sym in enumerate(symbols):
        b = get(sym)
        if b is None:
            continue
        win = idx_window(b)
        last_date[sym] = b.d[-1]
        ch = choch_up(b)
        held1 = held2 = held1b = -1
        trig1, mine1, mine2, trig1b, mine1b = [], [], [], [], []
        for t in win:
            if not member(sym, b.d[t]):
                continue
            why, s = arm1_funnel(b, t)
            funnel1[why] += 1
            if s:
                trig1.append(t)
                if t > held1:
                    tr = walk(b, t, s["stop"], "arm1", cost_model) if want_trades else Trade(sym, "arm1", t, b.d[min(t + 1, len(b.d) - 1)], 0, 0)
                    if tr is None:
                        skipped["arm1 open at or below the stop / no next bar"] += 1
                    else:
                        tr.confluence = s["confluence"]
                        arm1.append(tr)
                        mine1.append((tr, s))
                        held1 = tr.exit_i if want_trades else t
            w1b, s1b = arm1b_setup(b, t)
            funnel1b[w1b] += 1
            if s1b:
                trig1b.append(t)
                if t > held1b:
                    tr = walk(b, t, s1b["stop"], "arm1b", cost_model)
                    if tr is None:
                        skipped["arm1b open at or below the stop / no next bar"] += 1
                    else:
                        tr.confluence = True
                        arm1b.append(tr)
                        u = t + LATE                                   # falsification placebo: 10 sessions late
                        if u + 1 < len(b.c):
                            lt = walk(b, u, b.o[u + 1] * (1 - tr.risk / tr.entry), "late1b", cost_model)
                            if lt:
                                late1b[id(tr)] = lt
                        mine1b.append((tr, s1b))
                        held1b = tr.exit_i
            w2, s2 = arm2_setup(b, t, ch)
            funnel2[w2] += 1
            if s2 and t > held2:
                tr = walk(b, t, s2["stop"], "arm2", cost_model) if want_trades else Trade(sym, "arm2", t, b.d[min(t + 1, len(b.d) - 1)], 0, 0)
                if tr is None:
                    skipped["arm2 open at or below the stop / no next bar"] += 1
                else:
                    arm2.append(tr)
                    mine2.append((tr, s2))
                    held2 = tr.exit_i if want_trades else t
        if not want_trades:
            continue
        # C1: same stock, +-60 sessions, trend rule, no Arm 1 trigger within 5, outside held Arm 1 trades
        spans = [(tr.t + 1, tr.exit_i) for tr, _ in mine1]
        for tr, s in mine1:
            pool = [u for u in range(tr.t - CTRL_WINDOW, tr.t + CTRL_WINDOW + 1)
                    if u in win and u + 1 < len(b.c) and member(sym, b.d[u]) and trend_ok(b, u)
                    and all(abs(u - x) > CTRL_CLEAR for x in trig1) and not any(a <= u <= z for a, z in spans)]
            if pool:
                u = rng.choice(pool)
                frac = tr.risk / tr.entry
                ct = walk(b, u, b.o[u + 1] * (1 - frac), "c1", cost_model)
                if ct:
                    c1[id(tr)] = ct
        spans_b = [(tr.t + 1, tr.exit_i) for tr, _ in mine1b]
        for tr, s in mine1b:
            pool = [u for u in range(tr.t - CTRL_WINDOW, tr.t + CTRL_WINDOW + 1)
                    if u in win and u + 1 < len(b.c) and member(sym, b.d[u]) and trend_ok(b, u)
                    and all(abs(u - x) > CTRL_CLEAR for x in trig1b) and not any(a <= u <= z for a, z in spans_b)]
            if pool:
                u = rng.choice(pool)
                ct = walk(b, u, b.o[u + 1] * (1 - tr.risk / tr.entry), "c1b", cost_model)
                if ct:
                    c1b[id(tr)] = ct
        # C3: same stock, within 60 sessions of the drawdown bar, C > SMA50, no CHoCH up within 10
        for tr, s in mine2:
            d = s["dd_i"]
            pool = [u for u in range(d - CTRL_WINDOW, d + CTRL_WINDOW + 1)
                    if u in win and u != tr.t and u + 1 < len(b.c) and not np.isnan(b.sma50[u]) and b.c[u] > b.sma50[u]
                    and all(abs(u - x) > C3_CLEAR for x in ch)]
            if pool:
                u = rng.choice(pool)
                frac = tr.risk / tr.entry
                ct = walk(b, u, b.o[u + 1] * (1 - frac), "c3", cost_model)
                if ct:
                    c3[id(tr)] = ct
        if n_sym % 200 == 0:
            print(f"  {n_sym}/{len(symbols)} {sym}: arm1 {len(arm1)} arm2 {len(arm2)}", file=sys.stderr, flush=True)
    return dict(funnel1=funnel1, funnel2=funnel2, arm1=arm1, arm2=arm2, c1=c1, c3=c3, skipped=skipped,
                funnel1b=funnel1b, arm1b=arm1b, c1b=c1b, late1b=late1b, last_date=last_date)


LATE, BOOT_N = 10, 10_000


def boot_ci(xs: list, n: int = BOOT_N, seed: int = SEED) -> tuple:
    rng = random.Random(seed)
    ms = sorted(statistics.mean(rng.choices(xs, k=len(xs))) for _ in range(n))
    return ms[int(0.025 * n)], ms[int(0.975 * n) - 1]


def monthly_dated(pairs: list) -> list:
    by = defaultdict(list)
    for d, v in pairs:
        by[(d.year, d.month)].append(v)
    return [(date(y, m_, 1), statistics.mean(v)) for (y, m_), v in sorted(by.items()) if len(v) >= MIN_MONTH]


def falsify_report(r: dict, member) -> list:
    ts = r["arm1b"]
    mm = monthly_dated([(t.entry_date, t.net_r) for t in ts])
    me = monthly_dated([(t.entry_date, t.net_r - r["c1b"][id(t)].net_r) for t in ts if id(t) in r["c1b"]])
    lo, hi = boot_ci([v for _, v in mm])
    elo, ehi = boot_ci([v for _, v in me])
    out = ["## Falsification checks (Arm 1b / H4)", "",
           f"1. Bootstrap of monthly means ({BOOT_N:,}, seed {SEED}): net R {statistics.mean(v for _, v in mm):+.3f}, 95% [{lo:+.3f}, {hi:+.3f}] "
           f"({len(mm)} months); excess {statistics.mean(v for _, v in me):+.3f}, 95% [{elo:+.3f}, {ehi:+.3f}].", "",
           "2. Leave one year out (monthly means):", "", "| Year left out | Net R | t | Excess R | t |", "|---|---|---|---|---|"]
    for y in sorted({d.year for d, _ in mm}):
        a = [v for d, v in mm if d.year != y]
        e = [v for d, v in me if d.year != y]
        out.append(f"| {y} | {statistics.mean(a):+.3f} | {tstat(a):.2f} | {statistics.mean(e):+.3f} | {tstat(e):.2f} |")
    late = [(t, r["late1b"][id(t)]) for t in ts if id(t) in r["late1b"]]
    lm = monthly_dated([(lt.entry_date, lt.net_r) for _, lt in late])
    out += ["", f"3. Late-entry placebo (same setups, entered {LATE} sessions later, same % stop, same exits): {len(late)} trades, "
            f"net R {statistics.mean(lt.net_r for _, lt in late):+.3f}, t {tstat([v for _, v in lm]):.2f} "
            f"(the same setups on time: {statistics.mean(t.net_r for t, _ in late):+.3f}).", ""]
    rec = [t for t in ts if t.entry_date >= date(2024, 1, 1)]
    rm = monthly_dated([(t.entry_date, t.net_r) for t in rec])
    rc = [r["c1b"][id(t)].net_r for t in rec if id(t) in r["c1b"]]
    out += [f"4. 2024-01 onwards: {len(rec)} trades, net R {statistics.mean(t.net_r for t in rec):+.3f}, t {tstat([v for _, v in rm]):.2f}; "
            f"control {statistics.mean(rc):+.3f}.", ""]
    gone = {s for s, d in r["last_date"].items() if d < date(2026, 10, 1)}
    later = {s for s in r["last_date"] if not member(s, date(2026, 10, 1))}
    g = [t for t in ts if t.sym in gone]
    lt_ = [t for t in ts if t.sym in later]
    rest = [t for t in ts if t.sym not in later]
    out += [f"5. Survivorship: {len(g)} trades ({len(g) / len(ts):.1%}) on stocks whose bars end before 2026-10-01; "
            f"{len(lt_)} ({len(lt_) / len(ts):.1%}) on stocks outside the top 500 in force on 2026-10-01, net R "
            f"{statistics.mean(t.net_r for t in lt_) if lt_ else float('nan'):+.3f} vs {statistics.mean(t.net_r for t in rest):+.3f} for the rest."]
    return out


def check_report(r: dict) -> list:
    out = ["## Data check (counts only, no P&L)", "", "Arm 1 funnel (universe bars in the window, first rule that fails):", ""]
    out += [f"- {k}: {v}" for k, v in sorted(r["funnel1"].items())]
    out += ["", "Arm 1b (universe bars, first rule that fails):", ""] + [f"- {k}: {v}" for k, v in sorted(r["funnel1b"].items())]
    out += ["", "Arm 2 (universe bars, first rule that fails):", ""] + [f"- {k}: {v}" for k, v in sorted(r["funnel2"].items())]
    for arm in ("arm1", "arm1b", "arm2"):
        yrs = Counter(tr.entry_date.year for tr in r[arm])
        out += ["", f"{arm}: {len(r[arm])} trades; by year " + ", ".join(f"{y} {n}" for y, n in sorted(yrs.items()))]
    conf = sum(tr.confluence for tr in r["arm1"])
    out += [f"Arm 1 with confluence: {conf} ({'testable' if conf >= MIN_CONFLUENCE else 'H2 UNTESTABLE'}, needs {MIN_CONFLUENCE})",
            f"Controls matched: C1 {len(r['c1'])}, C1b {len(r['c1b'])}, C3 {len(r['c3'])}"] + [f"- skipped: {k}: {v}" for k, v in r["skipped"].items()]
    return out


def full_report(r: dict) -> list:
    v1, v3, v2 = claim(r["arm1"], r["c1"]), claim(r["arm2"], r["c3"]), h2_claim(r["arm1"])
    v4 = claim(r["arm1b"], r["c1b"])
    out = ["## Verdict", "", repr(dict(H1=v1)), repr(dict(H2=v2)), repr(dict(H3=v3)), repr(dict(H4=v4)), "",
           "| Claim | n | Mean net R | t (monthly) | H1 | H2 | Excess | t | Holds |", "|---|---|---|---|---|---|---|---|---|"]
    for name, v in (("H1 Arm 1 base", v1), ("H3 Arm 2 turnaround", v3), ("H4 Arm 1b base + confluence trigger", v4)):
        out.append(f"| {name} | {v['n']} | {v['mean']:+.3f} | {v['t']:.2f} | {v['h1']:+.3f} | {v['h2']:+.3f} | "
                   f"{v['excess']:+.3f} ({v['n_ctl']}) | {v['t_excess']:.2f} | {'yes' if v['holds'] else 'no'} |")
    out.append(f"| H2 confluence adds | {v2['n_yes']} vs {v2['n_no']} | diff {v2['diff']:+.3f} | {v2['t']:.2f} | "
               f"{v2['h1']:+.3f} | {v2['h2']:+.3f} | - | - | {v2['verdict']} |")
    out += ["", "## Reported, not scored", ""]
    for arm in ("arm1", "arm1b", "arm2"):
        ts = r[arm]
        if not ts:
            continue
        win = [t.net_r for t in ts if t.net_r > 0]
        los = [t.net_r for t in ts if t.net_r <= 0]
        yrs = defaultdict(list)
        for t in ts:
            yrs[t.entry_date.year].append(t.net_r)
        ctl = {"arm1": r["c1"], "arm1b": r["c1b"], "arm2": r["c3"]}[arm]
        cy = defaultdict(list)
        for t in ts:
            if id(t) in ctl:
                cy[t.entry_date.year].append(ctl[id(t)].net_r)
        out += [f"### {arm}", "",
                f"Trades {len(ts)}; win rate {len(win) / len(ts):.1%}; mean win {statistics.mean(win) if win else 0:+.2f}R, "
                f"mean loss {statistics.mean(los) if los else 0:+.2f}R; median hold "
                f"{statistics.median([(t.exit_i - t.t - 1) for t in ts]):.0f} sessions; reached +1R {sum(t.mfe >= 1 for t in ts) / len(ts):.1%}; "
                f"mean MFE {statistics.mean(t.mfe for t in ts):+.2f}R, MAE {statistics.mean(t.mae for t in ts):+.2f}R.",
                "Exits: " + ", ".join(f"{k} {v}" for k, v in Counter(t.reason for t in ts).most_common()), "",
                "| Year | Trades | Net R | Control net R |", "|---|---|---|---|"]
        for y in sorted(yrs):
            out.append(f"| {y} | {len(yrs[y])} | {statistics.mean(yrs[y]):+.3f} | "
                       f"{(statistics.mean(cy[y]) if cy[y] else math.nan):+.3f} |")
        out += ["", "10 worst: " + ", ".join(f"{t.sym} {t.entry_date} {t.net_r:+.2f}R" for t in sorted(ts, key=lambda x: x.net_r)[:10]), ""]
    return out


def worked(get) -> list:
    out = ["## Worked cases (mechanics only, no outcomes)", "", "### LAURUSLABS 2026-01-01 .. 2026-05-31 (Arm 1 funnel per bar)", ""]
    b = get("LAURUSLABS")
    if b:
        for t, d in enumerate(b.d):
            if date(2026, 1, 1) <= d <= date(2026, 5, 31):
                why, s = arm1_funnel(b, t)
                extra = ""
                if s:
                    extra = (f" base high {s['H']:.2f} ({b.d[s['base_i']]}), low {s['L']:.2f}, stop {s['stop']:.2f}, "
                             f"confluence {s['confluence']}")
                else:
                    p = base_high(b, t) if trend_ok(b, t) else None
                    if p is not None:
                        extra = f" (base high {b.h[p]:.2f} on {b.d[p]})"
                w1b, s1b = arm1b_setup(b, t)
                extra += f" | Arm 1b: {w1b}" + (f" stop {s1b['stop']:.2f}" if s1b else "")
                out.append(f"- {d} C {b.c[t]:.2f} RSI {b.rsi[t]:.1f}/{b.rsi_ma[t]:.1f} CCI {b.cci[t]:.0f}/{b.cci_ma[t]:.0f}: {why}{extra}")
    for sym in ("DEEPAKNTR", "AURIONPRO", "TEJASNET", "EPACK"):
        out += ["", f"### {sym} (Arm 2 setups 2018-02 .. 2026-10)", ""]
        b = get(sym)
        if b is None:
            out.append("- not in the store")
            continue
        ch = choch_up(b)
        n = 0
        for t in idx_window(b):
            why, s = arm2_setup(b, t, ch)
            if s:
                n += 1
                out.append(f"- signal {b.d[t]} C {b.c[t]:.2f}: drawdown low {b.l[s['dd_i']]:.2f} on {b.d[s['dd_i']]}, "
                           f"higher low {b.l[s['prot_i']]:.2f} on {b.d[s['prot_i']]}, stop {s['stop']:.2f}, "
                           f"entry next open {b.o[t + 1] if t + 1 < len(b.o) else float('nan'):.2f}")
        if not n:
            out.append("- no Arm 2 setup in the window")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--worked", action="store_true")
    ap.add_argument("--falsify", action="store_true", help="Arm 1b falsification checks (results doc)")
    ap.add_argument("--store", type=Path, default=Path("data_cache/l1_store"))
    a = ap.parse_args(argv)
    store, get = load_store(a.store)
    if a.worked:
        sys.stdout.buffer.write(("\n".join(worked(get)) + "\n").encode("utf-8"))
        return 0
    from scripts.backtest_darvas_box_width import STRESSED_COST_MODEL
    member = universe_lookup()
    syms = sorted(x for x in store.symbols() if member.names(x) & member.ever)
    print(f"{len(syms)} store symbols ever in an AMFI top {TOP_N}", file=sys.stderr, flush=True)
    r = scan(syms, get, member, STRESSED_COST_MODEL, want_trades=True)
    if a.falsify:
        out = [repr(dict(H4=claim(r["arm1b"], r["c1b"])))] + falsify_report(r, member)
        sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
        return 0
    out = check_report(r)
    if not a.check:
        out += [""] + full_report(r)
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
