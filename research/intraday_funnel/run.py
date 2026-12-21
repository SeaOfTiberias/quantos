"""Intraday funnel, step 3: the full run (docs/INTRADAY_FUNNEL_PREREG_2026-12-18.md). Confirmation round, cells
long (bull call spreads) and short (bear put spreads), gate R1-R7.

Order (the prereg's, enforced here):
  0. calibrate   research/intraday_funnel/calibrate.py freezes spread_calibration.json; it must be COMMITTED and
                 clean before this script prices anything.
  1. discovery   2019-03-01 .. 2024-12-31 only: R1-R6 per cell, the reported diagnostics -> results_discovery.json
                 and the discovery section of docs/INTRADAY_FUNNEL_RESULTS_<date>.md. Holdout triggers are not priced.
  2. (commit the results doc: the discovery gate is on record before the holdout is seen)
  3. holdout     2025-01-01 .. 2026-12-17, ONE run: refuses if the discovery doc is uncommitted or the holdout has
                 already run. R7 per cell -> results_holdout.json, the holdout section, the Lab trade file.

Data (copied to the PC; run with the VM's L1/M5 store copy as in check.py):
  data_cache/intraday_funnel/triggers.csv        the frozen watcher rule replayed on history (check.py)
  data_cache/intraday_funnel/full_options.jsonl  ~/.quantos/research_cache/if_full_options.jsonl from the VM; a
                                                 contract with two rows keeps the one with an ICICI code
  data_cache/nse_bhavcopy/raw                    D-1 listed strikes, expiries, lots

Pricing (engine.py; fixed before any P&L): entry at the next 5-minute bar's open = the open of each leg's first
traded minute in that bar; the long leg is the first listed strike at/beyond the entry (no print there = "no option
print", no trade); the short leg by W.pick_spread on price -/+ the calibrated half spread of its moneyness bucket;
exits from the stock's 5-minute path (v2), each leg at the close of its last traded minute in the exit bar (a stop,
trail or 15:15) or the open of its first traded minute (a flip), else its next traded minute (reported late); every
fill pays half the calibrated spread of its moneyness at that moment, plus 2026 charges. R = net / debit paid.

Not computed here (need option bars that were not fetched; listed in the doc as pending): the selection placebo,
the two ablations, the 3-session hold on the spread, and the 2026-12-18 live session.

    QUANTOS_L1_STORE=data_cache/l1_store_vm python -m research.intraday_funnel.run discovery
    QUANTOS_L1_STORE=data_cache/l1_store_vm python -m research.intraday_funnel.run holdout
"""
from __future__ import annotations

import argparse
import bisect
import csv
import json
import math
import random
import statistics
import subprocess
import time as _time
from collections import Counter, OrderedDict, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, Optional

from core.ops import intraday_watch as W
from research.intraday_funnel import calibrate as C
from research.intraday_funnel import engine as E

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data_cache" / "intraday_funnel"
OPTS = OUT / "full_options.jsonl"
FO_RAW = ROOT / "data_cache" / "nse_bhavcopy" / "raw"
LAB = ROOT / "research" / "lab"

DISC = (date(2019, 3, 1), date(2024, 12, 31))
HOLD = (date(2025, 1, 1), date(2026, 12, 17))
N_TRIALS = 446
SEEDS, SEED0 = 200, 20261218
UNIT_RS, BOOK_RS = 5000, 200_000
WARM_DAYS = 8                                   # calendar days of 5-minute warm-up, as check.py / the live job
PLACEBO_FIRST, PLACEBO_LAST = "09:25", "13:25"  # bar starts whose close is 09:30..13:30
SIDES = ("long", "short")


# ─── option bars ─────────────────────────────────────────────────────────────

class Contract:
    """One option's traded minutes on one day, indexed for the engine's fill rules (same results as
    E.fill_open / E.fill_close, which scan the list each call)."""

    def __init__(self, rows: list[dict]):
        self.rows = sorted(rows, key=lambda r: r["t"])
        self.ts = [r["t"] for r in self.rows]

    def _span(self, bs: datetime) -> tuple[int, int]:
        return bisect.bisect_left(self.ts, bs), bisect.bisect_left(self.ts, bs + W.BAR)

    def open_in(self, bs: datetime) -> Optional[tuple[float, str]]:
        a, b = self._span(bs)
        return (self.rows[a]["o"], self.ts[a].strftime("%H:%M")) if a < b else None

    def close_in(self, bs: datetime) -> Optional[tuple[float, str]]:
        a, b = self._span(bs)
        if a < b:
            return self.rows[b - 1]["c"], self.ts[b - 1].strftime("%H:%M")
        if b < len(self.rows):
            return self.rows[b]["o"], self.ts[b].strftime("%H:%M") + " (late)"
        return None

    def mark(self, bs: datetime) -> Optional[float]:
        """The close of the last traded minute inside the bar, or None (no late fallback: marks only)."""
        a, b = self._span(bs)
        return self.rows[b - 1]["c"] if a < b else None

    @property
    def empty(self) -> bool:
        return not self.rows


Key = tuple  # (sym, day, expiry, strike, right)


def _key(r: dict) -> Key:
    return (r["sym"], r["day"], r["expiry"], float(r["strike"]), r["right"])


def parse_rows(rows: list[dict]) -> list[dict]:
    return [dict(x, t=datetime.strptime(x["t"], "%Y-%m-%d %H:%M:%S")) for x in rows]


class OptionBook:
    """Byte-offset index over the fetch jsonl (~0.5 GB): one pass reads every line's key; a contract's bars are
    parsed when first asked for. A key with two rows keeps the one with an ICICI code (the old 'no ICICI code'
    lines precede the re-fetch); between two coded rows the later wins."""

    def __init__(self, path: Path, cache: int = 4096):
        self.path = path
        self.off: dict[Key, int] = {}
        self.dupes = self.nocode = 0
        coded: set = set()
        with open(path, "rb") as fh:
            pos = 0
            for line in fh:
                head = json.loads(line)                     # whole line: the key sits before 'rows'
                k = _key(head)
                has = head.get("code") is not None
                if k in self.off:
                    self.dupes += 1
                    if has or k not in coded:
                        self.off[k] = pos
                else:
                    self.off[k] = pos
                if has:
                    coded.add(k)
                pos += len(line)
        self.nocode = sum(1 for k in self.off if k not in coded)
        self._lru: OrderedDict = OrderedDict()
        self._cap = cache
        self._fh = open(path, "rb")

    def get(self, k: Key) -> Optional[Contract]:
        """None = never fetched; a Contract with no rows = fetched, the strike did not trade that day."""
        if k in self._lru:
            self._lru.move_to_end(k)
            return self._lru[k]
        if k not in self.off:
            return None
        self._fh.seek(self.off[k])
        r = json.loads(self._fh.readline())
        c = Contract(parse_rows(r.get("rows") or []) if r.get("code") is not None else [])
        self._lru[k] = c
        if len(self._lru) > self._cap:
            self._lru.popitem(last=False)
        return c


# ─── one simulated trade ─────────────────────────────────────────────────────

@dataclass
class DayCtx:
    sym: str
    day: str
    side: str
    bars: list                     # warm-up + D's 5-minute bars (W.Bar), adjusted prices
    first: int                     # index of D's first bar in `bars`
    dirs: list                     # Supertrend direction per bar
    atr: float                     # adjusted, from the trigger row
    raw_f: float                   # unadjusted / adjusted on D-1
    expiry: Optional[str]
    strikes: list                  # listed strikes of the trade's right at that expiry (D-1 bhavcopy)
    lot: Optional[int]
    opts: Callable[[Key], Optional[Contract]]
    cal: dict
    cache: dict = field(default_factory=dict)

    @property
    def right(self) -> str:
        return "CE" if self.side == "long" else "PE"

    def contract(self, k: float) -> Optional[Contract]:
        return self.opts((self.sym, self.day, self.expiry, float(k), self.right))


def fut_r(side: str, entry: float, exit_px: float, atr: float, raw_px: float, lot: Optional[int]) -> float:
    """Stock futures sized to Rs 5,000 at the 0.25 ATR stop (fractional lots): R net of 2026 charges, no slippage."""
    from scripts.measure_overnight_futures import COST_2026, round_trip_bps
    sg = 1 if side == "long" else -1
    risk = E.STOP_ATR * atr
    cost_bps = round_trip_bps(raw_px, lot, COST_2026, 0.0)
    return sg * (exit_px - entry) / risk - cost_bps / 1e4 * entry / risk


def simulate(ctx: DayCtx, k: int) -> dict:
    """The trade entered at bars[k].open (k indexes ctx.bars). Pure given ctx; cached per k."""
    if k in ctx.cache:
        return ctx.cache[k]
    out = _simulate(ctx, k)
    ctx.cache[k] = out
    return out


def _simulate(ctx: DayCtx, k: int) -> dict:
    sg = 1 if ctx.side == "long" else -1
    day_bars = ctx.bars[ctx.first:]
    ex = E.exits(day_bars, k - ctx.first, ctx.side, ctx.atr, list(ctx.dirs[ctx.first:]))
    xi = ctx.first + ex.i
    eb, xb = ctx.bars[k], ctx.bars[xi]
    entry = eb.o
    path = ctx.bars[k:xi + 1]
    fav = max((sg * ((b.h if sg == 1 else b.l) - entry) for b in path), default=0.0)
    adv = max((sg * (entry - (b.l if sg == 1 else b.h)) for b in path), default=0.0)
    move = sg * (ex.stock_px - entry)
    rec = dict(entry_bar=eb.start.strftime("%H:%M"), entry_stock=entry, exit_bar=xb.start.strftime("%H:%M"),
               exit_at=ex.at, exit_reason=ex.reason, exit_stock=ex.stock_px, exit_i=xi,
               mfe_atr=round(fav / ctx.atr, 3), mae_atr=round(adv / ctx.atr, 3), move_atr=round(move / ctx.atr, 3),
               kept=round(move / fav, 3) if fav >= E.LOCK_AT_ATR * ctx.atr else None)
    raw_px, raw_atr = entry * ctx.raw_f, ctx.atr * ctx.raw_f
    raw_exit = ex.stock_px * ctx.raw_f
    rec["fut_R"] = round(fut_r(ctx.side, entry, ex.stock_px, ctx.atr, raw_px, ctx.lot), 3)
    if not ctx.expiry:
        return dict(rec, status="no expiry")
    if not ctx.lot:
        return dict(rec, status="no lot")
    ks = E.candidate_strikes(ctx.strikes, ctx.side, raw_px, raw_atr)
    if not ks:
        return dict(rec, status="no strikes")
    px, notfetched = {}, 0
    for s in ks:
        c = ctx.contract(s)
        if c is None:
            notfetched += 1
            continue
        f = c.open_in(eb.start)
        if f:
            px[s] = f[0]
    rec["not_fetched"] = notfetched
    hs_in = lambda s: C.half_spread(ctx.cal, s, ctx.right, raw_px, raw_atr)      # noqa: E731
    hs_out = lambda s: C.half_spread(ctx.cal, s, ctx.right, raw_exit, raw_atr)   # noqa: E731
    _single(ctx, rec, eb, xb, ex.at, raw_px, raw_exit, raw_atr)
    if ks[0] not in px:
        return dict(rec, status="not fetched" if ctx.contract(ks[0]) is None else "no option print")
    sp = E.choose_spread(px, ctx.side, raw_px, raw_atr, ctx.lot, hs_in)
    if not sp:
        return dict(rec, status="no structure")
    outs = {}
    for leg in ("long_k", "short_k"):
        c = ctx.contract(sp[leg])
        outs[leg] = c.close_in(xb.start) if ex.at == "close" else (c.open_in(xb.start) or c.close_in(xb.start))
    if not all(outs.values()):
        return dict(rec, status="exit unpriced")
    lk, sk = sp["long_k"], sp["short_k"]
    h = (hs_in(lk), hs_in(sk), hs_out(lk), hs_out(sk))
    p1 = E.spread_pnl(sp, px[lk], px[sk], outs["long_k"][0], outs["short_k"][0], h)
    p2 = E.spread_pnl(sp, px[lk], px[sk], outs["long_k"][0], outs["short_k"][0], h, cost_x=2.0)
    if p1["R"] is None:
        return dict(rec, status="no structure")
    # marks: the spread at each bar's last traded minute, before exit costs, in R of the debit paid
    li, si = px[lk] * (1 + h[0]), px[sk] * (1 - h[1])
    risk = li - si
    marks = []
    cl, cs = ctx.contract(lk), ctx.contract(sk)
    for b in ctx.bars[k:xi + 1]:
        ml, ms = cl.mark(b.start), cs.mark(b.start)
        if ml is not None and ms is not None:
            marks.append(((ml - ms) - risk) / risk)
    late = [m for m in (outs["long_k"][1], outs["short_k"][1]) if "late" in m]
    rec.update(status="traded", long_k=lk, short_k=sk, width=sp["width"], lot=sp["lot"],
               long_in=px[lk], short_in=px[sk], long_out=outs["long_k"][0], short_out=outs["short_k"][0],
               exit_min=f"{outs['long_k'][1]}/{outs['short_k'][1]}", late=bool(late),
               m_long=round(C.moneyness(lk, ctx.right, raw_px, raw_atr), 3), ba_bucket=C.bucket(C.moneyness(lk, ctx.right, raw_px, raw_atr)),
               half_in=round(h[0], 4), debit=p1["debit"], risk_rs=p1["risk_rs"], gross=p1["gross"], charges=p1["charges"],
               net=p1["net"], net_rs=p1["net_rs"], R=p1["R"], R2=p2["R"], width_atr=round(sp["width"] / raw_atr, 3),
               bps_notional=round(p1["net"] * 1e4 / raw_px, 2),
               mfe_R=round(max(marks), 3) if marks else None, mae_R=round(min(marks), 3) if marks else None)
    return rec


def _single(ctx: DayCtx, rec: dict, eb, xb, at: str, raw_px: float, raw_exit: float, raw_atr: float) -> None:
    """The reported single-option structure: the listed strike nearest the entry (ATM), bought, same exits."""
    if not ctx.strikes:
        return
    atm = min(ctx.strikes, key=lambda s: (abs(s - raw_px), s))
    c = ctx.contract(atm)
    if c is None or c.empty:
        return
    fi = c.open_in(eb.start)
    fo = c.close_in(xb.start) if at == "close" else (c.open_in(xb.start) or c.close_in(xb.start))
    if not fi or not fo:
        return
    p = E.single_pnl(fi[0], fo[0], C.half_spread(ctx.cal, atm, ctx.right, raw_px, raw_atr),
                     C.half_spread(ctx.cal, atm, ctx.right, raw_exit, raw_atr))
    rec["atm_R"] = p["R"]


# ─── real trades and the placebo pool for one stock-day-side ────────────────

def placebo_bars(ctx: DayCtx) -> list[int]:
    """Indices (into ctx.bars) of the placebo's random 5-minute bar closes 09:30-13:30 whose next bar exists."""
    out = []
    for i in range(ctx.first, len(ctx.bars) - 1):
        hm = ctx.bars[i].start.strftime("%H:%M")
        if PLACEBO_FIRST <= hm <= PLACEBO_LAST and ctx.bars[i + 1].start.date() == ctx.bars[i].start.date():
            out.append(i)
    return out


def real_trades(ctx: DayCtx, trig: list[dict]) -> list[dict]:
    """The day's triggers (n order). Entry = the next bar's open; a trigger while an earlier trade is still open is
    ignored (prereg); a trigger whose first trade never opened (skip) leaves the stock free."""
    out, open_until = [], None
    idx = {b.start.strftime("%H:%M"): i for i, b in enumerate(ctx.bars) if i >= ctx.first}
    for t in sorted(trig, key=lambda r: r["n"]):
        j = idx.get(t["bar"])
        base = dict(sym=ctx.sym, day=ctx.day, side=ctx.side, n=t["n"], trig_bar=t["bar"], age=t["age"],
                    vol_x=t["vol_x"], rvol=t["rvol"], vwap_atr=round(abs(t["close"] - t["vwap"]) / ctx.atr, 3),
                    atr=ctx.atr, raw_f=ctx.raw_f)
        if j is None or j + 1 >= len(ctx.bars) or ctx.bars[j + 1].start.date() != ctx.bars[j].start.date():
            out.append(dict(base, status="no entry bar"))
            continue
        k = j + 1
        if open_until is not None and k <= open_until:
            out.append(dict(base, status="overlap"))
            continue
        r = dict(base, entry_k=k, placebo=placebo_bars(ctx), **simulate(ctx, k))
        if r["status"] == "traded":
            open_until = r["exit_i"] - (1 if r["exit_at"] == "open" else 0)
        out.append(r)
    return out


# ─── loading ─────────────────────────────────────────────────────────────────

def load_triggers(a: date, b: date) -> list[dict]:
    rows = []
    with open(OUT / "triggers.csv", newline="") as fh:
        for r in csv.DictReader(fh):
            d = date.fromisoformat(r["day"])
            if a <= d <= b:
                rows.append(dict(r, n=int(r["n"]), age=int(r["age"]), vol_x=float(r["vol_x"]), close=float(r["close"]),
                                 vwap=float(r["vwap"]), rvol=float(r["rvol"]) if r["rvol"] else None,
                                 atr=float(r["atr"]), raw_f=float(r["raw_f"])))
    return rows


def contracts_for(keys: list[tuple[str, str, str]]) -> dict:
    """(sym, day, side) -> (expiry iso, listed strikes of the right, lot) from D-1's bhavcopy, one parse a day."""
    from core.fno import bhavcopy_options as bo
    from research.intraday_funnel.worked import listed_name
    zips = sorted(FO_RAW.glob("*.zip"))
    stems = [p.stem for p in zips]
    by_day = defaultdict(list)
    for s, d, side in keys:
        by_day[d].append((s, side))
    out = {}
    for day, items in sorted(by_day.items()):
        D = date.fromisoformat(day)
        i = bisect.bisect_left(stems, D.strftime("%Y%m%d"))
        if i == 0:
            for s, side in items:
                out[(s, day, side)] = (None, [], None)
            continue
        p = zips[i - 1]
        text = bo.read_zip_text(p.read_bytes())
        bday = datetime.strptime(p.stem, "%Y%m%d").date()
        names = {s: listed_name(s, bday, text) for s, _ in items}
        rows = bo.parse_csv(text, bday, set(names.values()))
        new = "TradDt" in text.splitlines()[0]
        lots = {}
        for s, side in items:
            n = names[s]
            sr = [r for r in rows if r.symbol == n]
            x = E.monthly_expiry([r.expiry for r in sr], D)
            right = "CE" if side == "long" else "PE"
            if n not in lots:
                lots[n] = E.lot_new(text, n) if new else E.lot_gcd(text, n)
            ks = sorted({r.strike for r in sr if x and r.expiry == x and r.opt == right})
            out[(s, day, side)] = (x.isoformat() if x else None, ks, lots[n])
    return out


def build(a: date, b: date, cal: dict, book: OptionBook, log=print) -> tuple[list[dict], dict]:
    """Every trigger in [a, b] priced, plus the placebo simulation of every candidate bar of each traded day.
    Returns (trade records, placebo results keyed (sym, day, side, k) -> R or None)."""
    import pandas as pd
    from core.market_map.l1_store import Store, default_root
    from core.market_map.m5_store import M5Store
    st = Store(default_root())
    m5 = M5Store(st.root)
    trig = load_triggers(a, b)
    groups = defaultdict(list)
    for t in trig:
        groups[(t["sym"], t["day"], t["side"])].append(t)
    log(f"{len(trig)} triggers, {len(groups)} stock-day-sides in {a}..{b}")
    cons = contracts_for(list(groups))
    trades, placebo = [], {}
    t0 = _time.time()
    by_sym = defaultdict(list)
    for key in groups:
        by_sym[key[0]].append(key)
    for n_sym, (sym, keys) in enumerate(sorted(by_sym.items())):
        a_df, _ = st.adjusted(sym)
        df = m5.adjusted(sym, a_df, st.actions().get(sym, [])) if a_df is not None else None
        if df is None or not len(df):
            for key in keys:
                trades += [dict(sym=sym, day=key[1], side=key[2], n=t["n"], status="no 5-minute bars") for t in groups[key]]
            continue
        hm = df["dt"].dt.hour * 100 + df["dt"].dt.minute
        df = df[hm <= 1525]
        dts = df["dt"].dt.date.to_numpy()
        for key in sorted(keys):
            _, day, side = key
            D = date.fromisoformat(day)
            sub = df[(dts >= D - timedelta(days=WARM_DAYS)) & (dts <= D)]
            bars = [W.Bar(t.to_pydatetime(), float(o), float(h), float(l), float(c), float(v))
                    for t, o, h, l, c, v in zip(sub["dt"], sub["o"], sub["h"], sub["l"], sub["c"], sub["vol"])]
            first = next((i for i, x in enumerate(bars) if x.start.date() == D), None)
            if first is None:
                trades += [dict(sym=sym, day=day, side=side, n=t["n"], status="no 5-minute bars") for t in groups[key]]
                continue
            t1 = groups[key][0]
            x, ks, lot = cons[key]
            ctx = DayCtx(sym, day, side, bars, first, list(W._ind(bars)[0]), t1["atr"], t1["raw_f"], x, ks, lot,
                         book.get, cal)
            rs = real_trades(ctx, groups[key])
            trades += rs
            if any(r["status"] == "traded" for r in rs):
                for i in placebo_bars(ctx):
                    s = simulate(ctx, i + 1)
                    placebo[(sym, day, side, i)] = s["R"] if s["status"] == "traded" else None
        if n_sym % 25 == 0:
            log(f"  {n_sym}/{len(by_sym)} symbols, {len(trades)} trigger rows, {len(placebo)} placebo bars "
                f"({_time.time() - t0:.0f}s)")
    return trades, placebo


# ─── grading ─────────────────────────────────────────────────────────────────

def pf(xs: list[float]) -> float:
    w = sum(x for x in xs if x > 0)
    l = -sum(x for x in xs if x < 0)
    return w / l if l > 0 else (math.inf if w > 0 else float("nan"))


def sharpe_trades(xs: list[float], first: date, last: date) -> float:
    """core/backtest/parser.py convention: per-trade Sharpe annualised by the set's own frequency."""
    if len(xs) < 2:
        return 0.0
    per_year = len(xs) / (max((last - first).days, 1) / 365.25)
    sd = statistics.stdev(xs)
    return statistics.mean(xs) / sd * math.sqrt(per_year) if sd > 1e-12 else 0.0


def months_between(a: date, b: date) -> list[str]:
    out, y, m = [], a.year, a.month
    while (y, m) <= (b.year, b.month):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def monthly(trades: list[dict], a: date, b: date) -> dict[str, float]:
    """One trade-unit (Rs 5,000 risk) per trigger on a Rs 2 lakh book; months with no trade are 0."""
    out = {m: 0.0 for m in months_between(a, b)}
    for t in trades:
        out[t["day"][:7]] += t["R"] * UNIT_RS / BOOK_RS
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
    return g ** (12 / len(rs)) - 1 if rs and g > 0 else float("nan")


def placebo_test(trades: list[dict], placebo: dict, seeds: int = SEEDS, seed0: int = SEED0) -> dict:
    """R4: for each real trade, the same stock, day and side entered at a random 09:30-13:30 bar close; same
    structure, exits, costs. Mean placebo R per seed over the placebo trades that priced; the 95th percentile."""
    means, cover = [], []
    for s in range(seeds):
        rnd = random.Random(seed0 + s)
        xs = []
        for t in trades:
            i = rnd.choice(t["placebo"])
            r = placebo.get((t["sym"], t["day"], t["side"], i))
            if r is not None:
                xs.append(r)
        cover.append(len(xs))
        if xs:
            means.append(statistics.mean(xs))
    means.sort()
    if not means:
        return dict(p95=float("nan"), mean=float("nan"), n_seeds=0, cover=0)
    return dict(p95=means[max(0, int(math.ceil(0.95 * len(means))) - 1)], mean=statistics.mean(means),
                n_seeds=len(means), cover=statistics.mean(cover))


def mid_session(a: date, b: date) -> date:
    from core.reference import trading_days
    ds = trading_days(a, b)
    return ds[len(ds) // 2]


def basic(trades: list[dict], a: date, b: date, key: str = "R") -> dict:
    xs = [t[key] for t in trades if t.get(key) is not None]
    if not xs:
        return dict(n=0, pf=float("nan"), sharpe=float("nan"), mean=float("nan"), win=float("nan"), rs=0)
    return dict(n=len(xs), pf=pf(xs), sharpe=sharpe_trades(xs, a, b), mean=statistics.mean(xs),
                win=sum(x > 0 for x in xs) / len(xs), rs=sum(t.get("net_rs", 0) for t in trades if t.get(key) is not None))


def grade_discovery(trades: list[dict], placebo: dict, a50: dict, a: date = DISC[0], b: date = DISC[1]) -> dict:
    """R1-R6 for one cell's traded records."""
    from scripts.measure_e4_book import deflated_sharpe
    g: dict = {}
    m = basic(trades, a, b)
    g["all"] = m
    g["R1"] = m["n"] > 0 and m["pf"] > 1.0 and m["sharpe"] > 0.5
    mid = mid_session(a, b)
    h1 = [t for t in trades if date.fromisoformat(t["day"]) < mid]
    h2 = [t for t in trades if date.fromisoformat(t["day"]) >= mid]
    g["mid"] = mid.isoformat()
    g["halves"] = [basic(h1, a, mid - timedelta(days=1)), basic(h2, mid, b)]
    g["R2"] = all(h["n"] > 0 and h["pf"] > 1.0 for h in g["halves"])
    g["x2"] = basic(trades, a, b, "R2")
    g["R3"] = g["x2"]["n"] > 0 and g["x2"]["pf"] > 1.0
    g["placebo"] = placebo_test(trades, placebo)
    g["R4"] = m["n"] > 0 and m["mean"] > g["placebo"]["p95"]
    mr = monthly(trades, a, b)
    months = [k for k in mr if k in a50]
    s_r, a_r = [mr[k] for k in months], [a50[k] for k in months]
    s_sh, a_sh = ann_sharpe_monthly(s_r), ann_sharpe_monthly(a_r)
    sd_s, sd_a = (statistics.stdev(s_r), statistics.stdev(a_r)) if len(months) > 2 else (0.0, 0.0)
    vm = [r * sd_a / sd_s for r in s_r] if sd_s > 0 else s_r
    g["a50"] = dict(months=len(months), s_sharpe=s_sh, a_sharpe=a_sh, s_cagr=cagr(s_r), s_cagr_volmatched=cagr(vm),
                    a_cagr=cagr(a_r), lev=sd_a / sd_s if sd_s else float("nan"))
    g["R5"] = bool(months) and s_sh > a_sh and cagr(vm) > cagr(a_r)
    d = deflated_sharpe([mr[k] for k in mr], N_TRIALS)
    g["dsr"] = d
    g["R6"] = d["dsr"] == d["dsr"] and d["dsr"] > 0.95
    g["pass_R1_R6"] = all(g[f"R{i}"] for i in range(1, 7))
    return g


def grade_holdout(trades: list[dict], a: date = HOLD[0], b: date = HOLD[1]) -> dict:
    m = basic(trades, a, b)
    return dict(all=m, x2=basic(trades, a, b, "R2"), R7=m["n"] > 0 and m["pf"] > 1.0 and m["mean"] > 0)


# ─── diagnostics ─────────────────────────────────────────────────────────────

def entry_bucket(hm: str) -> str:
    for lo, hi in (("09:30", "10:30"), ("10:30", "11:30"), ("11:30", "12:30"), ("12:30", "13:40")):
        if lo <= hm < hi:
            return f"{lo}-{hi if hi != '13:40' else '13:35'}"
    return "other"


def terciles(xs: list[float]) -> tuple[float, float]:
    s = sorted(xs)
    return (s[len(s) // 3], s[2 * len(s) // 3]) if len(s) >= 3 else (math.nan, math.nan)


def breakdowns(trades: list[dict]) -> dict[str, dict[str, list[float]]]:
    t1, t2 = terciles([t["rvol"] for t in trades if t.get("rvol") is not None])
    keys = {
        "year": lambda t: t["day"][:4],
        "exit reason": lambda t: t["exit_reason"],
        "entry time": lambda t: entry_bucket(t["entry_bar"]),
        "breakout age": lambda t: str(t["age"]),
        "RVOL tercile": lambda t: "?" if t.get("rvol") is None else ("low" if t["rvol"] < t1 else "mid" if t["rvol"] < t2 else "high"),
        "distance from VWAP (ATR)": lambda t: "<0.2" if t["vwap_atr"] < 0.2 else "0.2-0.4" if t["vwap_atr"] < 0.4 else ">=0.4",
        "spread width (ATR)": lambda t: "<0.5" if t["width_atr"] < 0.5 else "0.5-1.0" if t["width_atr"] < 1.0 else ">=1.0",
        "long-leg bid-ask bucket": lambda t: t["ba_bucket"],
        "trigger of the day": lambda t: str(t["n"]),
    }
    out = {}
    for name, f in keys.items():
        g = defaultdict(list)
        for t in trades:
            g[f(t)].append(t["R"])
        out[name] = dict(sorted(g.items()))
    return out


def _fmt(x, p=2, pct=False) -> str:
    if x is None or (isinstance(x, float) and (math.isnan(x))):
        return "—"
    if isinstance(x, float) and math.isinf(x):
        return "inf"
    return f"{x:.{p}%}" if pct else f"{x:.{p}f}"


def cell_lines(side: str, all_rows: list[dict], g: dict) -> list[str]:
    tr = [t for t in all_rows if t.get("status") == "traded"]
    m = g["all"]
    ok = lambda b: "**PASS**" if b else "**FAIL**"   # noqa: E731
    L = [f"### Cell: {side} ({'bull call spreads' if side == 'long' else 'bear put spreads'})", "",
         "| # | Test | Value | Bar | Verdict |", "|---|---|---|---|---|",
         f"| R1 | Edge | PF {_fmt(m['pf'])}, trade Sharpe {_fmt(m['sharpe'])}, n {m['n']}, mean {_fmt(m['mean'], 3)} R | PF > 1.0 and Sharpe > 0.5 | {ok(g['R1'])} |",
         f"| R2 | Halves (split {g['mid']}) | PF {_fmt(g['halves'][0]['pf'])} (n {g['halves'][0]['n']}) / {_fmt(g['halves'][1]['pf'])} (n {g['halves'][1]['n']}) | both > 1.0 | {ok(g['R2'])} |",
         f"| R3 | 2x costs | PF {_fmt(g['x2']['pf'])}, mean {_fmt(g['x2']['mean'], 3)} R | PF > 1.0 | {ok(g['R3'])} |",
         f"| R4 | Timing placebo | real mean {_fmt(m['mean'], 3)} R vs placebo p95 {_fmt(g['placebo']['p95'], 3)} (placebo mean {_fmt(g['placebo']['mean'], 3)}; {g['placebo']['cover']:.0f} of {m['n']} priced per seed) | real > p95 | {ok(g['R4'])} |",
         f"| R5 | Alpha 50 ({g['a50']['months']} months) | Sharpe {_fmt(g['a50']['s_sharpe'])} vs {_fmt(g['a50']['a_sharpe'])}; vol-matched CAGR {_fmt(g['a50']['s_cagr_volmatched'], 1, True)} vs {_fmt(g['a50']['a_cagr'], 1, True)} (1x {_fmt(g['a50']['s_cagr'], 1, True)}) | both above | {ok(g['R5'])} |",
         f"| R6 | Deflated Sharpe, N {N_TRIALS} | {_fmt(g['dsr']['dsr'], 3)} (monthly SR {_fmt(g['dsr']['sr'], 3)}, SR0 {_fmt(g['dsr']['sr0'], 3)}, T {g['dsr']['T']}) | > 0.95 | {ok(g['R6'])} |",
         "", f"Discovery R1-R6: {'all pass' if g['pass_R1_R6'] else 'FAIL on ' + ', '.join(f'R{i}' for i in range(1, 7) if not g[f'R{i}'])}.", ""]
    L += [f"Win rate {_fmt(m['win'], 1, True)}; net Rs {m['rs']:,.0f} over {m['n']} trades at one lot each "
          f"(each risks at most Rs 5,000).", ""]
    c = Counter(t.get("status") for t in all_rows)
    L += ["**Counts:** " + ", ".join(f"{k} {v}" for k, v in c.most_common()) + ".",
          f"Late exit fills: {sum(1 for t in tr if t.get('late'))}. Not-fetched strikes met at entry: "
          f"{sum(t.get('not_fetched', 0) for t in all_rows)}.", ""]
    # other structures on the same signals
    atm = [t["atm_R"] for t in all_rows if t.get("atm_R") is not None]
    fut = [t["fut_R"] for t in all_rows if t.get("fut_R") is not None and t.get("status") not in ("overlap", "no entry bar", "no 5-minute bars")]
    L += ["**Other structures on the same signals (reported):**", "",
          "| Structure | n | PF | mean R | win |", "|---|---|---|---|---|",
          f"| Debit spread (graded) | {m['n']} | {_fmt(m['pf'])} | {_fmt(m['mean'], 3)} | {_fmt(m['win'], 1, True)} |",
          f"| Single ATM option (R = net / premium) | {len(atm)} | {_fmt(pf(atm))} | {_fmt(statistics.mean(atm) if atm else None, 3)} | {_fmt(sum(x > 0 for x in atm) / len(atm) if atm else None, 1, True)} |",
          f"| Stock futures, Rs 5,000 at the stop (charges only, no slippage) | {len(fut)} | {_fmt(pf(fut))} | {_fmt(statistics.mean(fut) if fut else None, 3)} | {_fmt(sum(x > 0 for x in fut) / len(fut) if fut else None, 1, True)} |", ""]
    # MFE/MAE
    mf = [t["mfe_R"] for t in tr if t.get("mfe_R") is not None]
    ma = [t["mae_R"] for t in tr if t.get("mae_R") is not None]
    kept = [t["kept"] for t in tr if t.get("kept") is not None]
    L += [f"**MFE / MAE** (spread marked at each bar's last traded minute, before exit costs): median MFE "
          f"{_fmt(statistics.median(mf) if mf else None)} R, median MAE {_fmt(statistics.median(ma) if ma else None)} R. "
          f"Trades that reached the 0.60 ATR lock: {len(kept)}; median share of the stock's peak move kept "
          f"{_fmt(statistics.median(kept) if kept else None, 1, True)}.", ""]
    for name, groups in breakdowns(tr).items():
        L += [f"**By {name}:**", "", "| Bucket | n | PF | mean R |", "|---|---|---|---|"]
        for k, xs in groups.items():
            L.append(f"| {k} | {len(xs)} | {_fmt(pf(xs))} | {_fmt(statistics.mean(xs), 3)} |")
        L.append("")
    return L


# ─── git guards ──────────────────────────────────────────────────────────────

def committed_clean(path: Path) -> bool:
    rel = str(path.relative_to(ROOT)).replace("\\", "/")
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=ROOT, capture_output=True).returncode == 0
    clean = subprocess.run(["git", "status", "--porcelain", "--", rel], cwd=ROOT, capture_output=True,
                           text=True).stdout.strip() == ""
    return tracked and clean


def load_calibration() -> dict:
    if not C.CAL.exists() or not committed_clean(C.CAL):
        raise SystemExit(f"{C.CAL.relative_to(ROOT)} must exist and be committed before any P&L (prereg). Run "
                         "research.intraday_funnel.calibrate on the 5-session samples and commit the file.")
    return C.load()


# ─── commands ────────────────────────────────────────────────────────────────

def _json_safe(o):
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
        return str(o)
    if isinstance(o, dict):
        return {str(k): _json_safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_json_safe(v) for v in o]
    return o


def write_trades(rows: list[dict], path: Path) -> None:
    cols = ["sym", "day", "side", "n", "status", "trig_bar", "entry_bar", "exit_bar", "exit_reason", "exit_at",
            "entry_stock", "exit_stock", "atr", "raw_f", "age", "vol_x", "rvol", "vwap_atr", "lot", "long_k", "short_k",
            "width", "long_in", "short_in", "long_out", "short_out", "exit_min", "late", "half_in", "ba_bucket",
            "debit", "risk_rs", "gross", "charges", "net", "net_rs", "R", "R2", "atm_R", "fut_R", "mfe_R", "mae_R",
            "mfe_atr", "mae_atr", "move_atr", "kept", "bps_notional"]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def cmd_discovery(doc: Optional[Path]) -> int:
    from research.atr_vwap.run import alpha50_monthly
    cal = load_calibration()
    if (OUT / "results_discovery.json").exists():
        raise SystemExit("results_discovery.json exists: discovery has run. Not re-run.")
    book = OptionBook(OPTS)
    print(f"options: {len(book.off)} contracts, {book.dupes} duplicate rows resolved, {book.nocode} still without a code")
    rows, plc = build(*DISC, cal, book)
    a50 = alpha50_monthly()
    res, L = {}, []
    doc = doc or ROOT / "docs" / f"INTRADAY_FUNNEL_RESULTS_{date.today().isoformat()}.md"
    for side in SIDES:
        cell = [r for r in rows if r["side"] == side]
        tr = [r for r in cell if r.get("status") == "traded"]
        g = grade_discovery(tr, plc, a50)
        res[side] = g
        L += cell_lines(side, cell, g)
    write_trades(rows, OUT / "trades_discovery.csv")
    head = ["# Intraday funnel on F&O stocks: results (confirmation round)", "",
            "Pre-registration: `docs/INTRADAY_FUNNEL_PREREG_2026-12-18.md` (signed off 2026-12-18, amended 2026-12-20). "
            "Code: `research/intraday_funnel/run.py`, `engine.py`; the rule is `core/ops/intraday_watch.py` as deployed. "
            f"Bid-ask: `research/intraday_funnel/spread_calibration.json` (frozen {cal.get('frozen_at')}, "
            f"{cal.get('n_quotes')} quotes over {len(cal.get('sessions', []))} sessions; p75 by moneyness bucket: "
            + ", ".join(f"{k} {v['p75']:.2%}" for k, v in cal["buckets"].items()) + ").", "",
            f"## Discovery {DISC[0]} .. {DISC[1]} (written before the holdout was priced)", "",
            f"Run {datetime.now():%Y-%m-%d %H:%M} IST. Options: {len(book.off)} contracts.", ""]
    pending = ["## Not computed in this run", "",
               "These reported (ungraded) items need option bars outside the fetch (other stocks, other days):",
               "the selection placebo, the two ablations (trigger without the armed filters; armed state alone), "
               "the 3-session hold on the spread, and the 2026-12-18 live session.", ""]
    doc.write_text("\n".join(head + L + pending) + "\n", encoding="utf-8")
    (OUT / "results_discovery.json").write_text(json.dumps(_json_safe(dict(doc=str(doc.relative_to(ROOT)), grade=res,
                                                                          calibration_sha=cal.get("samples_sha256"))), indent=1))
    for side in SIDES:
        g = res[side]
        print(f"{side}: n {g['all']['n']} PF {_fmt(g['all']['pf'])} mean {_fmt(g['all']['mean'], 3)} R; "
              + " ".join(f"R{i} {'P' if g[f'R{i}'] else 'F'}" for i in range(1, 7)))
    print(f"-> {doc}. Commit it, then run `holdout` once.")
    return 0


def cmd_holdout() -> int:
    disc = OUT / "results_discovery.json"
    if not disc.exists():
        raise SystemExit("discovery has not run.")
    info = json.loads(disc.read_text())
    doc = ROOT / info["doc"]
    if not committed_clean(doc):
        raise SystemExit(f"{info['doc']} must be committed (the discovery gate on record) before the holdout runs.")
    if (OUT / "results_holdout.json").exists():
        raise SystemExit("results_holdout.json exists: the holdout gets one run. Not re-run.")
    cal = load_calibration()
    if cal.get("samples_sha256") != info.get("calibration_sha"):
        raise SystemExit("the calibration changed since discovery.")
    book = OptionBook(OPTS)
    rows, _ = build(*HOLD, cal, book)
    res, L = {}, [f"## Holdout {HOLD[0]} .. {HOLD[1]} (one run, {datetime.now():%Y-%m-%d %H:%M} IST)", "",
                  "| Cell | n | PF | mean R | PF at 2x costs | Net Rs | R7 (PF > 1 and mean R > 0) | Discovery R1-R6 | Cell verdict |",
                  "|---|---|---|---|---|---|---|---|---|"]
    for side in SIDES:
        cell = [r for r in rows if r["side"] == side]
        tr = [r for r in cell if r.get("status") == "traded"]
        g = grade_holdout(tr)
        res[side] = g
        d_ok = info["grade"][side]["pass_R1_R6"]
        m = g["all"]
        L.append(f"| {side} | {m['n']} | {_fmt(m['pf'])} | {_fmt(m['mean'], 3)} | {_fmt(g['x2']['pf'])} | {m['rs']:,.0f} | "
                 f"{'PASS' if g['R7'] else 'FAIL'} | {'pass' if d_ok else 'FAIL'} | **{'PASS' if g['R7'] and d_ok else 'FAIL'}** |")
        c = Counter(t.get("status") for t in cell)
        res[side]["counts"] = dict(c)
    L += ["", "Holdout counts: " + "; ".join(f"{s}: " + ", ".join(f"{k} {v}" for k, v in res[s]["counts"].items()) for s in SIDES), ""]
    write_trades(rows, OUT / "trades_holdout.csv")
    text = doc.read_text(encoding="utf-8")
    doc.write_text(text.rstrip("\n") + "\n\n" + "\n".join(L) + "\n", encoding="utf-8")
    (OUT / "results_holdout.json").write_text(json.dumps(_json_safe(res), indent=1))
    lab_trades()
    print("\n".join(L))
    return 0


def lab_trades() -> None:
    """research/lab/trades/intraday_funnel.csv: every priced trade, discovery then holdout, net Rs per one spread."""
    rows = []
    for tag in ("discovery", "holdout"):
        p = OUT / f"trades_{tag}.csv"
        if p.exists():
            rows += [dict(r, period=tag) for r in csv.DictReader(open(p, encoding="utf-8")) if r["status"] == "traded"]
    path = LAB / "trades" / "intraday_funnel.csv"
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["trade_id", "symbol", "side", "entry_time", "entry_price", "exit_time", "exit_price", "qty", "gross",
                    "cost", "net", "chart_symbol", "note"])
        for i, r in enumerate(rows, 1):
            lot = int(float(r["lot"]))
            gross = float(r["gross"]) * lot
            net = float(r["net_rs"])
            w.writerow([i, r["sym"], r["side"], f"{r['day']} {r['entry_bar']}", r["entry_stock"], f"{r['day']} {r['exit_bar']}",
                        r["exit_stock"], f"1 spread x {lot}", round(gross), round(gross - net), round(net), r["sym"],
                        f"{r['period']} · {r['long_k']}/{r['short_k']} · exit {r['exit_reason']} · {float(r['R']):+.2f} R"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("discovery", "holdout"))
    ap.add_argument("--doc", type=Path, default=None)
    a = ap.parse_args(argv)
    return cmd_discovery(a.doc) if a.cmd == "discovery" else cmd_holdout()


if __name__ == "__main__":
    raise SystemExit(main())
