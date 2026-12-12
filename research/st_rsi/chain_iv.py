"""ST-RSI-R1-BB-v2, prereg diagnostic 6: the real intraday IV path, from the option chains recorded on the VM
(~/.quantos/option_chains, copied to data_cache/option_chains_vm; 18 sessions 2026-10-01 .. 2026-12-11).

Reported, not graded. Three reads:
  A. Grid: on every recorded session, entries every 5 min 09:30-13:30 IST, a fixed 1-strike-ITM call held to 15:15;
     IV change (vol pts, from bid/ask mids) against the index move over the same span; OLS per index.
  B. Gap: D-1 NSE settlement IV of that strike vs its chain IV at 09:30 (BANKNIFTY monthly, days with a D-1 bhavcopy).
  C. The rule's own trades on recorded sessions up to 2026-11-30 (index bars end there), real chain IV at entry and exit.
Then D: the 2019-26 trades re-priced with the exit IV moved by the fitted line (an estimate, not a gate).

Contracts: BANKNIFTY = nearest monthly >= 3 days out (the rule). NIFTY = the farther recorded weekly (the recorder
keeps no NIFTY monthly), a proxy: shorter DTE, same strike rule.
    python -m research.st_rsi.chain_iv
"""
from __future__ import annotations

import csv
import math
import statistics
import sys
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from research.st_rsi import run as R  # noqa: E402
from scripts.measure_largecap_condor import b76_iv, b76_price  # noqa: E402

CH = ROOT / "data_cache/option_chains_vm/option_chains"
OUT = Path(__file__).with_name("chain_iv_2026-12-12.txt")
IST = timezone(timedelta(hours=5, minutes=30))
GRID = [time(h, m) for h in range(9, 14) for m in range(0, 60, 5) if time(9, 30) <= time(h, m) <= time(13, 30)]
EXIT = time(15, 15)


def years(t: datetime, x: date) -> float:
    return max((datetime(x.year, x.month, x.day, 15, 30) - t).total_seconds(), 60) / (365 * 86400)


class Day:
    """Samples of one index on one session: {ist datetime: (spot, {(expiry, strike, type): mid})}."""

    def __init__(self, path: Path, index: str):
        self.samples = defaultdict(lambda: [None, {}])
        self.flags = {}
        with open(path, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                try:
                    b, a = float(r["bid"]), float(r["ask"])
                except ValueError:
                    continue
                if b <= 0 or a <= 0 or a < b:
                    continue
                t = datetime.fromisoformat(r["sampled_at_utc"]).astimezone(IST).replace(tzinfo=None)
                x = date.fromisoformat(r["expiry"])
                s = self.samples[t]
                s[0] = float(r["spot"])
                s[1][(x, float(r["strike"]), r["option_type"])] = (a + b) / 2
                self.flags[x] = r["expiry_flag"]
        self.times = sorted(self.samples)
        self.d = self.times[0].date()
        self.index = index

    def contract(self) -> date | None:
        if self.index == "BANKNIFTY":
            ms = sorted(x for x, f in self.flags.items() if f == "M" and (x - self.d).days >= 3)
        else:
            ms = sorted(self.flags)[-1:]
        return ms[0] if ms else None

    def at(self, t: datetime):
        """Last sample at or before t (within 3 minutes)."""
        lo = [s for s in self.times if s <= t]
        if not lo or (t - lo[-1]).total_seconds() > 180:
            return None
        return lo[-1]

    def forward(self, t: datetime, x: date):
        spot, q = self.samples[t]
        ks = sorted({k for (xx, k, ty) in q if xx == x})
        if not ks:
            return None
        k = min(ks, key=lambda z: abs(z - spot))
        c, p = q.get((x, k, "CE")), q.get((x, k, "PE"))
        return None if c is None or p is None else k + c - p

    def iv(self, t: datetime, x: date, k: float):
        f = self.forward(t, x)
        m = self.samples[t][1].get((x, k, "CE"))
        if f is None or m is None:
            return None, f
        v = b76_iv(m, f, k, years(t, x), "CE")
        return v, f

    def itm_strike(self, t: datetime, x: date):
        f = self.forward(t, x)
        if f is None:
            return None
        ks = sorted({k for (xx, k, ty) in self.samples[t][1] if xx == x and ty == "CE"})
        atm = min(ks, key=lambda z: abs(z - f))
        i = ks.index(atm)
        return ks[i - 1] if i > 0 else None


def ols(xs, ys):
    mx, my = statistics.mean(xs), statistics.mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return my - b * mx, b


def main():
    L = ["ST-RSI-R1-BB-v2 diagnostic 6: real intraday IV from the recorded chains (reported, not graded).",
         "IV in vol points from bid/ask mids, Black-76, forward from put-call parity at the strike nearest spot.", ""]
    days = {n: [] for n in R.INDICES}
    for dd in sorted(CH.iterdir()):
        for n in R.INDICES:
            p = dd / f"{n}.csv"
            if p.exists():
                days[n].append(Day(p, n))
    fit = {}
    for n in R.INDICES:
        rows, per_day = [], []
        for day in days[n]:
            x = day.contract()
            te = day.at(datetime.combine(day.d, EXIT))
            if x is None or te is None:
                continue
            dvs = []
            for g in GRID:
                t0 = day.at(datetime.combine(day.d, g))
                if t0 is None:
                    continue
                k = day.itm_strike(t0, x)
                if k is None:
                    continue
                v0, _ = day.iv(t0, x, k)
                v1, _ = day.iv(te, x, k)
                if v0 is None or v1 is None:
                    continue
                ret = (day.samples[te][0] / day.samples[t0][0] - 1) * 100
                rows.append((ret, 100 * (v1 - v0)))
                dvs.append(100 * (v1 - v0))
            if dvs:
                per_day.append((day.d, x, (x - day.d).days, len(dvs), statistics.mean(dvs),
                                (day.samples[te][0] / day.samples[day.at(datetime.combine(day.d, GRID[0])) or te][0] - 1) * 100))
        L.append(f"== {n} ({'monthly, the rule' if n == 'BANKNIFTY' else 'farther weekly, proxy'}) ==")
        L.append("A. grid by day: date | expiry (DTE) | entries | mean IV change to 15:15 (vol pts) | index 09:30->15:15 %")
        for d, x, dte, m, dv, r in per_day:
            L.append(f"   {d} | {x} ({dte}d) | {m} | {dv:+.2f} | {r:+.2f}")
        if len(rows) > 2:
            a, b = ols([r for r, _ in rows], [v for _, v in rows])
            dm = [v for _, v, *_ in [(p[4], p[4]) for p in per_day]]
            up = [v for r, v in rows if r > 0]
            L.append(f"   pooled n {len(rows)} entries over {len(per_day)} days; mean IV change {statistics.mean(v for _, v in rows):+.2f} vol pts "
                     f"(day-level mean {statistics.mean(dm):+.2f}, sd {statistics.stdev(dm):.2f}); "
                     f"when the index rose: {statistics.mean(up):+.2f} (n {len(up)})" if up else "")
            L.append(f"   fit: IV change = {a:+.2f} {b:+.2f} x index move % (vol pts)")
            fit[n] = (a, b)
        L.append("")

    # B. gap from D-1 settlement to 09:30 (BANKNIFTY monthly)
    fo, idx, pr = R.setup()
    L.append("B. BANKNIFTY: D-1 settlement IV vs chain IV at 09:30, same strike (1-strike-ITM of the rule's monthly)")
    gaps = []
    for day in days["BANKNIFTY"]:
        if day.d > R.END or day.d not in idx["BANKNIFTY"].kept_set:
            continue
        ch = pr.chain("BANKNIFTY", day.d)
        t0 = day.at(datetime.combine(day.d, time(9, 30)))
        if ch is None or t0 is None:
            continue
        x, ratio, ks, ivs, fb = ch
        k = day.itm_strike(t0, x) if x in day.flags else None
        if k is None or k not in ivs:
            continue
        v0, _ = day.iv(t0, x, k)
        if v0 is None:
            continue
        gaps.append(100 * (v0 - ivs[k]))
        L.append(f"   {day.d} CE {k:.0f} {x}: settlement {100 * ivs[k]:.2f} -> 09:30 {100 * v0:.2f} ({100 * (v0 - ivs[k]):+.2f})")
    if gaps:
        L.append(f"   mean {statistics.mean(gaps):+.2f} vol pts over {len(gaps)} sessions (the graded pricing assumes -1.5)")
    L.append("")

    # C. the rule's own trades on recorded sessions
    L.append("C. The rule's trades on recorded sessions (to 2026-11-30): real IV at entry and exit, same strike")
    for n in R.INDICES:
        byd = {d.d: d for d in days[n]}
        for t in idx[n].real_trades():
            day = byd.get(t.d)
            if day is None:
                continue
            x = day.contract()
            t0, t1 = day.at(t.entry_t), day.at(t.exit_t)
            if x is None or t0 is None or t1 is None:
                L.append(f"   {n} {t.d}: entry {t.entry_t:%H:%M} exit {t.exit_t:%H:%M} ({t.reason}) - no chain sample")
                continue
            k = day.itm_strike(t0, x)
            v0, _ = day.iv(t0, x, k)
            v1, _ = day.iv(t1, x, k)
            if v0 is None or v1 is None:
                L.append(f"   {n} {t.d}: no IV"); continue
            L.append(f"   {n} {t.d} CE {k:.0f} {x}: entry {t.entry_t:%H:%M} IV {100 * v0:.2f} -> exit {t.exit_t:%H:%M} ({t.reason}) IV {100 * v1:.2f} "
                     f"({100 * (v1 - v0):+.2f}); index {t.gross_bps:+.1f} bps")
    L.append("")

    # D. 2019-26 trades with the fitted IV change at exit
    L.append("D. Estimate (not a gate): the 2019-26 trades re-priced at entry IV = D-1 IV, exit IV = D-1 IV + fitted change")
    for n in R.INDICES:
        if n not in fit:
            continue
        a, b = fit[n]
        for trial in R.TRIALS:
            pairs = []
            for t in idx[n].real_trades():
                dv = (a + b * t.gross_bps / 100) / 100
                p = pr.price(t, trial, (0.0, -dv))
                if p is not None:
                    pairs.append((t, p["net"]))
            s1, s2 = R.summ(pairs, R.START, R.IS_END), R.summ(pairs, R.SEEN_START, R.END)
            L.append(f"   {n} {trial}: discovery net {s1['net']:+.2f} bps PF {s1['pf']:.2f} Sharpe {s1['sh']:+.2f}; "
                     f"2024-26 net {s2['net']:+.2f} PF {s2['pf']:.2f} (fit {a:+.2f} {b:+.2f}/%)")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
