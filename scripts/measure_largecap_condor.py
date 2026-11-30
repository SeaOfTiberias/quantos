#!/usr/bin/env python3
"""
QuantOS desk edge E4, phase 1: are far out-of-the-money options on India's largest stocks overpriced?
Pre-registration: docs/E4_LARGECAP_CONDOR_PREREG_2026-11-29.md.

    python scripts/measure_largecap_condor.py --check     # cycle, leg, skip and fallback counts only, no P&L
    python scripts/measure_largecap_condor.py --worked    # 5 stock-cycles by hand (gross only)
    python scripts/measure_largecap_condor.py             # the full measurement (after sign-off + h_otm committed)

Per cycle (one monthly stock-option expiry): E = first session with <= 21 calendar days to expiry,
X = last session before expiry. Universe = the 50 highest-ranked stocks on the AMFI list in force
at E that have a stock future of that expiry at E. Per stock and side, sell the out-of-the-money
strike (traded at E) whose Black-76 |delta| (r = 0, IV from its own close) is nearest 0.10 within
[0.07, 0.15], ties further from F; buy it back at X's close (else settlement, else intrinsic).
Stock-cycles with a results broadcast after E's close and at or before X's close are excluded.
"""

from __future__ import annotations

import argparse
import csv
import math
import statistics
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.fno import bhavcopy_futures as bf      # noqa: E402
from core.fno import bhavcopy_options as bo      # noqa: E402

START, LAST_DAY = date(2019, 2, 11), date(2026, 11, 27)
HALF_SPLIT = date(2023, 1, 1)
ENTRY_DTE = 21
TARGET_DELTA, DELTA_LO, DELTA_HI = 0.10, 0.07, 0.15
UNIVERSE_N = 50
COST_DATE = date(2026, 4, 1)                     # verdict costs: today's rates
STAMP_BUY = 0.00003                              # stamp duty on option buys, 0.003% of premium
MIN_HAIRCUT = 0.025                              # half the Rs0.05 tick
H_OTM = 0.0373                                   # half-spread fraction from the 2026-11-30 calibration; set before the run
T_PASS = 2.0
STOP_MULT = 4.0                                  # buy-back at 4x credit = a 3x-credit loss (spec's stop), reported only
CLOSE = time(15, 30)
RAW = Path("data_cache/nse_bhavcopy/raw")
AMFI_DIR = Path("data_cache/amfi_mcap")
# E1 amendment 1: Muhurat sessions are dropped from the session list.
MUHURAT = {date(2019, 10, 27), date(2020, 11, 14), date(2021, 11, 4), date(2022, 10, 24), date(2023, 11, 12),
           date(2024, 11, 1), date(2025, 10, 21), date(2026, 11, 8)}


# ---------------------------------------------------------------- pricing (Black-76, r = 0)

def _ncdf(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def b76_price(f: float, k: float, t: float, vol: float, right: str) -> float:
    if t <= 0 or vol <= 0:
        return max(f - k, 0.0) if right == "CE" else max(k - f, 0.0)
    sq = vol * math.sqrt(t)
    d1 = (math.log(f / k) + 0.5 * vol * vol * t) / sq
    d2 = d1 - sq
    if right == "CE":
        return f * _ncdf(d1) - k * _ncdf(d2)
    return k * _ncdf(-d2) - f * _ncdf(-d1)


def b76_delta(f: float, k: float, t: float, vol: float, right: str) -> float:
    d1 = (math.log(f / k) + 0.5 * vol * vol * t) / (vol * math.sqrt(t))
    return _ncdf(d1) if right == "CE" else _ncdf(d1) - 1.0


def b76_iv(price: float, f: float, k: float, t: float, right: str) -> Optional[float]:
    """Bisection on [0.01, 5.0]; None if the price is at/below intrinsic or above the 500% price."""
    intrinsic = max(f - k, 0.0) if right == "CE" else max(k - f, 0.0)
    if t <= 0 or price <= intrinsic + 1e-9:
        return None
    lo, hi = 0.01, 5.0
    if b76_price(f, k, t, hi, right) < price or b76_price(f, k, t, lo, right) > price:
        return None
    for _ in range(100):
        mid = (lo + hi) / 2
        if b76_price(f, k, t, mid, right) > price:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


# ---------------------------------------------------------------- rules

def pick_leg(opts: list, f: float, t: float, right: str) -> Optional[tuple]:
    """(row, iv, delta) for the traded out-of-the-money strike with |delta| nearest TARGET_DELTA within
    [DELTA_LO, DELTA_HI]; ties go to the strike further from f. None if none qualifies."""
    best = None
    for r in opts:
        if r.opt != right or r.volume <= 0 or r.close <= 0:
            continue
        if (right == "PE" and r.strike >= f) or (right == "CE" and r.strike <= f):
            continue
        iv = b76_iv(r.close, f, r.strike, t, right)
        if iv is None:
            continue
        d = abs(b76_delta(f, r.strike, t, iv, right))
        if not DELTA_LO <= d <= DELTA_HI:
            continue
        key = (round(abs(d - TARGET_DELTA), 9), -abs(r.strike - f))     # rounded so float noise isn't a tie-break
        if best is None or key < best[0]:
            best = (key, r, iv, d)
    return best[1:] if best else None


def exit_price(row, f_close: float, strike: float, right: str) -> tuple[float, str]:
    """Close if traded, else NSE settlement, else intrinsic against the future's close."""
    if row is not None and row.volume > 0 and row.close > 0:
        return row.close, "close"
    if row is not None and row.settle > 0:
        return row.settle, "settle"
    return (max(f_close - strike, 0.0) if right == "CE" else max(strike - f_close, 0.0)), "intrinsic"


def leg_cost(prem: float, px: float, h: float, floor: float = MIN_HAIRCUT) -> float:
    """Round trip per share at 2026 rates: sell to open (STT on premium), buy back (no STT, stamp duty),
    plus the spread haircut max(h * price, MIN_HAIRCUT) on each side."""
    from core.options.vrp.costs import entry_leg_cost
    sell = entry_leg_cost(prem, COST_DATE).total
    b = entry_leg_cost(px, COST_DATE)
    buy = b.total - b.stt + STAMP_BUY * px
    return sell + buy + max(h * prem, floor) + max(h * px, floor)


def amfi_list_for(d: date) -> str:
    """Name of the AMFI list in force on d: the H1 list (Jan-Jun avg) applies from 1 Aug, H2 from 1 Feb next year."""
    if d.month >= 8:
        return f"{d.year}H1"
    if d.month >= 2:
        return f"{d.year - 1}H2"
    return f"{d.year - 1}H1"


def entry_exit(expiry: date, sessions: list[date]) -> Optional[tuple[date, date]]:
    """E = first session with (expiry - session).days <= ENTRY_DTE, X = last session before expiry."""
    before = [s for s in sessions if s < expiry]
    if not before:
        return None
    e = next((s for s in before if (expiry - s).days <= ENTRY_DTE), None)
    if e is None or e >= before[-1]:
        return None
    return e, before[-1]


def has_event(times: list[datetime], e: date, x: date) -> bool:
    lo, hi = datetime.combine(e, CLOSE), datetime.combine(x, CLOSE)
    return any(lo < t <= hi for t in times)


def tstat(xs: list[float]) -> float:
    if len(xs) < 3:
        return float("nan")
    sd = statistics.stdev(xs)
    return statistics.mean(xs) / (sd / math.sqrt(len(xs))) if sd else float("nan")


# ---------------------------------------------------------------- data

ALIASES = {"ZOMATO": "ETERNAL", "TATAGLOBAL": "TATACONSUM", "MCDOWELL-N": "UNITDSPR", "LTI": "LTIM",
           "ADANITRANS": "ADANIENSOL", "INFRATEL": "INDUSTOWER", "CADILAHC": "ZYDUSLIFE", "MOTHERSUMI": "MOTHERSON",
           "SRTRANSFIN": "SHRIRAMFIN", "TATAMOTORS": "TMPV"}


def names(sym: str) -> set[str]:
    out = {sym}
    for a, b in ALIASES.items():
        if sym in (a, b):
            out |= {a, b}
    return out


# Pure renames (same contract, same strikes): a leg opened under the old symbol is priced under the new one.
# Demergers and mergers (TATAMOTORS -> TMPV with adjusted strikes, HDFC into HDFCBANK) are not: those legs drop.
NOT_RENAMES = {"TATAMOTORS"}


def exit_names(sym: str) -> list[str]:
    return [sym] + ([] if sym in NOT_RENAMES else sorted(names(sym) - {sym}))


def same_month(a: date, b: date) -> bool:
    """Stock F&O has one contract per month, so the month identifies it even when NSE moves its printed
    expiry mid-life (2023-06-29 became 06-28)."""
    return (a.year, a.month) == (b.year, b.month)


def load_amfi() -> dict[str, list[tuple[int, str]]]:
    out = {}
    for p in sorted(AMFI_DIR.glob("amfi_*.csv")):
        rows = []
        with open(p, encoding="utf-8", errors="replace") as fh:   # 2023H2 has stray cp1252 bytes in names
            for r in csv.DictReader(fh):
                sym = (r.get("nse_symbol") or "").strip() or ((r.get("symbols") or "").split() or [""])[-1]
                if sym and (r.get("rank") or "").strip().isdigit():
                    rows.append((int(r["rank"]), sym))
        out[p.stem.replace("amfi_", "")] = sorted(rows)
    return out


def read_day(d: date, symbols: Optional[set] = None):
    p = RAW / f"{d:%Y%m%d}.zip"
    if not p.exists():
        return None
    text = bo.read_zip_text(p.read_bytes())
    futs = bf.parse_csv(text, d, None, kind="stock")
    opts = bo.parse_csv(text, d, symbols) if symbols else []
    return futs, opts


def monthly_expiries(sessions: list[date]) -> list[date]:
    """The last stock-option expiry of each calendar month, as printed in the bhavcopy (one file per month)."""
    seen, firsts = set(), {}
    for s in sessions:
        firsts.setdefault((s.year, s.month), s)
    for s in firsts.values():
        p = RAW / f"{s:%Y%m%d}.zip"
        if p.exists():
            seen |= {r.expiry for r in bo.parse_csv(bo.read_zip_text(p.read_bytes()), s, ["RELIANCE"])}
    last = {}
    for x in seen:
        k = (x.year, x.month)
        last[k] = max(last.get(k, x), x)
    # NSE sometimes moves an expiry after the month's first file (2023-06-29 -> 06-28, a holiday shift):
    # re-read the expiry from the last file before it, until the date is stable.
    for k, x in list(last.items()):
        for _ in range(3):
            prior = [s for s in sessions if s < x]
            if not prior:
                break
            s = prior[-1]
            exps = {r.expiry for r in bo.parse_csv(bo.read_zip_text((RAW / f"{s:%Y%m%d}.zip").read_bytes()), s, ["RELIANCE"])
                    if (r.expiry.year, r.expiry.month) == k}
            if not exps or x in exps:
                break
            x = max(exps)
        last[k] = x
    return sorted(last.values())


# ---------------------------------------------------------------- measurement

@dataclass
class Leg:
    symbol: str
    rank: int
    right: str
    strike: float
    f_e: float
    t: float
    iv: float
    delta: float
    prem: float
    px: float = 0.0
    px_how: str = ""
    f_x: float = 0.0
    f_exp: Optional[float] = None
    max_buyback: float = 0.0
    arm: str = "delta"

    def gross(self) -> float:                      # per share
        return self.prem - self.px

    def net_bps(self, h: float, floor: float = MIN_HAIRCUT) -> float:
        return (self.gross() - leg_cost(self.prem, self.px, h, floor)) / self.f_e * 1e4


@dataclass
class Cycle:
    expiry: date
    e: date
    x: date
    legs: list = field(default_factory=list)          # scored
    excluded: list = field(default_factory=list)      # results stock-cycles (reported only)
    counts: Counter = field(default_factory=Counter)
    arms: dict = field(default_factory=lambda: defaultdict(list))       # lane arm / "panel" -> scored legs
    arms_excluded: dict = field(default_factory=lambda: defaultdict(list))

    def net_bps(self, h: float, legs: Optional[list] = None, floor: float = MIN_HAIRCUT) -> Optional[float]:
        by = defaultdict(float)
        for lg in (self.legs if legs is None else legs):
            by[lg.symbol] += lg.net_bps(h, floor)
        return statistics.mean(by.values()) if by else None


# ---------------------------------------------------------------- amendment 1: support/resistance lanes

LANES = ("L-swing", "L-pivot", "L-map", "L-atr")
SWING_N, ATR_N = 20, 14
T_LANE = 2.5                                     # Bonferroni over four lanes
MAP_CACHE = Path("data_cache/e4_map_levels.json")


def swing_lane(bars, e: date, n: int = SWING_N, lag: int = 0) -> tuple:
    """(lowest low, highest high) of the last n sessions up to and including e (lag > 0: ending
    `lag` sessions before e, the falsification placebo). bars: (date, high, low, close), ascending."""
    b = [r for r in bars if r[0] <= e]
    b = (b[:-lag] if lag else b)[-n:]
    if len(b) < n:
        return None, None
    return min(r[2] for r in b), max(r[1] for r in b)


def pivot_lane(bars, e: date) -> tuple:
    """Classic monthly S2/R2 from the previous calendar month's high, low and close."""
    y, mo = (e.year, e.month - 1) if e.month > 1 else (e.year - 1, 12)
    b = [r for r in bars if (r[0].year, r[0].month) == (y, mo)]
    if not b:
        return None, None
    hi, lo, c = max(r[1] for r in b), min(r[2] for r in b), b[-1][3]
    p = (hi + lo + c) / 3
    return p - (hi - lo), p + (hi - lo)


def atr(bars, e: date, n: int = ATR_N) -> Optional[float]:
    b = [r for r in bars if r[0] <= e][-(n + 1):]
    if len(b) < n + 1:
        return None
    tr = [max(b[i][1], b[i - 1][3]) - min(b[i][2], b[i - 1][3]) for i in range(1, len(b))]
    return sum(tr) / n


def pick_lane(opts: list, f: float, t: float, right: str, level: Optional[float]) -> tuple:
    """Put: highest traded strike below S; call: lowest traded strike above R; sold only if its |delta|
    is in [DELTA_LO, DELTA_HI] (no walking to another strike). Returns ((row, iv, delta) or None, reason)."""
    if level is None:
        return None, "no level"
    if (right == "PE" and level >= f) or (right == "CE" and level <= f):
        return None, "level on the wrong side of F"
    side = [r for r in opts if r.opt == right and r.volume > 0 and r.close > 0
            and (r.strike < level if right == "PE" else r.strike > level)]
    if not side:
        return None, "no traded strike beyond the level"
    r = max(side, key=lambda o: o.strike) if right == "PE" else min(side, key=lambda o: o.strike)
    iv = b76_iv(r.close, f, r.strike, t, right)
    if iv is None:
        return None, "no IV"
    d = abs(b76_delta(f, r.strike, t, iv, right))
    if not DELTA_LO <= d <= DELTA_HI:
        return None, "outside the delta band"
    return (r, iv, d), "sold"


def band_panel(opts: list, f: float, t: float, right: str) -> list:
    """Every traded out-of-the-money strike with |delta| in the band: [(row, iv, delta)]."""
    out = []
    for r in opts:
        if r.opt != right or r.volume <= 0 or r.close <= 0:
            continue
        if (right == "PE" and r.strike >= f) or (right == "CE" and r.strike <= f):
            continue
        iv = b76_iv(r.close, f, r.strike, t, right)
        if iv is None:
            continue
        d = abs(b76_delta(f, r.strike, t, iv, right))
        if DELTA_LO <= d <= DELTA_HI:
            out.append((r, iv, d))
    return out


def bucket(d: float) -> int:
    """0.01-wide |delta| bucket: 0 = [0.07, 0.08), ..., 7 = [0.14, 0.15]."""
    return max(0, min(int((d - DELTA_LO) * 100 + 1e-9), int(round((DELTA_HI - DELTA_LO) * 100)) - 1))


def excess(legs: list, panel: list, h: float) -> list:
    """Per lane leg: its net bps minus the mean net bps of panel strikes in the same side and delta
    bucket on OTHER stocks (same cycle). Legs with no control are left out."""
    pool = defaultdict(list)
    for p in panel:
        pool[(p.right, bucket(p.delta))].append(p)
    out = []
    for lg in legs:
        ctl = [p.net_bps(h) for p in pool[(lg.right, bucket(lg.delta))] if p.symbol != lg.symbol]
        if ctl:
            out.append(lg.net_bps(h) - statistics.mean(ctl))
    return out


class Lanes:
    """Lane levels per stock at E, in E's actual price units (L1 store bars are adjusted; scaled back by
    raw close / adjusted close at E). Map levels are cached in MAP_CACHE (a map read takes ~2 s)."""

    def __init__(self, extra: bool = False):
        import json
        self.extra = extra
        from core.market_map.l1_store import Store
        self.store = Store(Path("data_cache/l1_store"))
        self.have = set(self.store.symbols())
        self.bars = {}
        self.maps = json.loads(MAP_CACHE.read_text()) if MAP_CACHE.exists() else {}

    def save(self):
        import json
        MAP_CACHE.write_text(json.dumps(self.maps))

    def _bars(self, sym):
        if sym not in self.bars:
            df, _ = self.store.adjusted(sym)
            dates = [date.fromisoformat(str(d)[:10]) for d in df["date"]]
            self.bars[sym] = (list(zip(dates, df["h"].astype(float), df["l"].astype(float), df["c"].astype(float))),
                              dict(zip(dates, (df["raw_c"] / df["c"]).astype(float))))
        return self.bars[sym]

    def levels(self, sym: str, e: date, f: float, n_sessions: int) -> tuple:
        ssym = next((n for n in sorted(names(sym)) if n in self.have), None)
        if ssym is None:
            return {}, "not in the L1 store"
        bars, scale = self._bars(ssym)
        k = scale.get(e)
        if not k:
            return {}, "no L1 bar at E"
        sc = lambda lv: tuple(None if v is None else v * k for v in lv)
        a = atr(bars, e)
        w = None if a is None else a * k * math.sqrt(n_sessions)
        out = {"L-swing": sc(swing_lane(bars, e)), "L-pivot": sc(pivot_lane(bars, e)),
               "L-atr": (None, None) if w is None else (f - w, f + w)}
        if self.extra:
            out.update({"F-swing-lag20": sc(swing_lane(bars, e, lag=20)), "F-swing10": sc(swing_lane(bars, e, n=10)),
                        "F-swing30": sc(swing_lane(bars, e, n=30))})
        key = f"{ssym}|{e}"
        if key not in self.maps:
            from datetime import timedelta
            from core.market_map.read import map_read
            rd = map_read(ssym, as_of=e + timedelta(days=1), l1_store=self.store)
            b, ab = rd.get("below"), rd.get("above")
            self.maps[key] = [b["low"] if b else None, ab["high"] if ab else None, rd.get("error")]
        lo, hi, _ = self.maps[key]
        out["L-map"] = sc((lo, hi))
        return out, "ok"


def build(full: bool, extra: bool = False) -> tuple[list[Cycle], Counter]:
    from core.fno import results_events as rev
    from core.reference.calendar import trading_days
    sessions = [d for d in trading_days(date(2019, 1, 1), LAST_DAY)
                if d.weekday() < 5 and d not in MUHURAT and (RAW / f"{d:%Y%m%d}.zip").exists()]
    amfi = load_amfi()
    ev = defaultdict(list)
    for e in rev.load_events():
        ev[e.symbol].append(e.broadcast)
    glob_counts = Counter()
    cycles = []
    lanes = Lanes(extra)
    arms_run = LANES + (FALSIFY_ARMS if extra else ())
    for exp in monthly_expiries(sessions):
        if exp >= LAST_DAY:
            continue
        ex = entry_exit(exp, sessions)
        if ex is None or ex[0] < START:
            continue
        e, x = ex
        cy = Cycle(exp, e, x)
        lst = amfi.get(amfi_list_for(e))
        if not lst:
            glob_counts["cycle: no AMFI list"] += 1
            continue
        de = read_day(e)
        futs_e = {r.symbol: r for r in de[0] if same_month(r.expiry, exp)}
        uni = []
        for rank, sym in lst:
            hit = next((n for n in names(sym) if n in futs_e), None)
            if hit and hit not in {u[1] for u in uni}:
                uni.append((rank, hit))
            if len(uni) == UNIVERSE_N:
                break
        syms = {u[1] for u in uni}
        _, opts_e = read_day(e, syms)
        by_sym = defaultdict(list)
        for r in opts_e:
            if same_month(r.expiry, exp):
                by_sym[r.symbol].append(r)
        t = (exp - e).days / 365
        picked = []
        for rank, sym in uni:
            f = futs_e[sym].close
            for right in ("PE", "CE"):
                p = pick_leg(by_sym[sym], f, t, right)
                if p is None:
                    cy.counts[f"side skipped ({right})"] += 1
                    continue
                row, iv, d = p
                picked.append(Leg(sym, rank, right, row.strike, f, t, iv, d, row.close))
        n_sess = sum(1 for s in sessions if e < s <= exp)
        for rank, sym in uni:
            f = futs_e[sym].close
            for right in ("PE", "CE"):
                for row, iv, d in band_panel(by_sym[sym], f, t, right):
                    picked.append(Leg(sym, rank, right, row.strike, f, t, iv, d, row.close, arm="panel"))
            lv, why = lanes.levels(sym, e, f, n_sess)
            if why != "ok":
                cy.counts[f"lane: stock {why}"] += 1
            for arm in arms_run:
                s_r = lv.get(arm, (None, None))
                for right, level in (("PE", s_r[0]), ("CE", s_r[1])):
                    p, reason = pick_lane(by_sym[sym], f, t, right, level)
                    cy.counts[f"{arm} {right}: {reason}"] += 1
                    if p:
                        row, iv, d = p
                        picked.append(Leg(sym, rank, right, row.strike, f, t, iv, d, row.close, arm=arm))
        lanes.save()
        # exit day, plus every session in between when the full run needs the 4x-credit touch
        days = [s for s in sessions if e < s <= x] if full else [x]
        want = {(lg.symbol, lg.right, lg.strike) for lg in picked}
        for s in days:
            futs_s, opts_s = read_day(s, syms)
            rows = {(r.symbol, r.opt, r.strike): r for r in opts_s if same_month(r.expiry, exp)}
            fs = {r.symbol: r.close for r in futs_s if same_month(r.expiry, exp)}
            for lg in picked:
                sym = next((n for n in exit_names(lg.symbol) if n in fs), None)
                if sym is None:
                    continue
                px, how = exit_price(rows.get((sym, lg.right, lg.strike)), fs[sym], lg.strike, lg.right)
                lg.max_buyback = max(lg.max_buyback, px)
                if s == x:
                    lg.px, lg.px_how, lg.f_x = px, how, fs[sym]
        if full:
            dx = read_day(exp)
            if dx:
                fe = {r.symbol: r.close for r in dx[0] if same_month(r.expiry, exp)}
                for lg in picked:
                    lg.f_exp = next((fe[n] for n in exit_names(lg.symbol) if n in fe), None)
        for lg in [lg for lg in picked if lg.arm != "delta"]:
            if lg.px_how:
                evd = has_event([b for n in names(lg.symbol) for b in ev.get(n, [])], e, x)
                (cy.arms_excluded if evd else cy.arms)[lg.arm].append(lg)
        for lg in [lg for lg in picked if lg.arm == "delta"]:
            if not lg.px_how:
                cy.counts["leg: no future at X (dropped)"] += 1
                print(f"  dropped {lg.symbol} {lg.right} {lg.strike:g} ({exp}): no future at X", file=sys.stderr)
                continue
            cy.counts[f"exit price: {lg.px_how}"] += 1
            if has_event([b for n in names(lg.symbol) for b in ev.get(n, [])], e, x):
                cy.excluded.append(lg)
            else:
                cy.legs.append(lg)
        cy.counts["universe stocks"] = len(uni)
        cy.counts["stocks excluded for results"] = len({lg.symbol for lg in cy.excluded})
        cycles.append(cy)
        print(f"{exp} E {e} X {x}: {len(uni)} stocks, {len(cy.legs)} legs scored, {len(cy.excluded)} excluded",
              file=sys.stderr, flush=True)
    return cycles, glob_counts


def check_report(cycles: list[Cycle], glob_counts: Counter) -> list[str]:
    tot = Counter()
    for c in cycles:
        tot.update(c.counts)
    tot.update(glob_counts)
    legs = [lg for c in cycles for lg in c.legs]
    out = ["## Data check (counts only, no P&L)", "",
           f"Cycles: {len(cycles)} (expiries {cycles[0].expiry} .. {cycles[-1].expiry}).",
           f"Stock-cycles in the universe: {tot['universe stocks']}; excluded for results: {tot['stocks excluded for results']}.",
           f"Legs scored: {len(legs)} (puts {sum(lg.right == 'PE' for lg in legs)}, calls {sum(lg.right == 'CE' for lg in legs)}).",
           f"Cycles with < 50 universe stocks: {sum(c.counts['universe stocks'] < UNIVERSE_N for c in cycles)}.", ""]
    out += [f"- {k}: {v}" for k, v in sorted(tot.items()) if k not in ("universe stocks", "stocks excluded for results")]
    out += ["", "Lane arms, legs scored (results stock-cycles excluded): "
            + ", ".join(f"{a} {sum(len(c.arms[a]) for c in cycles)}" for a in LANES)
            + f"; control panel {sum(len(c.arms['panel']) for c in cycles)} strikes."]
    if legs:
        q = lambda xs: ", ".join(f"{v:.3f}" for v in statistics.quantiles(xs, n=4))
        out += ["", f"|delta| sold (quartiles): {q([lg.delta for lg in legs])}",
                f"Strike distance from F, % (quartiles): puts {q([100 * (1 - lg.strike / lg.f_e) for lg in legs if lg.right == 'PE'])}; "
                f"calls {q([100 * (lg.strike / lg.f_e - 1) for lg in legs if lg.right == 'CE'])}",
                f"Calendar days E to expiry (quartiles): {q([(c.expiry - c.e).days for c in cycles])}",
                f"Legs per cycle (min / median / max): {min(len(c.legs) for c in cycles)} / "
                f"{statistics.median(len(c.legs) for c in cycles):.0f} / {max(len(c.legs) for c in cycles)}"]
    return out


def worked(cycles: list[Cycle]) -> list[str]:
    stock_cycles = [(c, s) for c in cycles for s in sorted({lg.symbol for lg in c.legs})]
    picks = [stock_cycles[i * len(stock_cycles) // 5] for i in range(5)]
    w = ["## Worked stock-cycles (gross, before costs)", "",
         "| Stock | Expiry | E | X | F at E | Side | Strike | Premium E | IV | |delta| | Price X (how) | F at X | Gross Rs/share | Gross bps of F |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c, s in picks:
        for lg in [lg for lg in c.legs if lg.symbol == s]:
            w.append(f"| {s} | {c.expiry} | {c.e} | {c.x} | {lg.f_e:.2f} | {lg.right} | {lg.strike:g} | {lg.prem:.2f} | "
                     f"{lg.iv:.1%} | {lg.delta:.3f} | {lg.px:.2f} ({lg.px_how}) | {lg.f_x:.2f} | {lg.gross():+.2f} | "
                     f"{lg.gross() / lg.f_e * 1e4:+.1f} |")
    return w


def verdict(cycles: list[Cycle], h: float) -> dict:
    cyc = [(c.expiry, c.net_bps(h)) for c in cycles if c.legs]
    cyc2 = [c.net_bps(2 * h, floor=2 * MIN_HAIRCUT) for c in cycles if c.legs]     # sign-off 2026-11-30: floor doubled too
    xs = [v for _, v in cyc]
    by_year = defaultdict(list)
    for d, v in cyc:
        by_year[d.year].append(v)
    best = max(by_year, key=lambda y: statistics.mean(by_year[y]))
    rest = [v for d, v in cyc if d.year != best]
    h1 = [v for d, v in cyc if d < HALF_SPLIT]
    h2 = [v for d, v in cyc if d >= HALF_SPLIT]
    mean, t = statistics.mean(xs), tstat(xs)
    checks = {
        "1 net mean cycle P&L > 0, t >= 2.0": mean > 0 and t >= T_PASS,
        "2 net mean > 0 in both halves": statistics.mean(h1) > 0 and statistics.mean(h2) > 0,
        "3 net mean > 0 at 2 x h_otm": statistics.mean(cyc2) > 0,
        "4 net mean > 0 without the best calendar year": statistics.mean(rest) > 0,
    }
    return dict(n=len(xs), mean=mean, t=t, h1=statistics.mean(h1), h2=statistics.mean(h2), mean_2h=statistics.mean(cyc2),
                best_year=best, mean_ex_best=statistics.mean(rest),
                by_year={y: statistics.mean(v) for y, v in sorted(by_year.items())},
                checks=checks, alive=all(checks.values()))


def report(cycles: list[Cycle], h: float) -> list[str]:
    """The pre-registration's 'reported, not scored' list."""
    legs = [lg for c in cycles for lg in c.legs]
    mean = lambda xs: statistics.mean(xs) if xs else float("nan")
    out = ["## Reported, not scored", "", "| Year | Cycles | Gross bps | Net bps | Put net bps/leg | Call net bps/leg |", "|---|---|---|---|---|---|"]
    for y in sorted({c.expiry.year for c in cycles}):
        cs = [c for c in cycles if c.expiry.year == y and c.legs]
        g = [statistics.mean(v for v in _by_stock(c, lambda lg: lg.gross() / lg.f_e * 1e4).values()) for c in cs]
        n = [c.net_bps(h) for c in cs]
        yl = [lg for c in cs for lg in c.legs]
        out.append(f"| {y} | {len(cs)} | {mean(g):+.1f} | {mean(n):+.1f} | {mean([lg.net_bps(h) for lg in yl if lg.right == 'PE']):+.1f} | "
                   f"{mean([lg.net_bps(h) for lg in yl if lg.right == 'CE']):+.1f} |")
    fin = [lg for lg in legs if lg.f_exp is not None]
    itm = [lg for lg in fin if (lg.f_exp > lg.strike if lg.right == "CE" else lg.f_exp < lg.strike)]
    out += ["", f"Legs finishing in the money at expiry: {len(itm)} / {len(fin)} = {len(itm) / max(len(fin), 1):.1%}; "
            f"mean |delta| sold {mean([lg.delta for lg in fin]):.3f}.",
            f"Legs whose buy-back at any close E..X reached {STOP_MULT:g}x credit (a 3x-credit loss): "
            f"{sum(lg.max_buyback >= STOP_MULT * lg.prem for lg in legs)} / {len(legs)}."]
    ranked = sorted((c for c in cycles if c.legs), key=lambda c: c.net_bps(h))
    out += ["", "10 worst cycles (net bps): " + ", ".join(f"{c.expiry} {c.net_bps(h):+.0f}" for c in ranked[:10])]
    for label, pick in (("2020-03", lambda c: (c.expiry.year, c.expiry.month) == (2020, 3)),
                        ("2022", lambda c: c.expiry.year == 2022),
                        ("2024-06", lambda c: (c.expiry.year, c.expiry.month) == (2024, 6))):
        out.append(f"Cycle net in {label}: {mean([c.net_bps(h) for c in cycles if pick(c) and c.legs]):+.1f} bps")
    exc = [c.net_bps(h, c.excluded) for c in cycles if c.excluded]
    out.append(f"Excluded (results) stock-cycles, mean cycle net: {mean([x for x in exc if x is not None]):+.1f} bps over {len(exc)} cycles")
    for lo, hi in ((1, 20), (21, 10 ** 6)):
        sub = [c.net_bps(h, [lg for lg in c.legs if lo <= lg.rank <= hi]) for c in cycles]
        sub = [x for x in sub if x is not None]
        out.append(f"AMFI rank {lo}-{hi if hi < 10 ** 6 else 'end'}: mean cycle net {mean(sub):+.1f} bps, t {tstat(sub):.2f}")
    return out


def _by_stock(c: Cycle, fn) -> dict:
    by = defaultdict(float)
    for lg in c.legs:
        by[lg.symbol] += fn(lg)
    return by


def arm_cycles(cycles: list, arm: str) -> list:
    """Cycles re-seen through one lane arm: a shallow Cycle whose scored legs are that arm's."""
    return [Cycle(c.expiry, c.e, c.x, legs=list(c.arms[arm]), excluded=list(c.arms_excluded[arm])) for c in cycles]


def lane_verdict(cycles: list, arm: str, h: float) -> dict:
    """Amendment 1: does the lane carry information (excess over same-cycle delta-matched strikes on
    other stocks), and is the arm itself ALIVE on the four checks."""
    cx = []
    for c in cycles:
        ex = excess(c.arms[arm], c.arms["panel"], h)
        if ex:
            cx.append((c.expiry, statistics.mean(ex)))
    xs = [v for _, v in cx]
    h1 = [v for d, v in cx if d < HALF_SPLIT]
    h2 = [v for d, v in cx if d >= HALF_SPLIT]
    info = {"a excess > 0, t >= 2.5": bool(xs) and statistics.mean(xs) > 0 and tstat(xs) >= T_LANE,
            "b excess > 0 in both halves": bool(h1 and h2) and statistics.mean(h1) > 0 and statistics.mean(h2) > 0}
    ac = [c for c in arm_cycles(cycles, arm) if c.legs]
    v = verdict(ac, h) if len(ac) >= 3 else {"alive": False, "checks": {}, "n": len(ac)}
    return dict(arm=arm, cycles=len(xs), excess=statistics.mean(xs) if xs else float("nan"),
                t_excess=tstat(xs), h1=statistics.mean(h1) if h1 else float("nan"),
                h2=statistics.mean(h2) if h2 else float("nan"), info_checks=info, carries_info=all(info.values()),
                legs=sum(len(c.arms[arm]) for c in cycles),
                mean_delta=statistics.mean([lg.delta for c in cycles for lg in c.arms[arm]] or [float("nan")]),
                alive=v)


def lane_report(cycles: list, h: float) -> list:
    out = ["## Amendment 1: lane arms", "",
           "| Arm | Legs | Mean abs delta | Cycles | Excess bps | t | Excess H1 | Excess H2 | Carries info | Net mean | t | ALIVE |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for arm in LANES:
        v = lane_verdict(cycles, arm, h)
        a = v["alive"]
        out.append(f"| {arm} | {v['legs']} | {v['mean_delta']:.3f} | {v['cycles']} | {v['excess']:+.1f} | {v['t_excess']:.2f} | "
                   f"{v['h1']:+.1f} | {v['h2']:+.1f} | {'yes' if v['carries_info'] else 'no'} | "
                   f"{a.get('mean', float('nan')):+.1f} | {a.get('t', float('nan')):.2f} | {'yes' if a.get('alive') else 'no'} |")
    out.append("")
    for arm in LANES:
        legs = [lg for c in cycles for lg in c.arms[arm] if lg.f_exp is not None]
        ctl = [p for c in cycles for p in c.arms["panel"] if p.f_exp is not None]
        itm = lambda L: sum((x.f_exp > x.strike) if x.right == "CE" else (x.f_exp < x.strike) for x in L) / max(len(L), 1)
        by_b = defaultdict(list)
        for p in ctl:
            by_b[(p.right, bucket(p.delta))].append(p)
        matched = [itm(by_b[(lg.right, bucket(lg.delta))]) for lg in legs if by_b[(lg.right, bucket(lg.delta))]]
        yrs = defaultdict(list)
        for c in arm_cycles(cycles, arm):
            if c.legs:
                yrs[c.expiry.year].append(c.net_bps(h))
        out.append(f"{arm}: finished in the money {itm(legs):.1%} vs delta-matched controls "
                   f"{(statistics.mean(matched) if matched else float('nan')):.1%}; net by year: "
                   + ", ".join(f"{y} {statistics.mean(v):+.0f}" for y, v in sorted(yrs.items())))
    return out


# ---------------------------------------------------------------- falsification (results doc 13e812d)

FALSIFY_ARMS = ("F-swing-lag20", "F-swing10", "F-swing30")
BOOT_N, BOOT_SEED = 10_000, 20261130


def split_sides(cycles: list, arm: str) -> None:
    """Adds arm+' PE' and arm+' CE' views (same legs, one side) to every cycle."""
    for c in cycles:
        for side in ("PE", "CE"):
            c.arms[f"{arm} {side}"] = [lg for lg in c.arms[arm] if lg.right == side]
            c.arms_excluded[f"{arm} {side}"] = [lg for lg in c.arms_excluded[arm] if lg.right == side]


def boot_ci(xs: list, n: int = BOOT_N, seed: int = BOOT_SEED) -> tuple:
    """Percentile 95% interval of the mean, resampling whole cycles with replacement."""
    import random
    rng = random.Random(seed)
    ms = sorted(statistics.mean(rng.choices(xs, k=len(xs))) for _ in range(n))
    return ms[int(0.025 * n)], ms[int(0.975 * n) - 1]


def falsify_report(cycles: list, h: float) -> list:
    arm = "L-swing"
    split_sides(cycles, arm)
    ex = [(c.expiry, statistics.mean(e)) for c in cycles if (e := excess(c.arms[arm], c.arms["panel"], h))]
    nets = [(c.expiry, c.net_bps(h)) for c in arm_cycles(cycles, arm) if c.legs]
    lo_x, hi_x = boot_ci([v for _, v in ex])
    lo_n, hi_n = boot_ci([v for _, v in nets])
    main_v = lane_verdict(cycles, arm, h)
    out = ["## Falsification checks (L-swing)", "",
           f"1. Cycle bootstrap ({BOOT_N:,} resamples, seed {BOOT_SEED}): excess {main_v['excess']:+.1f} bps, 95% [{lo_x:+.1f}, {hi_x:+.1f}]; "
           f"net {main_v['alive'].get('mean', float('nan')):+.1f} bps, 95% [{lo_n:+.1f}, {hi_n:+.1f}].", "",
           "2. Leave one year out:", "", "| Year left out | Excess bps | t | Net bps | t |", "|---|---|---|---|---|"]
    for y in sorted({c.expiry.year for c in cycles}):
        xs = [v for d, v in ex if d.year != y]
        ns = [v for d, v in nets if d.year != y]
        out.append(f"| {y} | {statistics.mean(xs):+.1f} | {tstat(xs):.2f} | {statistics.mean(ns):+.1f} | {tstat(ns):.2f} |")
    out += ["", "3-5. Sides, placebo and neighbours:", "",
            "| Arm | Legs | Excess bps | t | Excess H1 | Excess H2 | Net bps | t |", "|---|---|---|---|---|---|---|---|"]
    for a in (arm, f"{arm} PE", f"{arm} CE") + FALSIFY_ARMS:
        v = lane_verdict(cycles, a, h)
        al = v["alive"]
        out.append(f"| {a} | {v['legs']} | {v['excess']:+.1f} | {v['t_excess']:.2f} | {v['h1']:+.1f} | {v['h2']:+.1f} | "
                   f"{al.get('mean', float('nan')):+.1f} | {al.get('t', float('nan')):.2f} |")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--worked", action="store_true")
    ap.add_argument("--falsify", action="store_true", help="L-swing falsification checks (results doc 13e812d)")
    a = ap.parse_args(argv)
    if not (a.check or a.worked) and H_OTM is None:
        raise SystemExit("H_OTM not set: commit the pre-registered spread calibration first")
    if a.falsify:
        cycles, gc = build(full=False, extra=True)
        sys.stdout.buffer.write(("\n".join(falsify_report(cycles, H_OTM)) + "\n").encode("utf-8"))
        return 0
    cycles, gc = build(full=not (a.check or a.worked))
    out = check_report(cycles, gc)
    if a.worked:
        out += [""] + worked(cycles)
    if not (a.check or a.worked):
        out += ["", repr(verdict(cycles, H_OTM)), ""] + report(cycles, H_OTM) + [""] + lane_report(cycles, H_OTM)
        out += [""] + [repr(lane_verdict(cycles, arm, H_OTM)) for arm in LANES]
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
