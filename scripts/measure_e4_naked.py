#!/usr/bin/env python3
"""
E4 phase 2b: naked L-swing legs as a book, no wing (pre-registration
docs/E4_PHASE2B_NAKED_PREREG_2026-12-01.md, committed dfdef95 before any P&L).

Same cycles, legs, caps, results rule, collateral and stress as scripts/measure_e4_book.py; each
side is one short option held to X (scored: no stop). Margin per leg = frac x F x lot, frac =
K_REF x max(1, sigma_i / median sigma of the cycle's universe).

    python scripts/measure_e4_naked.py --check   # counts and margins only, no P&L
    python scripts/measure_e4_naked.py           # the single full run
"""

from __future__ import annotations

import argparse
import math
import pickle
import statistics
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import measure_e4_book as eb            # noqa: E402
from scripts import measure_largecap_condor as p1    # noqa: E402
from scripts.measure_e4_book import (CycleData, BookCycle, max_drawdown, deflated_sharpe, margin_ok,  # noqa: E402,F401
                                     in_stress, sector_fixed, lot_proxy)

K_REF = 73_515.68 / (1_391.70 * 500)    # ICICI 2026-12-01: RELIANCE 1260 PE short x 500 -> 0.1056
SIG_N = 60
N_TRIALS = 60
STOP_TIGHT, STOP_P2 = 2.0, 3.0           # close when loss >= x * credit (buy-back >= (1 + x) * credit)


# ---------------------------------------------------------------- pure pieces

def sigma(closes: list) -> Optional[float]:
    """Std of daily log returns over the last SIG_N + 1 closes (None with fewer than 20 returns)."""
    c = [x for x in closes[-(SIG_N + 1):] if x and x > 0]
    if len(c) < 21:
        return None
    r = [math.log(b / a) for a, b in zip(c[:-1], c[1:])]
    return statistics.stdev(r)


def margin_frac(sig: Optional[float], sig_med: Optional[float], k_ref: float = K_REF) -> float:
    """Never below k_ref; scaled up for stocks more volatile than the cycle median."""
    if not sig or not sig_med:
        return k_ref
    return k_ref * max(1.0, sig / sig_med)


def leg_margin(frac: float, f: float, lot: int, scale: float = 1.0) -> float:
    return frac * f * lot * scale


def stop_hit(kind: Optional[str], credit: float, bb: float, f: float, strike: float, right: str) -> bool:
    if kind is None:
        return False
    if kind == "tight":
        return bb - credit >= STOP_TIGHT * credit
    if kind == "p2":
        return bb - credit >= STOP_P2 * credit
    if kind == "underlying":
        return f < strike if right == "PE" else f > strike
    raise ValueError(kind)


CA_JUMP = 0.20                           # overnight futures move that, with the strike gone, marks a corporate action
ACTIONS = Path("data_cache/l1_store/actions.json")


def corp_action(cy, c, acts: dict) -> str:
    """Corporate-action fix (2026-12-01, after the 2b run): a split/bonus in actions.json with its ex-date
    in (E, X], or a futures jump > 20% overnight on a day the sold strike's mark equals intrinsic value
    (the strike left the bhavcopy: NSE re-struck the contracts; demergers are not in actions.json).
    Such events are announced weeks ahead, so the stock is skipped at entry. '' if none."""
    for n in p1.names(c.symbol):
        for a in acts.get(n, []):
            if cy.e < date.fromisoformat(a["ex"]) <= cy.x:
                return f"corporate action ({a['purpose'][:40]})"
    fut = cy.fut.get(c.symbol, {})
    ds = sorted(fut)
    for a, b in zip(ds, ds[1:]):
        r = fut[b] / fut[a]
        if (1 - CA_JUMP) <= r <= 1 / (1 - CA_JUMP):
            continue
        for rt, s in c.sides.items():
            p = cy.px.get((c.symbol, rt, s.short_k), {}).get(b)
            intr = max(s.short_k - fut[b], 0.0) if rt == "PE" else max(fut[b] - s.short_k, 0.0)
            if p is not None and abs(p - intr) < 1e-6:
                return f"corporate action (re-struck {b}, future x{r:.2f})"
    return ""


def load_actions() -> dict:
    import json
    return json.loads(ACTIONS.read_text()) if ACTIONS.exists() else {}


# ---------------------------------------------------------------- the book

@dataclass
class Leg:
    symbol: str
    right: str
    k: float
    credit: float
    lot: int
    frac: float
    open: bool = True
    bb: float = 0.0
    px: float = 0.0
    exit_day: Optional[date] = None
    reason: str = ""

    def net(self, h: float, floor: float) -> float:
        return ((self.credit - self.bb) - p1.leg_cost(self.credit, self.px, h, floor)) * self.lot


def sigmas(cycles: list) -> dict:
    """(expiry, symbol) -> sigma at E from the L1 store (bars up to and including E)."""
    lanes = p1.Lanes(False)
    out = {}
    for cy in cycles:
        for c in cy.cands:
            ssym = next((n for n in sorted(p1.names(c.symbol)) if n in lanes.have), None)
            if ssym is None:
                continue
            bars, _ = lanes._bars(ssym)
            out[(cy.expiry, c.symbol)] = sigma([r[3] for r in bars if r[0] <= cy.e])
    return out


def run_naked(cycles: list, sig: dict, stop: Optional[str] = None, rights=("PE", "CE"),
              h: float = p1.H_OTM, floor: float = p1.MIN_HAIRCUT, b: float = eb.B, mscale: float = 1.0,
              acts: Optional[dict] = None) -> list:
    """acts=None: the pre-registered run (no corporate-action skip); a dict: the corrected run."""
    cash0 = b * (1 - eb.COLL_FRAC)
    nifty0 = next((c.nifty.get(c.e) for c in cycles if c.nifty.get(c.e)), None)
    realized = 0.0
    out = []
    for cy in cycles:
        bc = BookCycle(cy.expiry, cy.e, cy.x)
        nf_e = cy.nifty.get(cy.e) or nifty0
        coll = b * eb.COLL_FRAC * nf_e / nifty0
        svals = [v for (ex, _), v in sig.items() if ex == cy.expiry and v]
        smed = statistics.median(svals) if svals else None
        used, per_sector = 0.0, Counter()
        for c in cy.cands:
            if c.skip:
                bc.counts[f"stock: results skip ({c.skip_why})"] += 1
                continue
            if acts is not None and c.sides:
                ca = corp_action(cy, c, acts)
                if ca:
                    bc.counts[f"stock: {ca}"] += 1
                    continue
            lot = c.lot_real or lot_proxy(c.f)
            frac = margin_frac(sig.get((cy.expiry, c.symbol)), smed)
            legs = []
            for right in rights:
                s = c.sides.get(right)
                if s is None:
                    bc.counts[f"side {right}: {c.side_why.get(right, 'no lane')}"] += 1
                    continue
                legs.append(Leg(c.symbol, right, s.short_k, s.prem_s, lot, frac))
            if not legs:
                continue
            if len(bc.positions) >= eb.MAX_POS:
                bc.counts["stock: book full"] += 1
                continue
            if per_sector[sector_fixed(c)] >= eb.MAX_SECTOR:
                bc.counts["stock: sector cap"] += 1
                continue
            m = sum(leg_margin(frac, c.f, lot, mscale) for _ in legs)
            if not margin_ok(used + m, coll, eb.HAIRCUT, cash0 + realized):
                bc.counts["stock: margin at entry"] += 1
                continue
            used += m
            per_sector[sector_fixed(c)] += 1
            bc.positions.append((c, legs))
            bc.counts["positions"] += 1
            bc.counts["strangles" if len(legs) == 2 else f"single {legs[0].right}"] += 1
            if c.actual_event:
                bc.leakage.append(c.symbol)
        bc.margin_peak = used
        for d in cy.days:
            mtm, margin, margin_st = 0.0, 0.0, 0.0
            for c, legs in bc.positions:
                f = cy.fut.get(c.symbol, {}).get(d, c.f)
                for lg in legs:
                    if not lg.open:
                        continue
                    p = cy.px.get((c.symbol, lg.right, lg.k), {}).get(d)
                    if p is not None:
                        lg.px = lg.bb = max(p, 0.0)
                    if p is not None and (d == cy.x or stop_hit(stop, lg.credit, lg.bb, f, lg.k, lg.right)):
                        lg.open, lg.exit_day = False, d
                        lg.reason = "expiry-eve" if d == cy.x and not stop_hit(stop, lg.credit, lg.bb, f, lg.k, lg.right) else "stop"
                        realized += lg.net(h, floor)
                        continue
                    mtm += (lg.credit - lg.bb) * lg.lot
                    mm = leg_margin(lg.frac, f, lg.lot, mscale)
                    margin += mm
                    margin_st += mm * (eb.STRESS_MARGIN if in_stress(d) else 1.0)
            nf = cy.nifty.get(d) or nf_e
            collat = b * eb.COLL_FRAC * nf / nifty0
            cash = cash0 + realized + mtm
            if margin and not margin_ok(margin, collat, eb.HAIRCUT, cash):
                bc.shortfall.append(d)
            if margin_st and not margin_ok(margin_st, collat, eb.STRESS_HAIRCUT if in_stress(d) else eb.HAIRCUT, cash):
                bc.shortfall_stress.append(d)
            bc.equity.append((d, realized + mtm))
        for _, legs in bc.positions:
            for lg in legs:
                if lg.open:
                    lg.open, lg.exit_day, lg.reason = False, cy.x, "last mark"
                    realized += lg.net(h, floor)
        bc.pnl = sum(lg.net(h, floor) for _, lgs in bc.positions for lg in lgs)
        out.append(bc)
    return out


# ---------------------------------------------------------------- verdict and reports

def verdict(book: list, book_2h: list, b: float = eb.B) -> dict:
    r = [bc.pnl / b for bc in book]
    d = deflated_sharpe(r, N_TRIALS)
    first = [bc.pnl / b for bc in book if bc.expiry < p1.HALF_SPLIT]
    second = [bc.pnl / b for bc in book if bc.expiry >= p1.HALF_SPLIT]
    dd = max_drawdown([0.0] + [v for bc in book for _, v in bc.equity])
    r2 = [bc.pnl / b for bc in book_2h]
    sf, sfs = sum(len(bc.shortfall) for bc in book), sum(len(bc.shortfall_stress) for bc in book)
    checks = {"1 money (mean > 0, DSR > 0.95)": statistics.mean(r) > 0 and d["dsr"] > eb.DSR_PASS,
              "2 both halves > 0": statistics.mean(first) > 0 and statistics.mean(second) > 0,
              "3 > 0 at 2 x h_otm": statistics.mean(r2) > 0,
              "4 max drawdown <= 25% of B": dd <= eb.DD_MAX * b,
              "5 no margin shortfall (normal and stress)": sf == 0 and sfs == 0}
    return dict(mean=statistics.mean(r), t=p1.tstat(r), dsr=d, first=statistics.mean(first), second=statistics.mean(second),
                mean_2h=statistics.mean(r2), dd=dd, shortfall=sf, shortfall_stress=sfs, checks=checks,
                passed=all(checks.values()), cycles=len(r))


def _line(name: str, book: list, b: float = eb.B) -> str:
    r = [bc.pnl / b for bc in book]
    eq = [v for bc in book for _, v in bc.equity]
    legs = [lg for bc in book for _, lgs in bc.positions for lg in lgs]
    return (f"| {name} | {statistics.mean(r) * 1e4:+.1f} | {p1.tstat(r):.2f} | {deflated_sharpe(r, N_TRIALS)['dsr']:.3f} | "
            f"{max_drawdown([0.0] + eq):,.0f} ({max_drawdown([0.0] + eq) / b:.1%}) | {sum(bc.pnl for bc in book):,.0f} | "
            f"{len(legs)} | {sum(lg.reason == 'stop' for lg in legs)} | "
            f"{sum(len(bc.shortfall) for bc in book)} / {sum(len(bc.shortfall_stress) for bc in book)} |")


def check_report(cycles: list, sig: dict) -> list:
    book = run_naked(cycles, sig)
    tot = Counter()
    for bc in book:
        tot.update(bc.counts)
    fr = [lg.frac for bc in book for _, lgs in bc.positions for lg in lgs]
    peaks = [bc.margin_peak for bc in book]
    pos = [len(bc.positions) for bc in book]
    return ["# E4 phase 2b data check (counts and margins only, no P&L)", "",
            f"cycles {len(book)}; sigma found for {sum(v is not None for v in sig.values())} of {len(sig)} stock-cycles",
            f"positions per cycle: mean {statistics.mean(pos):.1f}, min {min(pos)}, max {max(pos)}; cycles with none {pos.count(0)}",
            f"margin frac per leg: median {statistics.median(fr):.3f}, 90th pct {sorted(fr)[int(0.9 * len(fr))]:.3f}, max {max(fr):.3f}",
            f"entry margin: mean Rs {statistics.mean(peaks):,.0f}, max Rs {max(peaks):,.0f}", ""] + \
           [f"  {k}: {v}" for k, v in sorted(tot.items())]


def full_report(cycles: list, sig: dict, acts: Optional[dict] = None) -> list:
    from functools import partial
    run = partial(run_naked, acts=acts)
    book = run(cycles, sig)
    book2 = run(cycles, sig, h=2 * p1.H_OTM, floor=0.05)
    v = verdict(book, book2)
    d = v["dsr"]
    out = ["# E4 phase 2b full run (naked L-swing legs, no stop)" + (" -- CORRECTED: corporate-action stocks skipped at entry" if acts is not None else ""), "",
           f"cycles {v['cycles']}; monthly net return on B: mean {v['mean'] * 1e4:+.1f} bps (t {v['t']:.2f}); SR {d['sr']:.3f} vs SR0 "
           f"{d['sr0']:.3f} (N {N_TRIALS}); DSR {d['dsr']:.3f}; skew {d['skew']:.2f}, kurt {d['kurt']:.2f}",
           f"halves {v['first'] * 1e4:+.1f} / {v['second'] * 1e4:+.1f} bps; at 2 x h_otm {v['mean_2h'] * 1e4:+.1f}; max drawdown Rs "
           f"{v['dd']:,.0f} ({v['dd'] / eb.B:.1%}); shortfall days {v['shortfall']} (stress {v['shortfall_stress']})", ""]
    out += [f"- {k}: {'holds' if ok else 'FAILS'}" for k, ok in v["checks"].items()]
    out += ["", f"**VERDICT: {'PASS' if v['passed'] else 'FAIL'}**", "",
            "| Book | Mean bps/month | t | DSR | Max DD Rs | Total Rs | Legs | Stops | Shortfall (normal / stress) |",
            "|---|---|---|---|---|---|---|---|---|", _line("naked, no stop (scored)", book),
            _line("tight stop (loss 2x credit)", run(cycles, sig, stop="tight")),
            _line("phase 2 stop (loss 3x credit)", run(cycles, sig, stop="p2")),
            _line("stock closes through strike", run(cycles, sig, stop="underlying")),
            _line("puts only", run(cycles, sig, rights=("PE",))),
            _line("calls only", run(cycles, sig, rights=("CE",))),
            _line("B Rs 20L", run(cycles, sig, b=2 * eb.B), 2 * eb.B),
            _line("margin x 1.5", run(cycles, sig, mscale=1.5)),
            _line("at 2 x h_otm", book2)]
    out += ["", "| Year | Cycles | Book Rs | Mean bps/month | Legs |", "|---|---|---|---|---|"]
    by = defaultdict(list)
    for bc in book:
        by[bc.expiry.year].append(bc)
    for y, bcs in sorted(by.items()):
        out.append(f"| {y} | {len(bcs)} | {sum(x.pnl for x in bcs):,.0f} | {statistics.mean(x.pnl / eb.B for x in bcs) * 1e4:+.1f} | "
                   f"{sum(len(l) for x in bcs for _, l in x.positions)} |")
    legs = [(bc, lg) for bc in book for _, lgs in bc.positions for lg in lgs]
    worst = sorted(legs, key=lambda t: t[1].net(p1.H_OTM, p1.MIN_HAIRCUT))[:10]
    out += ["", "Worst 10 legs: " + "; ".join(
        f"{lg.symbol} {lg.right} {lg.k:g} {bc.expiry:%Y-%m} Rs {lg.net(p1.H_OTM, p1.MIN_HAIRCUT):,.0f} "
        f"({(lg.bb - lg.credit) / lg.credit:.1f}x credit)" for bc, lg in worst)]
    out += ["Worst 10 cycles: " + "; ".join(f"{x.expiry:%Y-%m} Rs {x.pnl:,.0f}" for x in sorted(book, key=lambda x: x.pnl)[:10])]
    leak = [(c, lgs) for bc in book for c, lgs in bc.positions if c.actual_event]
    out += [f"Leakage (results inside a traded window): {len(leak)} positions, Rs "
            f"{sum(lg.net(p1.H_OTM, p1.MIN_HAIRCUT) for _, lgs in leak for lg in lgs):,.0f}"]
    st = [d for bc in book for d in bc.shortfall_stress]
    out += [f"Stress shortfall days: {', '.join(str(x) for x in st[:20])}{' ...' if len(st) > 20 else ''}"]
    nf0 = next(c.nifty[c.e] for c in cycles if c.nifty.get(c.e))
    nf1 = next(c.nifty[x] for c in reversed(cycles) for x in reversed(c.days) if c.nifty.get(x))
    hold = eb.B * eb.COLL_FRAC * nf1 / nf0 + eb.B * (1 - eb.COLL_FRAC)
    opt = sum(bc.pnl for bc in book)
    out += ["", f"Combined account: 60/40 alone Rs {hold:,.0f}; with the naked book Rs {hold + opt:,.0f}; "
                f"all in NIFTYBEES Rs {eb.B * nf1 / nf0:,.0f}"]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--corrected", action="store_true", help="skip corporate-action stocks at entry (fix 2026-12-01)")
    a = ap.parse_args(argv)
    import __main__
    for k in ("CycleData", "Cand", "Side"):
        setattr(__main__, k, getattr(eb, k))           # the cache was pickled from measure_e4_book run as __main__
    cycles, _ = pickle.loads(eb.CACHE.read_bytes())
    sig = sigmas(cycles)
    out = check_report(cycles, sig) if a.check else full_report(cycles, sig, load_actions() if a.corrected else None)
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
