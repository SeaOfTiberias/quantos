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
H_OTM = None                                     # half-spread fraction from the 2026-11-30 calibration; set before the run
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


def leg_cost(prem: float, px: float, h: float) -> float:
    """Round trip per share at 2026 rates: sell to open (STT on premium), buy back (no STT, stamp duty),
    plus the spread haircut max(h * price, MIN_HAIRCUT) on each side."""
    from core.options.vrp.costs import entry_leg_cost
    sell = entry_leg_cost(prem, COST_DATE).total
    b = entry_leg_cost(px, COST_DATE)
    buy = b.total - b.stt + STAMP_BUY * px
    return sell + buy + max(h * prem, MIN_HAIRCUT) + max(h * px, MIN_HAIRCUT)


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

    def gross(self) -> float:                      # per share
        return self.prem - self.px

    def net_bps(self, h: float) -> float:
        return (self.gross() - leg_cost(self.prem, self.px, h)) / self.f_e * 1e4


@dataclass
class Cycle:
    expiry: date
    e: date
    x: date
    legs: list = field(default_factory=list)          # scored
    excluded: list = field(default_factory=list)      # results stock-cycles (reported only)
    counts: Counter = field(default_factory=Counter)

    def net_bps(self, h: float, legs: Optional[list] = None) -> Optional[float]:
        by = defaultdict(float)
        for lg in (self.legs if legs is None else legs):
            by[lg.symbol] += lg.net_bps(h)
        return statistics.mean(by.values()) if by else None


def build(full: bool) -> tuple[list[Cycle], Counter]:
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
        for lg in picked:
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
    cyc2 = [c.net_bps(2 * h) for c in cycles if c.legs]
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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--worked", action="store_true")
    a = ap.parse_args(argv)
    if not (a.check or a.worked) and H_OTM is None:
        raise SystemExit("H_OTM not set: commit the pre-registered spread calibration first")
    cycles, gc = build(full=not (a.check or a.worked))
    out = check_report(cycles, gc)
    if a.worked:
        out += [""] + worked(cycles)
    if not (a.check or a.worked):
        out += ["", repr(verdict(cycles, H_OTM)), ""] + report(cycles, H_OTM)
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
