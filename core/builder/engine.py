"""Builder backtest engine (docs/BUILDER_PLAN_2026-12-13.md). Deterministic; money figures have unit tests.

Conventions (as ST-RSI rounds C/F, which the acceptance tests reproduce exactly):
- Bars are index bars of the spec's timeframe; indicators run on the continuous series across sessions.
- Daily values (pivots, CPR, previous H/L/C, daily ATR(14)) come from the same bars, previous session.
- A signal is a bar close inside the entry window; entries need a close after the previous exit (re-entry).
- Exits, checked on each later bar: index stop (intrabar, on the low/high), the Exit When conditions (on the
  close), square-off (the bar that closes at the square-off time).
- Options: fill at the open of the 1-minute option bar starting at the signal / exit close (within 3 minutes);
  a stop exit fills one minute into the stop bar. Premium SL/TP are checked on the option's 1-minute bars.
  Costs: 2026 charges (the sale pays STT, the purchase stamp) + the p75 recorded half-spread on both sides.
- Futures (5m only): fill at the futures open of the bar starting at the signal / exit close; square-off at that
  bar's close; costs 2026 futures charges + 1 bp in, 1 bp out, 2 bps on stops.
- P&L in points per unit; trade net in bps of index = sum(leg net points x lots) / index at entry x 1e4."""
from __future__ import annotations

import bisect
import json
import math
import random
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

from core.builder.spec import Leg, Spec
from research.st_rsi import engine as E

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data_cache"
STEP = {"NIFTY": 50, "BANKNIFTY": 100}
LOT_2026 = {"NIFTY": 65, "BANKNIFTY": 30}
HALF = {("NIFTY", True): 0.0033 / 2, ("NIFTY", False): 0.0025 / 2,
        ("BANKNIFTY", True): 0.0047 / 2, ("BANKNIFTY", False): 0.0033 / 2}
SPREAD_FLOOR = 0.05
STAMP_BUY = 0.00003
COST_DATE = date(2026, 4, 1)
MIN_BARS = {3: 100, 5: 60}
FUT_SLIP_IN, FUT_SLIP_OUT, FUT_SLIP_STOP = 1.0, 1.0, 2.0
IS_END, SEEN_START = date(2023, 12, 31), date(2024, 1, 1)
SEEDS, SEED0 = 200, 20261213
BASE_TRIALS = 443          # ST-RSI rounds to round G (347 to round F + 96, docs/ST_RSI_ROUND_G_RESULTS_2026-12-13.md)


# ---------------------------------------------------------------- indicators

def supertrend(h, l, c, period: int, mult: float):
    """TradingView ta.supertrend: (direction -1 up / +1 down, line)."""
    atr = E.rma(E.true_range(h, l, c), period)
    src = (h + l) / 2
    n = len(c)
    lower = np.full(n, np.nan); upper = np.full(n, np.nan); line = np.full(n, np.nan); d = np.full(n, np.nan)
    for i in range(n):
        if math.isnan(atr[i]):
            continue
        lb, ub = src[i] - mult * atr[i], src[i] + mult * atr[i]
        pl = lower[i - 1] if i > 0 and not math.isnan(lower[i - 1]) else 0.0
        pu = upper[i - 1] if i > 0 and not math.isnan(upper[i - 1]) else 0.0
        lb = lb if (lb > pl or c[i - 1] < pl) else pl
        ub = ub if (ub < pu or c[i - 1] > pu) else pu
        lower[i], upper[i] = lb, ub
        if i == 0 or math.isnan(atr[i - 1]):
            di = 1.0
        elif line[i - 1] == pu:
            di = -1.0 if c[i] > ub else 1.0
        else:
            di = 1.0 if c[i] < lb else -1.0
        d[i] = di
        line[i] = lb if di == -1 else ub
    return d, line


def _ema(c, n):
    return pd.Series(c).ewm(span=n, adjust=False).mean().to_numpy()


# ---------------------------------------------------------------- market data

@dataclass
class Market:
    """One underlying at one timeframe: bars, per-day rows, daily values, expiries."""
    name: str
    tf: int
    ts: list
    d: list
    t: list
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    rows: dict
    dd: pd.DataFrame
    kept: list
    cur_exps: dict          # day -> sorted listed expiries >= day (from the D-1 bhavcopy)

    def close_dt(self, i):
        return self.ts[i] + timedelta(minutes=self.tf)


def load_market(name: str, tf: int, fo: dict, start: date, end: date, square_off: time = time(15, 15),
                bars_csv: Optional[Path] = None) -> Market:
    from core.builder.store import bars_path
    df = pd.read_csv(bars_csv or bars_path(f"index_{tf}m", name))
    df["ts"] = pd.to_datetime(df["ts_ist"])
    df = df.drop(columns="ts_ist").sort_values("ts").reset_index(drop=True)
    df["d"] = df["ts"].dt.date
    df["t"] = df["ts"].dt.time
    g = df.groupby("d")
    dd = pd.DataFrame({"high": g["high"].max(), "low": g["low"].min(), "close": g["close"].last(), "nbars": g.size()})
    atr = E.rma(E.true_range(dd["high"].to_numpy(), dd["low"].to_numpy(), dd["close"].to_numpy()), 14)
    dd["atr"] = atr
    dd["sma20"] = dd["close"].rolling(20).mean()
    prev = dd[["high", "low", "close", "atr", "sma20"]].shift(1).add_prefix("p_")
    dd = dd.join(prev)
    dd["prev_d"] = pd.Series(dd.index, index=dd.index).shift(1)
    rows = defaultdict(list)
    for i, d in enumerate(df["d"].tolist()):
        rows[d].append(i)
    m = Market(name, tf, df["ts"].tolist(), df["d"].tolist(), df["t"].tolist(), df["open"].to_numpy(float),
               df["high"].to_numpy(float), df["low"].to_numpy(float), df["close"].to_numpy(float), rows, dd, [], {})
    fo_days = sorted(fo)
    for d, r in dd.iterrows():
        if not (start <= d <= end) or r["nbars"] < MIN_BARS[tf] or pd.isna(r["p_atr"]) or pd.isna(r["p_sma20"]):
            continue
        j = bisect.bisect_left(fo_days, d) - 1
        if j < 0 or fo_days[j] != r["prev_d"] or name not in fo[fo_days[j]]:
            continue
        xs = sorted(x for x in fo[fo_days[j]][name].expiries if x >= d)
        if not xs:
            continue
        sq = _back(square_off, tf)
        if not any(m.t[i] == sq for i in rows[d]):
            continue
        m.cur_exps[d] = xs
        m.kept.append(d)
    return m


def operands(m: Market, spec: Spec) -> dict:
    """name -> array over all bars, for every operand the spec can use."""
    ops = {"open": m.o, "high": m.h, "low": m.l, "close": m.c}
    for name, ind in spec.indicators.items():
        typ, p = ind["type"], int(ind["period"])
        if typ == "supertrend":
            dr, line = supertrend(m.h, m.l, m.c, p, float(ind["mult"]))
            ops[name], ops[f"{name}.dir"] = line, -dr            # +1 up, -1 down
        elif typ == "rsi":
            ops[name] = E.rsi(m.c, p)
        elif typ == "bb":
            s = pd.Series(m.c)
            mid, sd = s.rolling(p).mean().to_numpy(), s.rolling(p).std(ddof=0).to_numpy()
            k = float(ind["mult"])
            ops[f"{name}.upper"], ops[f"{name}.mid"], ops[f"{name}.lower"] = mid + k * sd, mid, mid - k * sd
        elif typ == "ema":
            ops[name] = _ema(m.c, p)
        elif typ == "sma":
            ops[name] = pd.Series(m.c).rolling(p).mean().to_numpy()
        elif typ == "atr":
            ops[name] = E.rma(E.true_range(m.h, m.l, m.c), p)
    dd = m.dd
    P = (dd["p_high"] + dd["p_low"] + dd["p_close"]) / 3
    rng = dd["p_high"] - dd["p_low"]
    bc = (dd["p_high"] + dd["p_low"]) / 2
    daily = {"pivot.p": P, "pivot.r1": 2 * P - dd["p_low"], "pivot.s1": 2 * P - dd["p_high"],
             "pivot.r2": P + rng, "pivot.s2": P - rng, "pivot.r3": dd["p_high"] + 2 * (P - dd["p_low"]),
             "pivot.s3": dd["p_low"] - 2 * (dd["p_high"] - P), "cpr.tc": 2 * P - bc, "cpr.bc": bc,
             "prev.high": dd["p_high"], "prev.low": dd["p_low"], "prev.close": dd["p_close"], "daily_atr": dd["p_atr"]}
    days = pd.Series(m.d)
    for k, s in daily.items():
        ops[k] = days.map(s.to_dict()).to_numpy(float)
    return ops


def evaluate(group, ops: dict, n: int) -> np.ndarray:
    """Boolean array over all bars for a condition group (NaN compares False)."""
    if isinstance(group, dict):
        key, items = next(iter(group.items()))
        parts = [evaluate(it, ops, n) for it in items]
        out = parts[0].copy()
        for p in parts[1:]:
            out = (out & p) if key == "all" else (out | p)
        return out
    a, op, b = group
    va = np.full(n, float(a)) if isinstance(a, (int, float)) else ops[a]
    vb = np.full(n, float(b)) if isinstance(b, (int, float)) else ops[b]
    with np.errstate(invalid="ignore"):
        if op == ">":
            return va > vb
        if op == "<":
            return va < vb
        if op == ">=":
            return va >= vb
        if op == "<=":
            return va <= vb
        pa, pb = np.roll(va, 1), np.roll(vb, 1)
        pa[0] = pb[0] = np.nan
        if op == "crosses_above":
            return (va > vb) & (pa <= pb)
        return (va < vb) & (pa >= pb)


# ---------------------------------------------------------------- trades (index side)

@dataclass
class Sig:
    d: date
    n_in_day: int
    i: int                  # signal row
    k: int                  # exit row
    reason: str             # stop / exit / square_off
    idx_out: float


def _back(t: time, minutes: int) -> time:
    return (datetime(2000, 1, 1, t.hour, t.minute) - timedelta(minutes=minutes)).time()


def day_ok(m: Market, spec: Spec, d: date) -> bool:
    is_exp = m.cur_exps[d][0] == d
    return not ((spec.days == "expiry_only" and not is_exp) or (spec.days == "skip_expiry" and is_exp))


def exit_from(m: Market, spec: Spec, ex: np.ndarray, d: date, i: int):
    """(row, reason, index exit) after a signal at row i."""
    sq = _back(spec.square_off, m.tf)
    sgn = spec.legs[0].sign
    stop, why = None, "stop"
    atr = m.dd.at[d, "p_atr"]
    if spec.index_stop_atr:
        stop = m.c[i] - sgn * spec.index_stop_atr * atr
    peak = 0.0                                     # best index move in favour since entry, from bar highs/lows
    for k in m.rows[d]:
        if k <= i:
            continue
        if stop is not None and ((sgn > 0 and m.l[k] <= stop) or (sgn < 0 and m.h[k] >= stop)):
            return k, why, (min(m.o[k], stop) if sgn > 0 else max(m.o[k], stop))
        if ex[k]:
            return k, "exit", m.c[k]
        if m.t[k] == sq:
            return k, "square_off", m.c[k]
        if spec.index_trail:                       # tightened after this bar: active from the next one
            peak = max(peak, (m.h[k] - m.c[i]) if sgn > 0 else (m.c[i] - m.l[k]))
            trig, keep = spec.index_trail
            if peak >= trig * atr:
                t = m.c[i] + sgn * keep * peak
                if stop is None or (sgn > 0 and t > stop) or (sgn < 0 and t < stop):
                    stop, why = t, "trail"
    k = m.rows[d][-1]
    return k, "square_off", m.c[k]


def signals(m: Market, spec: Spec, ops: Optional[dict] = None) -> list[Sig]:
    ops = ops or operands(m, spec)
    n = len(m.c)
    en, ex = evaluate(spec.entry, ops, n), evaluate(spec.exit, ops, n)
    first, last = _back(spec.first, m.tf), _back(spec.last, m.tf)
    out = []
    for d in m.kept:
        if not day_ok(m, spec, d):
            continue
        after, j = -1, 0
        for i in m.rows[d]:
            if i <= after or not (first <= m.t[i] <= last) or not en[i]:
                continue
            k, why, px = exit_from(m, spec, ex, d, i)
            j += 1
            out.append(Sig(d, j, i, k, why, px))
            if j == spec.max_trades_per_day:
                break
            after = k
    return out


# ---------------------------------------------------------------- legs (prices)

def opt_open(bars: dict, dt: datetime):
    """Open of the 1-minute option bar starting at dt, or the next one within 3 minutes."""
    for k in range(4):
        b = bars.get((dt + timedelta(minutes=k)).strftime("%H:%M"))
        if b:
            return float(b[1]), (dt + timedelta(minutes=k)).strftime("%H:%M")
    return None, None


def option_charges(sell_px: float, buy_px: float) -> float:
    """2026 charges per unit for one round trip: the sale pays STT; the purchase pays stamp, not STT."""
    from core.options.vrp.costs import entry_leg_cost
    s, b = entry_leg_cost(sell_px, COST_DATE), entry_leg_cost(buy_px, COST_DATE)
    return s.total + (b.total - b.stt) + STAMP_BUY * buy_px


def choose_expiry(xs: list, how: str) -> Optional[date]:
    if how == "current":
        return xs[0]
    if how == "next":
        return xs[1] if len(xs) > 1 else None
    last_in_month = {}
    for x in xs:
        last_in_month[(x.year, x.month)] = max(last_in_month.get((x.year, x.month), x), x)
    mon = sorted(set(last_in_month.values()))
    return mon[0] if mon else None


def leg_key(m: Market, s: Sig, leg: Leg):
    x = choose_expiry(m.cur_exps[s.d], leg.expiry)
    if x is None:
        return None
    st = STEP[m.name]
    k = int(round(m.c[s.i] / st) * st) + leg.strike_offset * st
    return (m.name, s.d.isoformat(), x.isoformat(), k, leg.right)


def _premium_path(bars: dict, leg: Leg, p0: float, m0: str, m_exit: str):
    """First premium SL/TP touch strictly before the exit minute: (price, 'sl'|'tsl'|'tp', minute) or None.
    With trail_pct (X, Y): after each minute, every full X% the premium has moved in favour (best high for a buy,
    best low for a sell) moves the SL Y% of the entry premium in favour; it never loosens."""
    if not (leg.sl_pct or leg.tp_pct):
        return None
    sell = leg.action == "sell"
    sl = None if not leg.sl_pct else (p0 * (1 + leg.sl_pct / 100) if sell else p0 * (1 - leg.sl_pct / 100))
    tp = None if not leg.tp_pct else (p0 * (1 - leg.tp_pct / 100) if sell else p0 * (1 + leg.tp_pct / 100))
    best, steps = p0, 0
    for mn in sorted(k for k in bars if m0 <= k < m_exit):
        _, o, h, l, c = bars[mn][:5]
        o, h, l = float(o), float(h), float(l)
        tag = "tsl" if steps else "sl"
        if mn != m0 and sl is not None and ((not sell and o <= sl) or (sell and o >= sl)):
            return o, tag, mn
        if sl is not None and ((not sell and l <= sl) or (sell and h >= sl)):
            return sl, tag, mn
        if mn != m0 and tp is not None and ((not sell and o >= tp) or (sell and o <= tp)):
            return o, "tp", mn
        if tp is not None and ((not sell and h >= tp) or (sell and l <= tp)):
            return tp, "tp", mn
        if leg.trail_pct:
            x, y = leg.trail_pct
            best = min(best, l) if sell else max(best, h)
            n = int(((p0 - best) if sell else (best - p0)) / p0 * 100 / x + 1e-9)
            if n > steps:
                steps = n
                sl = p0 * (1 + (leg.sl_pct - n * y) / 100) if sell else p0 * (1 - (leg.sl_pct - n * y) / 100)
    return None


@dataclass
class LegFill:
    leg: int
    contract: str
    p0: float
    p1: float
    exit_how: str
    gross_pts: float
    cost_pts: float
    spread_pts: float
    lots: int

    @property
    def net_pts(self):
        return self.gross_pts - self.cost_pts


def price_option(m: Market, s: Sig, li: int, leg: Leg, opts: dict):
    key = leg_key(m, s, leg)
    if key is None or key not in opts:
        return None, ("not fetched", key)
    strike, bars = opts[key]
    if not bars:
        return None, ("no option data", key)
    t_in = m.close_dt(s.i)
    t_out = m.ts[s.k] + timedelta(minutes=1) if s.reason in ("stop", "trail") else m.close_dt(s.k)
    p0, m0 = opt_open(bars, t_in)
    p1, m1 = opt_open(bars, t_out)
    if p0 is None or p1 is None:
        return None, ("minute missing", key)
    how = s.reason
    hit = _premium_path(bars, leg, p0, m0, m1)
    if hit:
        p1, how = hit[0], hit[1]
    x = date.fromisoformat(key[2])
    h = HALF[(m.name, x == s.d)]
    spread = max(h * p0, SPREAD_FLOOR) + max(h * p1, SPREAD_FLOOR)
    if leg.action == "buy":
        gross, ch = p1 - p0, option_charges(p1, p0)
    else:
        gross, ch = p0 - p1, option_charges(p0, p1)
    return LegFill(li, f"{m.name} {x:%d%b%y} {strike} {leg.right}", p0, p1, how, gross, ch + spread, spread, leg.lots), None


def futures_charges_bps(px: float, name: str) -> float:
    from scripts.measure_overnight_futures import round_trip_bps
    return round_trip_bps(round(px / 50) * 50, LOT_2026[name], COST_DATE, 0.0)


def price_future(m: Market, s: Sig, li: int, leg: Leg, fut: dict):
    t_in = m.close_dt(s.i)
    b0 = fut.get(t_in)
    if b0 is None:
        return None, ("no futures bar", (m.name, s.d.isoformat(), t_in.strftime("%H:%M")))
    p0 = b0[0]
    if s.reason == "square_off":
        bk = fut.get(m.ts[s.k])
        p1 = bk[3] if bk else None
    elif s.reason in ("stop", "trail"):
        bk = fut.get(m.ts[s.k])
        target = p0 + (s.idx_out - m.c[s.i])
        p1 = None if bk is None else (min(bk[0], target) if leg.sign > 0 else max(bk[0], target))
    else:
        bk = fut.get(m.close_dt(s.k))
        p1 = bk[0] if bk else None
    if p1 is None:
        return None, ("no futures bar", (m.name, s.d.isoformat(), "exit"))
    gross = (p1 - p0) if leg.action == "buy" else (p0 - p1)
    slip = FUT_SLIP_IN + (FUT_SLIP_STOP if s.reason in ("stop", "trail") else FUT_SLIP_OUT)
    cost = (futures_charges_bps(p0, m.name) + slip) / 1e4 * p0
    return LegFill(li, f"{m.name} FUT", p0, p1, s.reason, gross, cost, slip / 1e4 * p0, leg.lots), None


@dataclass
class Trade:
    d: date
    n_in_day: int
    entry_t: str
    exit_t: str
    reason: str
    idx_in: float
    idx_out: float
    legs: list
    lot: int

    @property
    def net_pts(self):
        return sum(f.net_pts * f.lots for f in self.legs)

    @property
    def gross_pts(self):
        return sum(f.gross_pts * f.lots for f in self.legs)

    @property
    def net(self):                  # bps of index
        return self.net_pts / self.idx_in * 1e4

    @property
    def rupees(self):
        return self.net_pts * self.lot


def load_futures(name: str) -> dict:
    from core.builder.store import bars_path
    fu = pd.read_csv(bars_path("futvol_5m", name))
    ts = pd.to_datetime(fu["ts_ist"])
    return {t.to_pydatetime(): (o, h, l, c) for t, o, h, l, c in zip(ts, fu["open"], fu["high"], fu["low"], fu["close"])}


def load_options() -> dict:
    """(index, day, expiry, req_strike, right) -> (strike used, {HH:MM: bar}) from every cached fetch."""
    out = {}
    for f in sorted((DATA / "st_rsi_c").glob("options*.jsonl")) + sorted((DATA / "builder").glob("options*.jsonl")):
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                out[(r["index"], r["day"], r["expiry"], r["req_strike"], r.get("right") or "CE")] = (r["strike"], {b[0]: b for b in r["bars"]})
    return out


def price_trades(m: Market, spec: Spec, sigs: list[Sig], opts: dict, fut: Optional[dict] = None):
    trades, missing = [], Counter()
    need = set()
    for s in sigs:
        fills = []
        for li, leg in enumerate(spec.legs):
            f, why = (price_option(m, s, li, leg, opts) if leg.kind == "option" else price_future(m, s, li, leg, fut))
            if f is None:
                missing[why[0]] += 1
                if why[0] == "not fetched" and why[1]:
                    need.add(why[1])
                fills = None
                break
            fills.append(f)
        if fills:
            trades.append(Trade(s.d, s.n_in_day, m.close_dt(s.i).strftime("%H:%M"), m.close_dt(s.k).strftime("%H:%M"),
                                s.reason, float(m.c[s.i]), float(s.idx_out), fills, LOT_2026[m.name]))
    return trades, missing, sorted(need)


# ---------------------------------------------------------------- statistics + gates

def pf(xs):
    w = sum(x for x in xs if x > 0); l = -sum(x for x in xs if x < 0)
    return w / l if l > 0 else float("inf")


def sharpe(xs, a, b):
    if len(xs) < 2:
        return float("nan")
    sd = statistics.stdev(xs)
    return statistics.mean(xs) / sd * math.sqrt(len(xs) / (max((b - a).days, 1) / 365.25)) if sd else float("nan")


def summ(ts, a, b):
    xs = [t.net for t in ts if a <= t.d <= b]
    if not xs:
        return dict(n=0, net=float("nan"), pf=float("nan"), sh=float("nan"))
    return dict(n=len(xs), net=statistics.mean(xs), pf=pf(xs), sh=sharpe(xs, a, b))


def monthly(ts, a, b):
    out = {}
    y, mo = a.year, a.month
    while (y, mo) <= (b.year, b.month):
        out[f"{y:04d}-{mo:02d}"] = 0.0
        y, mo = (y + 1, 1) if mo == 12 else (y, mo + 1)
    for t in ts:
        if a <= t.d <= b:
            out[t.d.strftime("%Y-%m")] += t.net / 1e4
    return list(out.values())


def placebo(m: Market, spec: Spec, sigs: list[Sig], ops: dict, start: date):
    """Index-path placebo: each discovery signal moved to a random allowed session of the same year at the same
    clock time, same exit rule; index move signed by the first leg. Returns (real mean, 95th pct of 200 means)."""
    sgn = spec.legs[0].sign
    ex = evaluate(spec.exit, ops, len(m.c))
    pool = defaultdict(list)
    for d in m.kept:
        if day_ok(m, spec, d):
            pool[d.year].append(d)
    at = {(m.d[i], m.t[i]): i for i in range(len(m.d))}
    cache = {}

    def move(d, i):
        if (d, i) not in cache:
            _, _, px = exit_from(m, spec, ex, d, i)
            cache[(d, i)] = sgn * (px / m.c[i] - 1) * 1e4
        return cache[(d, i)]

    disc = [s for s in sigs if start <= s.d <= IS_END]
    if not disc:
        return float("nan"), float("nan")
    real = statistics.mean(move(s.d, s.i) for s in disc)
    means = []
    for k in range(SEEDS):
        rnd = random.Random(SEED0 + k)
        xs = []
        for s in disc:
            d2 = rnd.choice(pool[s.d.year])
            j = at.get((d2, m.t[s.i]))
            if j is not None:
                xs.append(move(d2, j))
        if xs:
            means.append(statistics.mean(xs))
    means.sort()
    return real, means[int(0.95 * len(means)) - 1]


def gates(m: Market, spec: Spec, sigs, trades, ops, start: date, end: date, n_trials: int) -> dict:
    from scripts.measure_e4_book import deflated_sharpe
    a, b = summ(trades, start, IS_END), summ(trades, SEEN_START, end)
    dsr = deflated_sharpe(monthly(trades, start, IS_END), n_trials) if a["n"] > 1 else {"dsr": float("nan")}
    rm, p95 = placebo(m, spec, sigs, ops, start)
    g = dict(disc=a, seen=b, dsr=dsr.get("dsr"), placebo_real=rm, placebo_p95=p95, n_trials=n_trials)
    g["G1"], g["G2"] = bool(a["pf"] > 1.15), bool(a["sh"] > 0.60)
    g["G3"] = bool(rm > p95)
    g["G4"] = bool(b["n"] > 0 and b["net"] > 0)
    g["G5"] = bool(g["dsr"] == g["dsr"] and g["dsr"] > 0.50)
    g["pass"] = all(g[f"G{i}"] for i in range(1, 6))
    return g


# ---------------------------------------------------------------- one call

@dataclass
class Result:
    spec: Spec
    trades: list
    signals: int
    missing: dict
    need: list
    gates: Optional[dict]
    by_year: list = field(default_factory=list)


def run(spec: Spec, fo: dict, opts: dict, start: date, end: date, n_trials: int, fut: Optional[dict] = None,
        with_gates: bool = True, market: Optional[Market] = None) -> Result:
    m = market or load_market(spec.underlying, spec.timeframe, fo, start, end, spec.square_off)
    ops = operands(m, spec)
    sigs = signals(m, spec, ops)
    if any(l.kind == "future" for l in spec.legs) and fut is None:
        fut = load_futures(spec.underlying)
    trades, missing, need = price_trades(m, spec, sigs, opts, fut)
    g = gates(m, spec, sigs, trades, ops, start, end, n_trials) if with_gates and trades else None
    by = defaultdict(list)
    for t in trades:
        by[t.d.year].append(t)
    by_year = [dict(year=y, n=len(v), net=statistics.mean(x.net for x in v), pf=pf([x.net for x in v]),
                    rupees=sum(x.rupees for x in v), gross_rupees=sum(x.gross_pts * x.lot for x in v),
                    seen=y >= SEEN_START.year) for y, v in sorted(by.items())]
    return Result(spec, trades, len(sigs), dict(missing), need, g, by_year)
