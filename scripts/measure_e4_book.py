#!/usr/bin/env python3
"""
QuantOS desk edge E4, phase 2: the L-swing condor book on pledged-NIFTYBEES margin.
Pre-registration: docs/E4_PHASE2_PREREG_2026-11-30.md (signed off 5599a9a).

    python scripts/measure_e4_book.py --check     # counts only: positions, skips, wing walks, results rule, lot proxy
    python scripts/measure_e4_book.py --worked    # 5 cycles: legs, wings, margin, stop path (no book P&L)
    python scripts/measure_e4_book.py             # the full measurement, once

Per cycle (phase 1's E and X): the AMFI top-50 stocks with a future at E, in rank order, minus the
ex-ante results skips. Per stock, the L-swing short strike per side (phase 1 amendment 1, |delta| in
[0.07, 0.15], no walking), each turned into a vertical spread with the wing WING_N listed strikes
further out (walked out to the WING_MAX-th if untraded, else the side is not sold). 1 lot, <= 10
stocks, <= 3 per sector, and each new position must pass the margin rule at entry. A spread closes at
the first close where its loss reaches 3 x its credit, otherwise at X's close. Money is in rupees.
"""

from __future__ import annotations

import argparse
import csv
import math
import statistics
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import scripts.measure_largecap_condor as p1      # noqa: E402  phase 1: data, pricing, costs, L-swing
from core.fno import bhavcopy_futures as bf       # noqa: E402
from core.fno import bhavcopy_options as bo       # noqa: E402

# ---------------------------------------------------------------- frozen (prereg)
B = 1_000_000.0                  # book capital, rupees (amendment 2: was Rs 5L; sized from the data check counts)
COLL_FRAC = 0.60                 # held as NIFTYBEES, pledged
CASH0 = B * (1 - COLL_FRAC)
HAIRCUT = 0.06                   # ICICI Direct SAM haircut on NIFTYBEES (user, 2026-11-30)
STRESS_HAIRCUT = 0.12
STRESS_MARGIN = 1.5
STRESS_DAYS = ((date(2020, 2, 20), date(2020, 4, 30)), (date(2022, 5, 1), date(2022, 7, 15)),
               (date(2024, 6, 3), date(2024, 6, 7)))
CASH_SHARE = 0.50                # SEBI: cash >= 50% of margin
EXPOSURE = 0.02                  # exposure margin, fraction of F x lot
MARGIN_SCALE = 1.0               # broker check 2026-12-01: proxy 13% / 4% under ICICI (spread / condor), inside 20%: no scale
WING_N, WING_MAX = 5, 8
WINGS_REPORTED = (4, 6, 8)
STOP_X = 3.0                     # close when the loss reaches 3 x credit
MAX_POS, MAX_SECTOR = 10, 3
LOT_MCV = 735_000.0              # amendment 3: Rs 5L / 0.68, the median real lot ratio in the 2024-07..11 overlap (proxy was 32% short)
SKIP_PAD = 10                    # days either side for the predicted results date
N_TRIALS = 50                    # 46 on record + 4 wing books
DSR_PASS = 0.95
DD_MAX = 0.25
SECTOR_DIR = Path("data_cache/nse_sector_lists")
OUT = Path("research/e4")
CACHE = Path("data_cache/e4_book_cycles.pkl")    # market data only (no P&L); delete or --rebuild to refresh


# ---------------------------------------------------------------- pure rules (unit-tested)

def wing_strike(listed: list[float], traded: set, short_k: float, right: str,
                n: int = WING_N, max_n: int = WING_MAX) -> tuple[Optional[float], int]:
    """The n-th listed strike further out than short_k (puts: lower, calls: higher). If it did not
    trade, the next traded one out to the max_n-th. Returns (strike, its position) or (None, 0)."""
    out = sorted((k for k in listed if (k < short_k if right == "PE" else k > short_k)),
                 reverse=(right == "PE"))
    for i in range(n - 1, min(max_n, len(out))):
        if out[i] in traded:
            return out[i], i + 1
    return None, 0


def lot_proxy(f: float) -> int:
    """Before the bhavcopy carried lot sizes: ceil(LOT_MCV / F) rounded up to a multiple of 25."""
    return int(math.ceil(LOT_MCV / f / 25.0) * 25)


def margin_proxy(widths: list[float], lot: int, f: float, scale: float = MARGIN_SCALE) -> float:
    """Amendment 1 (ICICI, 2026-12-01: a RELIANCE condor is charged ~both sides): the sum of the open
    spreads' widths x lot, plus exposure margin of 2% of F x lot, times the calibration scale."""
    if not widths:
        return 0.0
    return (sum(widths) * lot + EXPOSURE * f * lot) * scale


def margin_ok(margin: float, collateral: float, haircut: float, cash: float) -> bool:
    """margin <= collateral after haircut + cash, and cash covers at least half of margin."""
    return margin <= collateral * (1 - haircut) + cash + 1e-9 and cash >= CASH_SHARE * margin - 1e-9


def quarter_end_before(d: date) -> date:
    q = [date(d.year - 1, 12, 31), date(d.year, 3, 31), date(d.year, 6, 30), date(d.year, 9, 30), date(d.year, 12, 31)]
    return max(x for x in q if x < d)


def sebi_window(q_end: date) -> tuple[date, date]:
    """Results deadline window for a quarter: (quarter end, quarter end + 45 days], 60 for March."""
    return q_end, q_end + timedelta(days=60 if q_end.month == 3 else 45)


def results_skip(events: list, e: date, x: date) -> tuple[bool, str]:
    """Ex-ante results rule. events: (period_end, broadcast datetime) for the stock. For each quarter
    whose SEBI window can reach (E - 10, X + 10]: if that quarter's prior-year result was broadcast
    before E, predicted = that broadcast + 364 days; skip if predicted is in (E - 10, X + 10].
    With no prior-year event, skip if (E, X] overlaps the quarter's SEBI window."""
    lo, hi = e - timedelta(days=SKIP_PAD), x + timedelta(days=SKIP_PAD)
    q = quarter_end_before(hi)
    quarters = []
    for _ in range(2):                                     # the latest two quarter ends before X + 10
        s, t = sebi_window(q)
        if s < hi and t > lo:
            quarters.append(q)
        q = quarter_end_before(q)
    why = "clear"
    for q in quarters:
        prior = [b for pe, b in events if abs((pe - q.replace(year=q.year - 1)).days) <= 5
                 and b < datetime.combine(e, p1.CLOSE)]
        if prior:
            pred = min(prior).date() + timedelta(days=364)
            if lo < pred <= hi:
                return True, "predicted"
        else:
            s, t = sebi_window(q)
            if s < x and t > e:
                return True, "SEBI window (no prior-year event)"
            why = "clear (no prior-year event)"
    return False, why


def max_drawdown(equity: list[float]) -> float:
    peak, dd = 0.0, 0.0
    for v in equity:
        peak = max(peak, v)
        dd = max(dd, peak - v)
    return dd


def _ninv(p: float) -> float:
    return statistics.NormalDist().inv_cdf(p)


def deflated_sharpe(returns: list[float], n_trials: int) -> dict:
    """Bailey & Lopez de Prado (2014). SR per period; expected max SR over n_trials with trial-SR
    variance 1/T; DSR = Phi((SR - SR0) sqrt(T - 1) / sqrt(1 - g3 SR + (g4 - 1)/4 SR^2))."""
    t = len(returns)
    mu = statistics.mean(returns)
    sd = statistics.pstdev(returns)
    if t < 3 or sd == 0:
        return {"sr": float("nan"), "sr0": float("nan"), "dsr": float("nan"), "skew": 0.0, "kurt": 3.0, "T": t}
    sr = mu / sd
    z = [(r - mu) / sd for r in returns]
    g3 = sum(v ** 3 for v in z) / t
    g4 = sum(v ** 4 for v in z) / t
    gamma = 0.5772156649015329
    sr0 = math.sqrt(1.0 / t) * ((1 - gamma) * _ninv(1 - 1.0 / n_trials) + gamma * _ninv(1 - 1.0 / (n_trials * math.e)))
    den = 1 - g3 * sr + (g4 - 1) / 4 * sr * sr
    dsr = statistics.NormalDist().cdf((sr - sr0) * math.sqrt(t - 1) / math.sqrt(den)) if den > 0 else float("nan")
    return {"sr": sr, "sr0": sr0, "dsr": dsr, "skew": g3, "kurt": g4, "T": t}


def spread_cost(prem_s: float, px_s: float, prem_w: float, px_w: float, h: float, floor: float) -> float:
    """Per share: the short leg sold then bought back, the wing bought then sold (STT on its sale)."""
    return p1.leg_cost(prem_s, px_s, h, floor) + p1.leg_cost(px_w, prem_w, h, floor)


def spread_mark(ps: float, pw: float, width: float) -> float:
    """Buy-back of a vertical per share: short minus wing, clamped to [0, width] (settlement prices on
    untraded days can put the wing above the short)."""
    return min(max(ps - pw, 0.0), width)


def in_stress(d: date) -> bool:
    return any(a <= d <= b for a, b in STRESS_DAYS)


# ---------------------------------------------------------------- data per cycle

@dataclass
class Side:
    right: str
    short_k: float
    delta: float
    prem_s: float
    listed: list
    traded: set
    prem: dict                      # strike -> close at E (traded strikes beyond the short)


@dataclass
class Cand:
    symbol: str
    rank: int
    f: float
    lot: int
    lot_real: Optional[int]
    sector: str
    skip: bool
    skip_why: str
    actual_event: bool
    rsi_ok: Optional[bool]
    sides: dict = field(default_factory=dict)          # right -> Side
    side_why: dict = field(default_factory=dict)       # right -> reason not sold


@dataclass
class CycleData:
    expiry: date
    e: date
    x: date
    cands: list = field(default_factory=list)
    days: list = field(default_factory=list)           # sessions E+1..X
    px: dict = field(default_factory=dict)             # (sym, right, k) -> {day: price}
    fut: dict = field(default_factory=dict)            # sym -> {day: close}
    nifty: dict = field(default_factory=dict)          # day -> NIFTY near-month future close (incl. E)


def load_sectors() -> dict:
    """nifty50.csv's Industry first; any other sector list fills the gaps; else the stock is its own sector."""
    out = {}
    files = [SECTOR_DIR / "nifty50.csv"] + sorted(p for p in SECTOR_DIR.glob("*.csv") if p.name != "nifty50.csv")
    for p in files:
        if not p.exists():
            continue
        with open(p, encoding="utf-8", errors="replace") as fh:
            for r in csv.DictReader(fh):
                s = (r.get("Symbol") or "").strip()
                if s and s not in out:
                    out[s] = (r.get("Industry") or "").strip() or p.stem
    return out


# Amendment 3: stocks missing from today's NSE sector lists (merged, renamed or not in a sector index),
# with their NSE industry, so the 3-per-sector cap applies to them.
SECTOR_FIX = {"HDFC": "Financial Services", "LICI": "Financial Services", "ICICIPRULI": "Financial Services",
              "BANDHANBNK": "Financial Services", "IRFC": "Financial Services", "HDFCAMC": "Financial Services",
              "HAL": "Capital Goods", "LTIM": "Information Technology", "LTI": "Information Technology",
              "DMART": "Consumer Services", "BERGEPAINT": "Consumer Durables", "INFRATEL": "Telecommunication",
              "HYUNDAI": "Automobile and Auto Components"}


def sector_fixed(c) -> str:
    return SECTOR_FIX.get(c.symbol, c.sector) if c.sector.startswith("own:") else c.sector


def sector_of(sym: str, sectors: dict) -> str:
    for n in sorted(p1.names(sym)):
        if n in sectors:
            return sectors[n]
    return f"own:{sym}"


def nifty_close(text: str, d: date) -> Optional[float]:
    rows = [r for r in bf.parse_csv(text, d, ("NIFTY",), kind="index") if r.expiry >= d]
    return min(rows, key=lambda r: r.expiry).close if rows else None


def rsi_filter(lanes, sym: str, e: date) -> Optional[bool]:
    """Club filter (reported only): RSI(14) on the last 3 years of weekly closes and on the last
    2 years of daily closes (adjusted), both in [40, 60] at E."""
    import numpy as np
    from scripts.measure_base_entry import rsi
    ssym = next((n for n in sorted(p1.names(sym)) if n in lanes.have), None)
    if ssym is None:
        return None
    bars, _ = lanes._bars(ssym)
    b = [r for r in bars if r[0] <= e]
    if len(b) < 300:
        return None
    daily = np.array([r[3] for r in b if r[0] > e - timedelta(days=730)])
    wk = {}
    for r in b:
        if r[0] > e - timedelta(days=1095):
            wk[r[0].isocalendar()[:2]] = r[3]
    weekly = np.array([wk[k] for k in sorted(wk)])
    if len(daily) < 30 or len(weekly) < 30:
        return None
    rd, rw = rsi(daily)[-1], rsi(weekly)[-1]
    return bool(40 <= rd <= 60 and 40 <= rw <= 60)


def build() -> tuple[list[CycleData], Counter]:
    from core.fno import results_events as rev
    from core.reference.calendar import trading_days
    sessions = [d for d in trading_days(date(2019, 1, 1), p1.LAST_DAY)
                if d.weekday() < 5 and d not in p1.MUHURAT and (p1.RAW / f"{d:%Y%m%d}.zip").exists()]
    amfi = p1.load_amfi()
    sectors = load_sectors()
    ev = defaultdict(list)
    for x in rev.load_events():
        ev[x.symbol].append((x.period_end, x.broadcast))
    lanes = p1.Lanes(False)
    g = Counter()
    out = []
    for exp in p1.monthly_expiries(sessions):
        if exp >= p1.LAST_DAY:
            continue
        ex = p1.entry_exit(exp, sessions)
        if ex is None or ex[0] < p1.START:
            continue
        e, x = ex
        lst = amfi.get(p1.amfi_list_for(e))
        if not lst:
            g["cycle: no AMFI list"] += 1
            continue
        raw = p1.RAW / f"{e:%Y%m%d}.zip"
        text = bo.read_zip_text(raw.read_bytes())
        futs_e = {r.symbol: r for r in bf.parse_csv(text, e, None, kind="stock") if p1.same_month(r.expiry, exp)}
        uni = []
        for rank, sym in lst:
            hit = next((n for n in p1.names(sym) if n in futs_e), None)
            if hit and hit not in {u[1] for u in uni}:
                uni.append((rank, hit))
            if len(uni) == p1.UNIVERSE_N:
                break
        syms = {u[1] for u in uni}
        by_sym = defaultdict(list)
        for r in bo.parse_csv(text, e, syms):
            if p1.same_month(r.expiry, exp):
                by_sym[r.symbol].append(r)
        cy = CycleData(exp, e, x)
        cy.nifty[e] = nifty_close(text, e)
        t = (exp - e).days / 365
        for rank, sym in uni:
            fr = futs_e[sym]
            f = fr.close
            evs = [z for n in p1.names(sym) for z in ev.get(n, [])]
            skip, why = results_skip(evs, e, x)
            actual = p1.has_event([b for _, b in evs], e, x)
            c = Cand(sym, rank, f, fr.lot_size or lot_proxy(f), fr.lot_size, sector_of(sym, sectors),
                     skip, why, actual, rsi_filter(lanes, sym, e))
            lv, lwhy = swing_levels(lanes, sym, e)
            for right, level in (("PE", lv[0]), ("CE", lv[1])):
                if lwhy != "ok":
                    c.side_why[right] = f"lane: {lwhy}"
                    continue
                pk, reason = p1.pick_lane(by_sym[sym], f, t, right, level)
                if pk is None:
                    c.side_why[right] = reason
                    continue
                row, iv, d = pk
                rows = [r for r in by_sym[sym] if r.opt == right]
                beyond = [r for r in rows if (r.strike < row.strike if right == "PE" else r.strike > row.strike)]
                c.sides[right] = Side(right, row.strike, d, row.close, sorted({r.strike for r in rows}),
                                      {r.strike for r in beyond if r.volume > 0 and r.close > 0},
                                      {r.strike: r.close for r in beyond if r.volume > 0 and r.close > 0})
            cy.cands.append(c)
        lanes.save()
        # daily marks for every short strike and every wing candidate out to WING_MAX
        want = set()
        for c in cy.cands:
            for right, s in c.sides.items():
                want.add((c.symbol, right, s.short_k))
                out_k = sorted((k for k in s.listed if (k < s.short_k if right == "PE" else k > s.short_k)),
                               reverse=(right == "PE"))[:WING_MAX]
                want |= {(c.symbol, right, k) for k in out_k}
        cy.days = [s for s in sessions if e < s <= x]
        for s in cy.days:
            p = p1.RAW / f"{s:%Y%m%d}.zip"
            tx = bo.read_zip_text(p.read_bytes())
            cy.nifty[s] = nifty_close(tx, s)
            fs = {r.symbol: r.close for r in bf.parse_csv(tx, s, None, kind="stock") if p1.same_month(r.expiry, exp)}
            rows = {(r.symbol, r.opt, r.strike): r for r in bo.parse_csv(tx, s, {n for sy in syms for n in p1.exit_names(sy)})
                    if p1.same_month(r.expiry, exp)}
            for sym, right, k in want:
                n = next((nn for nn in p1.exit_names(sym) if nn in fs), None)
                if n is None:
                    continue
                cy.fut.setdefault(sym, {})[s] = fs[n]
                cy.px.setdefault((sym, right, k), {})[s] = p1.exit_price(rows.get((n, right, k)), fs[n], k, right)[0]
        if all(c.side_why.get("PE") == "lane: no L1 bar at E" for c in cy.cands):
            g[f"cycle dropped: no L1 bars at E ({exp})"] += 1     # the local store ends before E
            continue
        out.append(cy)
        print(f"{exp} E {e} X {x}: {len(cy.cands)} stocks, {sum(len(c.sides) for c in cy.cands)} sides",
              file=sys.stderr, flush=True)
    return out, g


def swing_levels(lanes, sym: str, e: date) -> tuple:
    ssym = next((n for n in sorted(p1.names(sym)) if n in lanes.have), None)
    if ssym is None:
        return (None, None), "not in the L1 store"
    bars, scale = lanes._bars(ssym)
    k = scale.get(e)
    if not k:
        return (None, None), "no L1 bar at E"
    lo, hi = p1.swing_lane(bars, e)
    return (None if lo is None else lo * k, None if hi is None else hi * k), "ok"


# ---------------------------------------------------------------- the book

@dataclass
class Spread:
    symbol: str
    right: str
    short_k: float
    wing_k: float
    wing_pos: int
    prem_s: float
    prem_w: float
    lot: int
    open: bool = True
    px_s: float = 0.0
    px_w: float = 0.0
    exit_day: Optional[date] = None
    reason: str = ""
    path: list = field(default_factory=list)          # (day, buy-back per share)
    bb: float = 0.0                                    # last buy-back, clamped to [0, width]

    @property
    def credit(self) -> float:
        return self.prem_s - self.prem_w

    @property
    def width(self) -> float:
        return abs(self.short_k - self.wing_k)

    def net(self, h: float, floor: float) -> float:
        return ((self.credit - self.bb) - spread_cost(self.prem_s, self.px_s, self.prem_w, self.px_w, h, floor)) * self.lot


@dataclass
class BookCycle:
    expiry: date
    e: date
    x: date
    positions: list = field(default_factory=list)      # [(Cand, [Spread])]
    counts: Counter = field(default_factory=Counter)
    shortfall: list = field(default_factory=list)      # days
    shortfall_stress: list = field(default_factory=list)
    equity: list = field(default_factory=list)         # (day, cumulative book P&L, MTM)
    margin_peak: float = 0.0
    pnl: float = 0.0
    leakage: list = field(default_factory=list)


def run_book(cycles: list[CycleData], wing_n: int = WING_N, rights=("PE", "CE"), rsi_only: bool = False,
             h: float = p1.H_OTM, floor: float = p1.MIN_HAIRCUT, scale: float = MARGIN_SCALE) -> list[BookCycle]:
    nifty0 = next((c.nifty.get(c.e) for c in cycles if c.nifty.get(c.e)), None)
    realized = 0.0
    out = []
    for cy in cycles:
        bc = BookCycle(cy.expiry, cy.e, cy.x)
        nf_e = cy.nifty.get(cy.e) or nifty0
        coll = B * COLL_FRAC * nf_e / nifty0
        margin_used, per_sector = 0.0, Counter()
        for c in cy.cands:
            if c.skip:
                bc.counts[f"stock: results skip ({c.skip_why})"] += 1
                continue
            if rsi_only and not c.rsi_ok:
                bc.counts["stock: RSI filter"] += 1
                continue
            lot = c.lot_real or lot_proxy(c.f)
            spreads = []
            for right in rights:
                s = c.sides.get(right)
                if s is None:
                    bc.counts[f"side {right}: {c.side_why.get(right, 'no lane')}"] += 1
                    continue
                wk, pos = wing_strike(s.listed, s.traded, s.short_k, right, wing_n, max(WING_MAX, wing_n))
                if wk is None:
                    bc.counts[f"side {right}: no traded wing"] += 1
                    continue
                if pos > wing_n:
                    bc.counts["wing walked out"] += 1
                sp = Spread(c.symbol, right, s.short_k, wk, pos, s.prem_s, s.prem[wk], lot)
                if sp.credit <= 0:
                    bc.counts[f"side {right}: no net credit"] += 1
                    continue
                spreads.append(sp)
            if not spreads:
                continue
            if len(bc.positions) >= MAX_POS:
                bc.counts["stock: book full"] += 1
                continue
            if per_sector[sector_fixed(c)] >= MAX_SECTOR:
                bc.counts["stock: sector cap"] += 1
                continue
            m = margin_proxy([sp.width for sp in spreads], lot, c.f, scale)
            if not margin_ok(margin_used + m, coll, HAIRCUT, CASH0 + realized):
                bc.counts["stock: margin at entry"] += 1
                continue
            margin_used += m
            per_sector[sector_fixed(c)] += 1
            bc.positions.append((c, spreads))
            bc.counts["positions"] += 1
            bc.counts[f"single vertical {spreads[0].right}" if len(spreads) == 1 else "condors"] += 1
            if c.actual_event:
                bc.leakage.append(c.symbol)
        bc.margin_peak = margin_used
        for d in cy.days:
            mtm, margin, margin_st = 0.0, 0.0, 0.0
            for c, spreads in bc.positions:
                f = cy.fut.get(c.symbol, {}).get(d, c.f)
                widths = []
                for sp in spreads:
                    if not sp.open:
                        continue
                    ps = cy.px.get((c.symbol, sp.right, sp.short_k), {}).get(d)
                    pw = cy.px.get((c.symbol, sp.right, sp.wing_k), {}).get(d)
                    if ps is None or pw is None:
                        continue                       # no future that day (rename gap): carry the last mark
                    sp.px_s, sp.px_w = ps, pw
                    bb = sp.bb = spread_mark(ps, pw, sp.width)
                    sp.path.append((d, bb))
                    if bb - sp.credit >= STOP_X * sp.credit:
                        sp.open, sp.exit_day, sp.reason = False, d, "stop"
                        realized += sp.net(h, floor)
                        continue
                    if d == cy.x:
                        sp.open, sp.exit_day, sp.reason = False, d, "expiry-eve"
                        realized += sp.net(h, floor)
                        continue
                    widths.append(sp.width)
                    mtm += (sp.credit - bb) * sp.lot
                m = margin_proxy(widths, spreads[0].lot, f, scale)
                margin += m
                margin_st += m * (STRESS_MARGIN if in_stress(d) else 1.0)
            nf = cy.nifty.get(d) or nf_e
            collat = B * COLL_FRAC * nf / nifty0
            cash = CASH0 + realized + mtm
            if margin and not margin_ok(margin, collat, HAIRCUT, cash):
                bc.shortfall.append(d)
            if margin_st and not margin_ok(margin_st, collat, STRESS_HAIRCUT if in_stress(d) else HAIRCUT, cash):
                bc.shortfall_stress.append(d)
            bc.equity.append((d, realized + mtm))
        for c, spreads in bc.positions:                # anything left open (no mark on X): close at last mark
            for sp in spreads:
                if sp.open:
                    sp.open, sp.exit_day, sp.reason = False, cy.x, "last mark"
                    realized += sp.net(h, floor)
        bc.pnl = sum(sp.net(h, floor) for _, sps in bc.positions for sp in sps)
        out.append(bc)
    return out


def monthly(book: list[BookCycle]) -> list[float]:
    return [bc.pnl / B for bc in book]


def verdict(book: list[BookCycle], book_2h: list[BookCycle]) -> dict:
    r = monthly(book)
    d = deflated_sharpe(r, N_TRIALS)
    first = [bc.pnl / B for bc in book if bc.expiry < p1.HALF_SPLIT]
    second = [bc.pnl / B for bc in book if bc.expiry >= p1.HALF_SPLIT]
    eq = [v for bc in book for _, v in bc.equity]
    dd = max_drawdown([0.0] + eq)
    r2 = monthly(book_2h)
    sf = sum(len(bc.shortfall) for bc in book)
    sfs = sum(len(bc.shortfall_stress) for bc in book)
    checks = {
        "1 money (mean > 0, DSR > 0.95)": statistics.mean(r) > 0 and d["dsr"] > DSR_PASS,
        "2 both halves > 0": statistics.mean(first) > 0 and statistics.mean(second) > 0,
        "3 > 0 at 2 x h_otm": statistics.mean(r2) > 0,
        "4 max drawdown <= 25% of B": dd <= DD_MAX * B,
        "5 no margin shortfall (normal and stress)": sf == 0 and sfs == 0,
    }
    return {"mean": statistics.mean(r), "t": p1.tstat(r), "dsr": d, "first": statistics.mean(first),
            "second": statistics.mean(second), "mean_2h": statistics.mean(r2), "dd": dd,
            "shortfall": sf, "shortfall_stress": sfs, "checks": checks, "pass": all(checks.values()),
            "cycles": len(r)}


# ---------------------------------------------------------------- reports

def check_report(cycles: list[CycleData], g: Counter) -> list[str]:
    book = run_book(cycles)
    tot = Counter()
    for bc in book:
        tot.update(bc.counts)
    pos = [bc.counts["positions"] for bc in book]
    conf = Counter()
    lot_err = []
    for cy in cycles:
        for c in cy.cands:
            conf[(c.skip, c.actual_event)] += 1
            if c.lot_real:
                lot_err.append((cy.e < date(2024, 11, 20), lot_proxy(c.f) / c.lot_real - 1))
    out = ["# E4 phase 2 data check (counts only, no P&L)", "",
           f"cycles {len(cycles)} ({cycles[0].expiry} .. {cycles[-1].expiry}); global {dict(g)}",
           f"positions per cycle: mean {statistics.mean(pos):.1f}, min {min(pos)}, max {max(pos)}; "
           f"cycles with none {sum(1 for p in pos if p == 0)}", ""]
    out += [f"  {k}: {v}" for k, v in sorted(tot.items())]
    out += ["", "ex-ante results rule vs actual broadcasts (stock-cycles in the universe):",
            f"  skipped & event {conf[(True, True)]}; skipped, no event {conf[(True, False)]}; "
            f"traded but event (leakage) {conf[(False, True)]}; traded, no event {conf[(False, False)]}"]
    why = Counter(c.skip_why for cy in cycles for c in cy.cands)
    out += [f"  rule outcome: {dict(why)}"]
    for era, name in ((True, "before 2024-11-20 (Rs 5L minimum contract value)"), (False, "from 2024-11-20 (Rs 15L)")):
        xs = [v for a, v in lot_err if a == era]
        if xs:
            out += [f"lot proxy vs bhavcopy lot, {name}: {len(xs)} stock-cycles, mean error {statistics.mean(xs):+.1%}, "
                    f"median {statistics.median(xs):+.1%}, min {min(xs):+.1%}, max {max(xs):+.1%}"]
    qual = [bc.counts["positions"] + bc.counts["stock: book full"] + bc.counts["stock: margin at entry"]
            + bc.counts["stock: sector cap"] for bc in book]
    out += [f"stocks qualifying per cycle (before book, sector and margin caps): median {statistics.median(qual):g}, "
            f"mean {statistics.mean(qual):.1f}, 90th pct {sorted(qual)[int(0.9 * len(qual))]}"]
    peaks = [bc.margin_peak for bc in book]
    out += ["", f"entry margin: mean Rs {statistics.mean(peaks):,.0f}, max Rs {max(peaks):,.0f} "
                f"(cash limit at start Rs {CASH0 / CASH_SHARE:,.0f})"]
    return out


def worked(cycles: list[CycleData]) -> list[str]:
    book = run_book(cycles)
    out = ["# E4 phase 2 worked cases (legs, wings, margin, stop path; no book P&L)", ""]
    picks = [bc for bc in book if bc.positions]
    idx = sorted({0, len(picks) // 4, len(picks) // 2, 3 * len(picks) // 4, len(picks) - 1})
    for bc in [picks[i] for i in idx]:
        out.append(f"## {bc.expiry}: E {bc.e}, X {bc.x}, {len(bc.positions)} positions, entry margin Rs {bc.margin_peak:,.0f}")
        for c, sps in bc.positions[:4]:
            m = margin_proxy([sp.width for sp in sps], sps[0].lot, c.f)
            out.append(f"- {c.symbol} (rank {c.rank}, {sector_fixed(c)}) F {c.f:g}, lot {sps[0].lot}"
                       f"{'' if c.lot_real else ' (proxy)'}, margin Rs {m:,.0f}")
            for sp in sps:
                path = ", ".join(f"{d:%m-%d} {v:.2f}" for d, v in sp.path[::3])
                out.append(f"  - {sp.right}: sell {sp.short_k:g} @ {sp.prem_s:g}, buy {sp.wing_k:g} @ {sp.prem_w:g} "
                           f"(wing #{sp.wing_pos}); credit {sp.credit:.2f}, stop at buy-back {sp.credit * (1 + STOP_X):.2f}; "
                           f"exit {sp.exit_day} ({sp.reason}); path {path}")
        out.append("")
    return out


def _line(name: str, book: list[BookCycle]) -> str:
    r = monthly(book)
    eq = [v for bc in book for _, v in bc.equity]
    stops = sum(1 for bc in book for _, sps in bc.positions for sp in sps if sp.reason == "stop")
    n = sum(len(sps) for bc in book for _, sps in bc.positions)
    return (f"| {name} | {statistics.mean(r) * 1e4:+.1f} | {p1.tstat(r):.2f} | {deflated_sharpe(r, N_TRIALS)['dsr']:.3f} | "
            f"{max_drawdown([0.0] + eq):,.0f} | {sum(bc.pnl for bc in book):,.0f} | {n} | {stops} | "
            f"{sum(len(bc.shortfall) for bc in book)} / {sum(len(bc.shortfall_stress) for bc in book)} |")


def full_report(cycles: list[CycleData]) -> list[str]:
    book = run_book(cycles)
    book2 = run_book(cycles, h=2 * p1.H_OTM, floor=0.05)
    v = verdict(book, book2)
    d = v["dsr"]
    out = ["# E4 phase 2 full run", "",
           f"cycles {v['cycles']}; monthly net return on B: mean {v['mean'] * 1e4:+.1f} bps (t {v['t']:.2f}); "
           f"SR {d['sr']:.3f}/month vs SR0 {d['sr0']:.3f} (N {N_TRIALS}); DSR {d['dsr']:.3f}; skew {d['skew']:.2f}, kurt {d['kurt']:.2f}",
           f"halves {v['first'] * 1e4:+.1f} / {v['second'] * 1e4:+.1f} bps; at 2 x h_otm {v['mean_2h'] * 1e4:+.1f} bps; "
           f"max drawdown Rs {v['dd']:,.0f} ({v['dd'] / B:.1%} of B); shortfall days {v['shortfall']} (stress {v['shortfall_stress']})", ""]
    out += [f"- {k}: {'holds' if ok else 'FAILS'}" for k, ok in v["checks"].items()]
    out += ["", f"**VERDICT: {'PASS' if v['pass'] else 'FAIL'}**", "",
            "| Book | Mean bps/month | t | DSR | Max DD Rs | Total Rs | Spreads | Stops | Shortfall days (normal / stress) |",
            "|---|---|---|---|---|---|---|---|---|", _line("wing 5 (scored)", book)]
    for w in WINGS_REPORTED:
        out.append(_line(f"wing {w}", run_book(cycles, wing_n=w)))
    out.append(_line("puts only", run_book(cycles, rights=("PE",))))
    out.append(_line("calls only", run_book(cycles, rights=("CE",))))
    out.append(_line("RSI filter", run_book(cycles, rsi_only=True)))
    out.append(_line("wing 5 at 2 x h_otm", book2))
    out += ["", "| Year | Cycles | Book Rs | Mean bps/month | Spreads | Stops |", "|---|---|---|---|---|---|"]
    by = defaultdict(list)
    for bc in book:
        by[bc.expiry.year].append(bc)
    for y, bcs in sorted(by.items()):
        out.append(f"| {y} | {len(bcs)} | {sum(b.pnl for b in bcs):,.0f} | {statistics.mean(b.pnl / B for b in bcs) * 1e4:+.1f} | "
                   f"{sum(len(s) for b in bcs for _, s in b.positions)} | "
                   f"{sum(1 for b in bcs for _, s in b.positions for sp in s if sp.reason == 'stop')} |")
    worst = sorted(book, key=lambda b: b.pnl)[:10]
    out += ["", "Worst 10 cycles: " + "; ".join(f"{b.expiry:%Y-%m} Rs {b.pnl:,.0f}" for b in worst)]
    leak = [(bc, c, sps) for bc in book for c, sps in bc.positions if c.actual_event]
    out += [f"Leakage (results inside a traded window): {len(leak)} positions, "
            f"Rs {sum(sp.net(p1.H_OTM, p1.MIN_HAIRCUT) for _, _, sps in leak for sp in sps):,.0f}"]
    st = [d for bc in book for d in bc.shortfall_stress]
    out += [f"Stress shortfall days: {', '.join(str(d) for d in st[:20])}{' ...' if len(st) > 20 else ''}"]
    nf0 = next(c.nifty[c.e] for c in cycles if c.nifty.get(c.e))
    nf1 = next(c.nifty[d] for c in reversed(cycles) for d in reversed(c.days) if c.nifty.get(d))
    hold = B * COLL_FRAC * nf1 / nf0 + CASH0
    opt = sum(bc.pnl for bc in book)
    out += ["", f"Combined account ({cycles[0].e} .. {cycles[-1].x}): NIFTYBEES 60% + cash 40% alone Rs {hold:,.0f}; "
                f"with the option book Rs {hold + opt:,.0f}; all in NIFTYBEES Rs {B * nf1 / nf0:,.0f} (NIFTY near-month future as proxy)"]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--worked", action="store_true")
    ap.add_argument("--rebuild", action="store_true", help="re-read the bhavcopies instead of the cache")
    a = ap.parse_args(argv)
    import pickle
    if CACHE.exists() and not a.rebuild:
        cycles, g = pickle.loads(CACHE.read_bytes())
    else:
        cycles, g = build()
        CACHE.write_bytes(pickle.dumps((cycles, g)))
    if a.check:
        out = check_report(cycles, g)
    elif a.worked:
        out = worked(cycles)
    else:
        out = full_report(cycles)
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
