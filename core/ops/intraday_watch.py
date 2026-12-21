"""Intraday watcher (user, 2026-12-18): a daily pool, timed on 5-minute bars. Pure functions; the job is
scripts/intraday_watch.py. ALERTS ONLY: no order, no broker order call, no model. The user releases every
order through scripts/qorder.py (the ICICI gateway). UNTESTED as a rule: a forward paper log, not an edge.

The funnel (the user's MTF addendum, 2026-12-18):

  POOL (daily, frozen before the open) -> ARMED (5m) -> TRIGGERED (5m) -> COOLDOWN -> back to POOL
                                       \\-> INVALIDATED for the session

  pool     built each evening from the L1 store's daily bars, F&O stocks only (pool_row): a close through
           the prior 20-session high (low) with volume >= 1.5x its 20-session average, in the last 3 sessions,
           with the last close still beyond that level and on the trend side of SMA50; long breakouts and
           short breakdowns. Plus the manual adds (Claude's or the
           user's calls), always kept. At most POOL_MAX names, adds first, then by volume ratio.
  armed    on a 5-minute close from 09:30 to 13:30 IST, all three (mirrored for a short):
             1. bias: close > session VWAP and close > the daily pivot P (from D-1 H/L/C);
             2. participation: cumulative volume / the same-time cumulative volume averaged over the last
                RVOL_DAYS sessions >= RVOL_MIN;
             3. room to run: |close - VWAP| < NOCHASE_ATR x the previous daily ATR(14).
           A bar where the conditions lapse returns ARMED to POOL.
  invalid  a long's 5-minute close below both VWAP and P (a short's above both), from 09:30: done for the day.
  trigger  on an ARMED bar, ST-RSI-R1-BB-v2 (the user's rule, docs memory 2026-12-12): Supertrend(10, 3) up,
           RSI(14) > 70, close > D-1 R1 and close > the upper Bollinger band (20, 1). A short mirrors: Supertrend
           down, RSI < 30, close < D-1 S1, close < the lower band. At most MAX_TRIGGERS a stock a session.
  cooldown COOLDOWN_BARS bars after a trigger, then POOL again.

The mover scan (every MOVER_EVERY minutes): an F&O stock outside the pool moving >= MOVER_CHG_PCT from the
previous close on a time-adjusted volume ratio >= MOVER_VOL_X gets a "new candidate" alert once a day. It does
not arm: its daily chart is read first.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Optional

import numpy as np
import pandas as pd

from research.st_rsi import engine as E

ARM_FIRST, ARM_LAST = time(9, 30), time(13, 30)    # 5-minute bar CLOSE times
RVOL_MIN = 1.3
RVOL_DAYS = 20
NOCHASE_ATR = 0.6
COOLDOWN_BARS = 6
REARM_ALERT_MIN = 15        # a re-arm alert waits this long after the stock's previous armed alert
MAX_TRIGGERS = 2
POOL_MAX = 15
BREAKOUT_N = 20
FRESH_DAYS = 3             # a breakout up to this many sessions old still qualifies if its level holds
VOL_X = 1.5
MAX_LATE_MIN = 6            # an event seen later than this after its bar closed is flagged late
ST_PERIOD, ST_MULT, RSI_N, BB_N, BB_K = 10, 3.0, 14, 20, 1.0
MOVER_CHG_PCT, MOVER_VOL_X, MOVER_EVERY = 2.5, 2.0, 15
SESSION_OPEN, SESSION_MIN = time(9, 15), 375
MAX_DEBIT_SHARE = 0.5      # a debit above half the width risks more than it can make
CAP_RS = 5000               # the advisory's max loss a trade (CLAUDE.md, user 2026-12-16)
BAR = timedelta(minutes=5)


@dataclass(frozen=True)
class Bar:
    start: datetime
    o: float
    h: float
    l: float
    c: float
    v: float

    @property
    def close_t(self) -> datetime:
        return self.start + BAR


def completed(bars: list[Bar], now: datetime) -> list[Bar]:
    return [b for b in bars if b.close_t <= now]


# ─── pool (evening) ──────────────────────────────────────────────────────────

def _break_on(rows: list[dict], j: int) -> Optional[tuple[str, float, float]]:
    """(side, level, volume ratio) when day j closed through the prior BREAKOUT_N-session range on VOL_X volume."""
    prior = rows[j - BREAKOUT_N:j]
    avg_v = sum(r["vol"] for r in prior) / BREAKOUT_N
    if avg_v <= 0:
        return None
    d, vx = rows[j], rows[j]["vol"] / avg_v
    if vx < VOL_X:
        return None
    hi, lo = max(r["h"] for r in prior), min(r["l"] for r in prior)
    if d["c"] > hi:
        return "long", hi, vx
    if d["c"] < lo:
        return "short", lo, vx
    return None


def pool_row(sym: str, rows: list[dict], dates: Optional[list[str]] = None) -> Optional[dict]:
    """rows: daily bars oldest first, dicts with o/h/l/c/vol. A breakout (long) or breakdown (short) in the last
    FRESH_DAYS sessions whose level still holds at the last close, on the trend side of SMA50; else None."""
    if len(rows) < max(BREAKOUT_N, 50) + FRESH_DAYS:
        return None
    last = rows[-1]
    sma50 = sum(r["c"] for r in rows[-50:]) / 50
    for k in range(FRESH_DAYS):
        j = len(rows) - 1 - k
        b = _break_on(rows, j)
        if not b:
            continue
        side, level, vx = b
        sg = 1 if side == "long" else -1
        if sg * (last["c"] - level) <= 0 or sg * (last["c"] - sma50) <= 0:
            return None
        hi52 = max(r["h"] for r in rows[-251:j])
        lo52 = min(r["l"] for r in rows[-251:j])
        when = dates[j] if dates else ("the last session" if k == 0 else f"{k} sessions before the last")
        why = (f"closed {rows[j]['c']:g} through the {BREAKOUT_N}-day {'high' if side == 'long' else 'low'} {level:g} "
               f"on {vx:.1f}x volume ({when}), last close {last['c']:g}")
        if side == "long" and rows[j]["c"] > hi52:
            why += "; a 52-week high"
        if side == "short" and rows[j]["c"] < lo52:
            why += "; a 52-week low"
        return dict(sym=sym, side=side, why=why, vol_x=round(vx, 2), age=k, src="breakout")
    return None


def build_pool(rows: list[dict], adds: list[dict], cap: int = POOL_MAX) -> list[dict]:
    """The manual adds first (always kept), then breakout rows, freshest first, then by volume ratio, at most `cap` names."""
    out, seen = [], set()
    for a in adds:
        if a["sym"] not in seen:
            out.append(dict(a, src=a.get("src", "add")))
            seen.add(a["sym"])
    for r in sorted(rows, key=lambda r: (r.get("age", 0), -r["vol_x"])):
        if len(out) >= max(cap, len(adds)):
            break
        if r["sym"] not in seen:
            out.append(r)
            seen.add(r["sym"])
    return out


def wilder_atr(rows: list[dict], n: int = 14) -> float:
    tr = [max(r["h"] - r["l"], abs(r["h"] - p["c"]), abs(r["l"] - p["c"])) for p, r in zip(rows, rows[1:])]
    if len(tr) < n:
        raise ValueError("not enough bars for ATR")
    a = sum(tr[:n]) / n
    for x in tr[n:]:
        a = (a * (n - 1) + x) / n
    return a


def pivots(h: float, l: float, c: float) -> dict:
    p = (h + l + c) / 3
    return dict(P=round(p, 2), R1=round(2 * p - l, 2), S1=round(2 * p - h, 2))


def rvol_baseline(days: list[list[Bar]]) -> dict[str, float]:
    """{bar start "HH:MM": mean cumulative volume at that bar's close} over the given sessions (09:15-15:25 bars)."""
    acc: dict[str, list[float]] = {}
    for bars in days:
        cum = 0.0
        for b in sorted(bars, key=lambda b: b.start):
            if b.start.time() > time(15, 25):
                continue
            cum += b.v
            acc.setdefault(b.start.strftime("%H:%M"), []).append(cum)
    return {k: sum(v) / len(v) for k, v in acc.items() if len(v) >= max(1, len(days) // 2)}


# ─── intraday (5-minute) ─────────────────────────────────────────────────────

def new_state() -> dict:
    return dict(status="POOL", n_triggers=0, cooldown_left=0, last_bar=None)


def _ind(bars: list[Bar]):
    h = np.array([b.h for b in bars]); l = np.array([b.l for b in bars]); c = np.array([b.c for b in bars])
    s = pd.Series(c)
    mid, sd = s.rolling(BB_N).mean().to_numpy(), s.rolling(BB_N).std(ddof=0).to_numpy()
    return E.supertrend_dir(h, l, c, ST_PERIOD, ST_MULT), E.rsi(c, RSI_N), mid + BB_K * sd, mid - BB_K * sd


def step(state: dict, bars: list[Bar], ctx: dict, now: datetime) -> list[dict]:
    """Advance one stock through today's completed 5-minute bars after state['last_bar'].
    bars: oldest first, several sessions (warm indicators); ctx: side, P, R1, S1, atr, baseline, day (ISO date).
    Returns the events, oldest first: {"event": "armed" | "disarmed" | "triggered" | "invalidated", ...}."""
    bars = completed(bars, now)
    if not bars:
        return []
    sg = 1 if ctx["side"] == "long" else -1
    st, r, bbu, bbl = _ind(bars)
    day = ctx["day"]
    cum_pv = cum_v = 0.0
    events = []
    for i, b in enumerate(bars):
        if b.start.date().isoformat() != day:
            continue
        tp = (b.h + b.l + b.c) / 3
        cum_pv += tp * b.v
        cum_v += b.v
        hm = b.start.strftime("%H:%M")
        if state["last_bar"] and hm <= state["last_bar"]:
            continue
        state["last_bar"] = hm
        ct = b.close_t.time()
        if state["status"] == "INVALIDATED" or not (ARM_FIRST <= ct <= ARM_LAST):
            continue
        vwap = cum_pv / cum_v if cum_v else b.c
        base = ctx["baseline"].get(hm)
        rvol = cum_v / base if base else None
        late = round((now - b.close_t).total_seconds() / 60, 1)
        info = dict(bar=hm, close=b.c, vwap=round(vwap, 2), rvol=round(rvol, 2) if rvol else None, late_min=late)
        if sg * (b.c - vwap) < 0 and sg * (b.c - ctx["P"]) < 0:
            state["status"] = "INVALIDATED"
            events.append(dict(event="invalidated", **info))
            continue
        if state["status"] == "COOLDOWN":
            state["cooldown_left"] -= 1
            if state["cooldown_left"] > 0:
                continue
            state["status"] = "POOL"
        armed = (sg * (b.c - vwap) > 0 and sg * (b.c - ctx["P"]) > 0 and rvol is not None and rvol >= RVOL_MIN
                 and abs(b.c - vwap) < NOCHASE_ATR * ctx["atr"])
        if state["status"] == "POOL" and armed:
            state["status"] = "ARMED"
            events.append(dict(event="armed", **info))
        elif state["status"] == "ARMED" and not armed:
            state["status"] = "POOL"
            events.append(dict(event="disarmed", **info))
            continue
        if state["status"] != "ARMED" or state["n_triggers"] >= MAX_TRIGGERS:
            continue
        bb = bbu[i] if sg == 1 else bbl[i]
        piv = ctx["R1"] if sg == 1 else ctx["S1"]
        if math.isnan(bb) or math.isnan(r[i]) or math.isnan(st[i]):
            continue
        fire = (st[i] == -1 and r[i] > 70 and b.c > piv and b.c > bb) if sg == 1 else \
               (st[i] == 1 and r[i] < 30 and b.c < piv and b.c < bb)
        if fire:
            state["n_triggers"] += 1
            state["status"] = "COOLDOWN"
            state["cooldown_left"] = COOLDOWN_BARS
            events.append(dict(event="triggered", n=state["n_triggers"], rsi=round(float(r[i]), 1),
                               band=round(float(bb), 2), pivot=piv, **info))
    return events


# ─── structure on a trigger ──────────────────────────────────────────────────

def pick_spread(rows: list[dict], side: str, spot: float, atr: float, lot: int, cap: float = CAP_RS) -> Optional[dict]:
    """A debit spread for a trigger, from live chain rows {strike, right, bid, ask}: the long leg is the first strike
    at or beyond spot (CE above for a long, PE below for a short); the short leg the farthest strike within 1.5 ATR
    of spot whose worst case (long ask - short bid) x lot is within `cap` and costs at most MAX_DEBIT_SHARE of the
    width (max gain >= max loss). None if no pair fits."""
    right, sg = ("CE", 1) if side == "long" else ("PE", -1)
    legs = sorted((x for x in rows if x.get("right") == right and x.get("bid") and x.get("ask")),
                  key=lambda x: sg * x["strike"])
    longs = [x for x in legs if sg * (x["strike"] - spot) >= 0]
    if not longs:
        return None
    lg = longs[0]
    best = None
    for sh in longs[1:]:
        if sg * (sh["strike"] - spot) > 1.5 * atr:
            break
        debit = round(lg["ask"] - sh["bid"], 2)
        width = abs(sh["strike"] - lg["strike"])
        if debit <= 0 or debit > MAX_DEBIT_SHARE * width or debit * lot > cap:
            continue
        best = dict(right=right, long_k=lg["strike"], short_k=sh["strike"], debit=debit, width=width,
                    max_loss=round(debit * lot), max_gain=round((width - debit) * lot), lot=lot,
                    long_ba_pct=round(100 * (lg["ask"] - lg["bid"]) / lg["ask"], 1),
                    short_ba_pct=round(100 * (sh["ask"] - sh["bid"]) / sh["ask"], 1))
    return best


def mover(chg_pct: float, vol_today: float, avg_daily_vol: float, now: datetime) -> Optional[float]:
    """The time-adjusted volume ratio when the stock qualifies as a mover, else None."""
    mins = (datetime.combine(now.date(), now.time()) - datetime.combine(now.date(), SESSION_OPEN)).total_seconds() / 60
    if mins <= 0 or avg_daily_vol <= 0 or abs(chg_pct) < MOVER_CHG_PCT:
        return None
    vx = vol_today / (avg_daily_vol * min(1.0, mins / SESSION_MIN))
    return round(vx, 2) if vx >= MOVER_VOL_X else None


def send_arm_alert(last_bar: str | None, bar: str) -> bool:
    """Whether an armed event on `bar` ("HH:MM") is sent, given the bar of the stock's last SENT armed alert.
    The first arming is always sent; a re-arm only REARM_ALERT_MIN minutes or more after the last one sent."""
    if not last_bar:
        return True
    to_min = lambda hm: int(hm[:2]) * 60 + int(hm[3:])                      # noqa: E731
    return to_min(bar) - to_min(last_bar) >= REARM_ALERT_MIN


# ─── text ────────────────────────────────────────────────────────────────────

def event_text(sym: str, ctx: dict, ev: dict, spread: Optional[dict] = None, code: Optional[str] = None,
               expiry: Optional[str] = None) -> str:
    side = ctx["side"]
    late = f" (seen {ev['late_min']} min after the bar: LATE)" if ev.get("late_min", 0) > MAX_LATE_MIN else ""
    rv = f", RVOL {ev['rvol']}" if ev.get("rvol") is not None else ""
    label = ev["event"].upper()
    if ev["event"] == "armed" and ev.get("n_armed", 1) > 1:
        label = f"RE-ARMED (#{ev['n_armed']} today)"
    head = f"{sym} {side.upper()} {label} on the {ev['bar']} 5m bar{late}: close {ev['close']:g}, VWAP {ev['vwap']:g}{rv}"
    if ev["event"] == "armed":
        return f"{head}\nWatching for the v2 trigger (P {ctx['P']:g}, {'R1' if side == 'long' else 'S1'} " \
               f"{ctx['R1'] if side == 'long' else ctx['S1']:g}). Pool: {ctx.get('why', '')}"
    if ev["event"] == "invalidated":
        return f"{head}\nBelow both VWAP and P {ctx['P']:g}: done for today." if side == "long" else \
               f"{head}\nAbove both VWAP and P {ctx['P']:g}: done for today."
    if ev["event"] != "triggered":
        return head
    lines = [f"{head}\nv2 trigger #{ev['n']}: RSI {ev['rsi']}, band {ev['band']:g}, pivot {ev['pivot']:g}. "
             f"Pool: {ctx.get('why', '')}"]
    if spread:
        lines.append(f"Spread {expiry}: buy {spread['long_k']:g} / sell {spread['short_k']:g} {spread['right']}, debit "
                     f"{spread['debit']:g} x {spread['lot']} = max loss Rs {spread['max_loss']:,}, max gain Rs "
                     f"{spread['max_gain']:,} (bid-ask {spread['long_ba_pct']}% / {spread['short_ba_pct']}%)")
        if code and expiry:
            right = "call" if spread["right"] == "CE" else "put"
            lines.append(f"Release (you decide): qorder spread-open {code} {expiry} {right} {spread['long_k']:g} "
                         f"{spread['short_k']:g} {spread['lot']} --max-debit {round(spread['debit'] * 1.05, 2):g} --yes")
        else:
            lines.append("ICICI code not resolved: look it up before releasing.")
    else:
        lines.append(f"No debit spread within 1.5 ATR fits the Rs {CAP_RS:,} cap: no structure, skip.")
    lines.append("Alerts only, untested rule. Set the salvage plan before releasing.")
    return "\n".join(lines)


PAPER_STOP_ATR = 0.25                   # = research/intraday_funnel/engine.STOP_ATR (the frozen v2 exits)


def paper_entry(day: str, sym: str, ctx: dict, ev: dict, at: str) -> dict:
    """The forward paper record of one trigger (user, 2026-12-21: log every trigger, acted on or not), written
    when it fires, before the outcome. Entry = the trigger bar's close; stop = PAPER_STOP_ATR x the pool's daily
    ATR; the spread is the one the alert offered (None: no structure). Every trigger is logged; the scorer applies
    the backtest's conventions (v2 exits, overlap triggers ignored), so nothing is filtered here."""
    sg = 1 if ctx["side"] == "long" else -1
    entry = float(ev["close"])
    return dict(id=f"{day}-{sym}-{ev['n']}", day=day, at=at, sym=sym, side=ctx["side"], bar=ev["bar"],
                n=ev["n"], entry=entry, atr=float(ctx["atr"]),
                stop=round(entry - sg * PAPER_STOP_ATR * float(ctx["atr"]), 2),
                spread=ev.get("spread"), code=ev.get("code"), expiry=ev.get("expiry"),
                rule="intraday_watch v2 exits", mode="paper", acted=None)


def paper_line(rec: dict) -> str:
    return (f"PAPER logged {rec['id']}: entry {rec['entry']:g}, stop {rec['stop']:g} (0.25 ATR); "
            f"v2 exits, scored after the close.")


SPREAD_SESSIONS = 5                     # prereg answer 3: calibrate the bid-ask from 5 sessions
SPREAD_FULL_MIN = 4                     # amendment 2026-12-20 (user): 12-18's partial session (13:00 only) counts


def spread_sessions(ats, slots) -> tuple[int, int]:
    """(sessions with every slot, sessions with any slot); `ats` are ISO timestamps, `slots` (hour, minute)."""
    seen: dict = {}
    for a in ats:
        d, hm = a[:10], (int(a[11:13]), int(a[14:16]) - int(a[14:16]) % 5)
        if hm in slots:
            seen.setdefault(d, set()).add(hm)
    return sum(1 for v in seen.values() if v >= set(slots)), len(seen)


def spread_ready(ats, slots) -> bool:
    full, any_ = spread_sessions(ats, slots)
    return full >= SPREAD_FULL_MIN and any_ >= SPREAD_SESSIONS
