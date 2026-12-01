"""
Intraday level plan, with-trend only (docs/INTRADAY_LEVEL_PLAN_PREREG_2026-12-01.md, signed off
2026-12-01). Pure functions shared by the backtest (scripts/measure_intraday_level_plan.py) and
the live 09:46 IST plan + paper monitor (scripts/intraday_plan.py). No I/O, no orders.

Bars are 5-minute bars stamped with their START time (09:15 = 09:15-09:20). A 15-minute candle
is 09:15-aligned: it closes with the bar that starts at :10, :25, :40 or :55.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Optional

CLUSTER_PCT = 0.0015
MIN_MEMBERS = 2
STOP_ATR = 0.1
MIN_STOP_ATR = 0.25          # amendment 1: stop at least this far from the entry
MIN_RR = 1.5
TARGET_MAX_ATR = 3.0
OR_MAX_ATR = 1.0
COST_PCT = 0.0006
OR_END = time(9, 45)          # the first bar watched starts 09:45
LAST_ENTRY = time(14, 0)      # entry bar must start at or before 14:00
EXIT_BAR = time(15, 15)       # flat at this bar's close
MIN_BARS = 60
ATR_N = 14


@dataclass
class Bar:
    ts: datetime
    o: float
    h: float
    l: float
    c: float


@dataclass
class Day:
    d: date
    o: float
    h: float
    l: float
    c: float


# ---------------------------------------------------------------- daily inputs

def daily_bars(bars: list) -> list:
    """Daily OHLC from 5-minute bars; days with fewer than MIN_BARS bars are dropped."""
    by: dict = {}
    for b in bars:
        by.setdefault(b.ts.date(), []).append(b)
    out = []
    for d in sorted(by):
        bs = by[d]
        if len(bs) < MIN_BARS:
            continue
        out.append(Day(d, bs[0].o, max(x.h for x in bs), min(x.l for x in bs), bs[-1].c))
    return out


def pivots(h: float, l: float, c: float) -> dict:
    p = (h + l + c) / 3
    bc = (h + l) / 2
    tc = 2 * p - bc
    return dict(P=p, BC=min(bc, tc), TC=max(bc, tc), R1=2 * p - l, S1=2 * p - h, R2=p + (h - l), S2=p - (h - l))


def _hlc(days: list) -> tuple:
    return max(x.h for x in days), min(x.l for x in days), days[-1].c


def levels_for(d: date, daily: list) -> list:
    """[(name, price)] from data before d: PDH, PDL, prior-day P/BC/TC/R1/S1/R2/S2, prior week's and
    prior month's P/BC/TC. Empty when there is no prior day."""
    prior = [x for x in daily if x.d < d]
    if not prior:
        return []
    y = prior[-1]
    out = [("PDH", y.h), ("PDL", y.l)] + [(f"D {k}", v) for k, v in pivots(y.h, y.l, y.c).items()]
    wk = d.isocalendar()[:2]
    weeks: dict = {}
    for x in prior:
        weeks.setdefault(x.d.isocalendar()[:2], []).append(x)
    pw = [k for k in sorted(weeks) if k < wk]
    if pw:
        pv = pivots(*_hlc(weeks[pw[-1]]))
        out += [(f"W {k}", pv[k]) for k in ("P", "BC", "TC")]
    months: dict = {}
    for x in prior:
        months.setdefault((x.d.year, x.d.month), []).append(x)
    pm = [k for k in sorted(months) if k < (d.year, d.month)]
    if pm:
        pv = pivots(*_hlc(months[pm[-1]]))
        out += [(f"M {k}", pv[k]) for k in ("P", "BC", "TC")]
    return out


def atr(daily: list, d: date, n: int = ATR_N) -> Optional[float]:
    prior = [x for x in daily if x.d < d][-(n + 1):]
    if len(prior) < n + 1:
        return None
    tr = [max(prior[i].h, prior[i - 1].c) - min(prior[i].l, prior[i - 1].c) for i in range(1, len(prior))]
    return sum(tr) / n


def reference(name: str) -> str:
    """Amendment 1: a timeframe's P, BC and TC are one reference (its CPR); every other level is its own."""
    tf, _, k = name.partition(" ")
    return f"{tf} CPR" if k in ("P", "BC", "TC") else name


def clusters(levels: list, pct: float = CLUSTER_PCT, min_members: int = MIN_MEMBERS) -> list:
    """Single-linkage merge of levels within pct of the previous one; bands with >= min_members
    different references (amendment 1)."""
    pts = sorted(levels, key=lambda x: x[1])
    groups, cur = [], []
    for name, px in pts:
        if cur and px - cur[-1][1] > pct * cur[-1][1]:
            groups.append(cur)
            cur = []
        cur.append((name, px))
    if cur:
        groups.append(cur)
    return [dict(lo=g[0][1], hi=g[-1][1], members=[n for n, _ in g]) for g in groups
            if len({reference(n) for n, _ in g}) >= min_members]


def stop_for(band: dict, entry: float, long: bool, atr_d: float) -> float:
    """The further of (band edge -/+ 0.1 ATR) and (entry -/+ 0.25 ATR) (amendment 1)."""
    if long:
        return min(band["lo"] - STOP_ATR * atr_d, entry - MIN_STOP_ATR * atr_d)
    return max(band["hi"] + STOP_ATR * atr_d, entry + MIN_STOP_ATR * atr_d)


# ---------------------------------------------------------------- one session

def closes_15m(ts: datetime) -> bool:
    return ts.minute % 15 == 10


@dataclass
class Result:
    status: str                      # "trade", or a no-trade reason
    side: str = ""
    band: Optional[dict] = None
    trigger_ts: Optional[datetime] = None
    entry_ts: Optional[datetime] = None
    entry: float = 0.0
    stop: float = 0.0
    target: float = 0.0
    exit_ts: Optional[datetime] = None
    exit: float = 0.0
    reason: str = ""
    gross_r: float = 0.0
    net_r: float = 0.0
    skipped: list = field(default_factory=list)   # triggers turned down (R:R, no target, after 14:00)


def session(bars: list, bands: list, trend: Optional[str], atr_d: Optional[float],
            cost_pct: float = COST_PCT, upto: Optional[datetime] = None) -> Result:
    """Run the rule over one session's 5-minute bars (start-stamped, ascending). `upto`: only bars
    starting at or before it (the live monitor); an open trade then has status 'open'."""
    if trend not in ("up", "down"):
        return Result("no trade: trend not up or down")
    if not atr_d:
        return Result("no trade: no ATR")
    opening = [b for b in bars if b.ts.time() < OR_END]
    if len(opening) < 6:
        return Result("no trade: opening range incomplete")
    if max(b.h for b in opening) - min(b.l for b in opening) > OR_MAX_ATR * atr_d:
        return Result("no trade: first 30 minutes moved more than 1 ATR")
    px = opening[-1].c
    long = trend == "up"
    cands = [b for b in bands if (b["hi"] < px if long else b["lo"] > px)]
    opp = [b for b in bands if (b["lo"] > px if long else b["hi"] < px)]
    live = [b for b in bars if b.ts.time() >= OR_END and (upto is None or b.ts <= upto)]
    res = Result("no trade: no trigger")
    if not cands:
        res.status = "no trade: no with-trend cluster"
        return res
    touched: set = set()
    i = 0
    while i < len(live):
        b = live[i]
        for k, band in enumerate(cands):
            if (b.l <= band["hi"]) if long else (b.h >= band["lo"]):
                touched.add(k)
        if closes_15m(b.ts) and touched:
            hit = [k for k in touched if (b.c > cands[k]["hi"] if long else b.c < cands[k]["lo"])]
            if hit:
                k = max(hit, key=lambda j: cands[j]["hi"]) if long else min(hit, key=lambda j: cands[j]["lo"])
                touched -= set(hit)
                band = cands[k]
                if i + 1 >= len(live):
                    if upto is not None:
                        return Result("pending entry", "long" if long else "short", band, b.ts)
                    break
                nb = live[i + 1]
                if nb.ts.time() > LAST_ENTRY:
                    res.skipped.append((b.ts, "after 14:00"))
                    break
                e = nb.o
                stop = stop_for(band, e, long, atr_d)
                if (e - stop if long else stop - e) <= 0:
                    res.skipped.append((b.ts, "opened beyond the stop"))
                    i += 1
                    continue
                above = sorted((o["lo"] for o in opp if o["lo"] > e), key=lambda x: x) if long else \
                    sorted((o["hi"] for o in opp if o["hi"] < e), reverse=True)
                tgt = above[0] if above else None
                risk = abs(e - stop)
                if tgt is None or abs(tgt - e) > TARGET_MAX_ATR * atr_d:
                    res.skipped.append((b.ts, "no target cluster within 3 ATR"))
                    i += 1
                    continue
                if abs(tgt - e) < MIN_RR * risk:
                    res.skipped.append((b.ts, f"R:R {abs(tgt - e) / risk:.2f} < {MIN_RR}"))
                    i += 1
                    continue
                return _manage(live[i + 1:], "long" if long else "short", band, b.ts, nb.ts, e, stop, tgt,
                               cost_pct, res.skipped, upto)
        i += 1
    return res


def _manage(rest: list, side: str, band: dict, trig: datetime, ets: datetime, e: float, stop: float, tgt: float,
            cost_pct: float, skipped: list, upto: Optional[datetime]) -> Result:
    sg = 1 if side == "long" else -1
    r = Result("trade", side, band, trig, ets, e, stop, tgt, skipped=skipped)
    for b in rest:
        if (sg == 1 and b.l <= stop) or (sg == -1 and b.h >= stop):
            px = min(b.o, stop) if sg == 1 else max(b.o, stop)
            return _close(r, b.ts, px, "stop", cost_pct)
        if (sg == 1 and b.h >= tgt) or (sg == -1 and b.l <= tgt):
            return _close(r, b.ts, tgt, "target", cost_pct)
        if b.ts.time() >= EXIT_BAR:
            return _close(r, b.ts, b.c, "15:15", cost_pct)
    if upto is not None:
        r.status = "open"
        return r
    last = rest[-1] if rest else None
    return _close(r, last.ts if last else ets, last.c if last else e, "data end", cost_pct)


def _close(r: Result, ts: datetime, px: float, why: str, cost_pct: float) -> Result:
    sg = 1 if r.side == "long" else -1
    risk = abs(r.entry - r.stop)
    r.exit_ts, r.exit, r.reason = ts, px, why
    r.gross_r = sg * (px - r.entry) / risk
    r.net_r = r.gross_r - cost_pct * r.entry / risk
    return r


def shift_bands(levels: list, factor: float) -> list:
    """Placebo: every level times the same factor."""
    return [(n, p * factor) for n, p in levels]
