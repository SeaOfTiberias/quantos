"""ST-RSI-R1-BB-v2 run (prereg docs/ST_RSI_R1_BB_V2_PREREG_2026-12-12.md, signed off 09c6c3a).

    python -m research.st_rsi.run worked    # 5 worked days per index -> research/st_rsi/worked_2026-12-12.txt
    python -m research.st_rsi.run full      # every cell, gate, diagnostics -> docs/ST_RSI_R1_BB_V2_RESULTS_2026-12-12.md

Spot path: 5-minute NIFTY 50 / NIFTY BANK index bars. Options: monthly calls, Black-76 from the strike's D-1
settlement IV (B2 machinery). Graded pricing (user, answer 1): entry at IV - 1.5 vol points, exit at IV."""
from __future__ import annotations

import bisect
import math
import random
import statistics
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from core.options.vrp.costs import entry_leg_cost  # noqa: E402
from research.atr_vwap import index_options as IO  # noqa: E402
from research.st_rsi import engine as E  # noqa: E402
from scripts.measure_e4_book import deflated_sharpe  # noqa: E402
from scripts.measure_largecap_condor import b76_delta, b76_iv, b76_price  # noqa: E402

START, END = date(2019, 2, 12), date(2026, 11, 30)
IS_END, SEEN_START = date(2023, 12, 31), date(2024, 1, 1)
N_TRIALS = 269
SEEDS, SEED0 = 200, 20261212
COST_DATE = date(2026, 4, 1)
STAMP_BUY = 0.00003
HALF_SPREAD = {"NIFTY": 0.0030 / 2, "BANKNIFTY": 0.0032 / 2}
SPREAD_FLOOR = 0.05
STOP_ATR, TRAIL_AT, TRAIL_FRAC = 0.25, 0.60, 0.50
INDICES = ("NIFTY", "BANKNIFTY")
TRIALS = ("itm", "pct1")
GRADED = (0.015, 0.0)                      # (entry IV haircut, exit IV haircut)
PRICINGS = {"graded: entry -1.5, exit flat": (0.015, 0.0), "flat IV both sides": (0.0, 0.0),
            "both sides -1.5": (0.015, 0.015), "B2: exit -0.5": (0.0, 0.005), "B2: exit -1.5": (0.0, 0.015)}
OUT_DOC = ROOT / "docs/ST_RSI_R1_BB_V2_RESULTS_2026-12-12.md"
WORKED = Path(__file__).with_name("worked_2026-12-12.txt")
LAB_TRADES = ROOT / "research/lab/trades"


# ---------------------------------------------------------------- spot

@dataclass
class Trade:
    index: str
    d: date
    sig_t: str              # signal bar close, HH:MM
    entry_t: datetime       # entry bar open
    entry: float
    exit_t: datetime        # stop: mid-bar; flip: next bar open; eod: 15:15
    exit: float
    reason: str             # stop / trail / flip / eod
    atr: float
    mfe_atr: float
    mae_atr: float
    path: list = field(default_factory=list)   # worked days: (time, o, h, l, c, stop, note)

    @property
    def gross_bps(self) -> float:
        return (self.exit / self.entry - 1) * 1e4


class Index:
    """Arrays for one index plus the session bookkeeping the rule needs."""

    def __init__(self, name: str, fo: dict):
        self.name = name
        df = E.load_bars(name)
        self.dd = E.daily(df)
        self.ts = df["ts"].to_list()
        self.o, self.h, self.l, self.c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        self.st = df["st_dir"].to_numpy(float)
        self.rsi = df["rsi"].to_numpy(float)
        self.bbu = df["bbu"].to_numpy(float)
        self.row = {(t.date(), t.time()): i for i, t in enumerate(self.ts)}
        expiry = {d for d, day in fo.items() if name in day and d in day[name].expiries}
        fo_days = sorted(fo)
        self.kept = []
        for d, r in self.dd.iterrows():
            if not (START <= d <= END) or r["nbars"] < E.MIN_SESSION_BARS or d in expiry:
                continue
            if r[["r1", "atr"]].isna().any() or (d, E.EOD_BAR) not in self.row:
                continue
            j = bisect.bisect_left(fo_days, d) - 1
            if j < 0 or fo_days[j] != r["prev_d"]:
                continue
            self.kept.append(d)
        self.kept_set = set(self.kept)
        self.by_year = defaultdict(list)
        for d in self.kept:
            self.by_year[d.year].append(d)
        self.prev_close = self.dd["close"].shift(1).to_dict()
        self.sig = {d: s for d, s in E.signals(df, self.dd, name).items() if d in self.kept_set}
        self._walk = {}

    def walk(self, d: date, j: int, keep_path: bool = False) -> Trade:
        """Enter at the open of row j (a bar of session d) and run the frozen exit stack."""
        key = (d, j)
        if key in self._walk and not keep_path:
            return self._walk[key]
        atr = float(self.dd.at[d, "atr"])
        entry = self.o[j]
        stop = entry - STOP_ATR * atr
        armed = False
        peak = 0.0
        mae = 0.0
        eod = self.row[(d, E.EOD_BAR)]
        path = []
        k = j
        while True:
            note = ""
            if self.l[k] <= stop:                                   # 1. stop, intrabar
                px = self.o[k] if self.o[k] <= stop else stop
                tr = self._mk(d, j, entry, self.ts[k] + timedelta(minutes=2.5), px, "trail" if armed else "stop", atr, peak, min(mae, self.l[k] - entry))
                break
            peak = max(peak, self.h[k] - entry)
            mae = min(mae, self.l[k] - entry)
            new_stop = stop
            if peak >= TRAIL_AT * atr:                              # 2. trail, from the next bar
                armed = True
                new_stop = max(stop, entry + TRAIL_FRAC * peak)
            if keep_path:
                path.append((self.ts[k].strftime("%H:%M"), self.o[k], self.h[k], self.l[k], self.c[k], stop,
                             f"ST {'up' if self.st[k] == -1 else 'DOWN'}" + (f", stop -> {new_stop:.1f}" if new_stop != stop else "")))
            stop = new_stop
            if k == eod:                                            # 4. 15:15 close
                tr = self._mk(d, j, entry, self.ts[k] + timedelta(minutes=5), self.c[k], "eod", atr, peak, mae)
                break
            if self.st[k] == 1:                                     # 3. Supertrend flipped falling on this close
                tr = self._mk(d, j, entry, self.ts[k + 1], self.o[k + 1], "flip", atr, peak, mae)
                break
            k += 1
        tr.path = path
        if not keep_path:
            self._walk[key] = tr
        return tr

    def _mk(self, d, j, entry, exit_t, px, reason, atr, peak, mae):
        sig_t = (self.ts[j]).strftime("%H:%M")
        return Trade(self.name, d, sig_t, self.ts[j], entry, exit_t, float(px), reason, atr, peak / atr, mae / atr)

    def real_trades(self, keep_path=False) -> list[Trade]:
        out = []
        for d, s in sorted(self.sig.items()):
            j = s.i_sig + 1
            if self.ts[j].date() != d:
                continue
            out.append(self.walk(d, j, keep_path))
        return out

    def entry_row(self, d: date, t: time):
        return self.row.get((d, t))


# ---------------------------------------------------------------- options

class Pricer:
    def __init__(self, fo: dict, idx: dict[str, Index]):
        self.fo = fo
        self.dates = sorted(fo)
        self.idx = idx
        self.iv_cache = {}
        self.memo = {}
        self.fallback = Counter()
        self.missing = Counter()

    def prev_day(self, index, d):
        i = bisect.bisect_left(self.dates, d) - 1
        while i >= 0:
            day = self.fo[self.dates[i]].get(index)
            if day and day.futs:
                return self.dates[i], day
            i -= 1
        return None, None

    @staticmethod
    def years(t: datetime, expiry: date) -> float:
        return max((datetime(expiry.year, expiry.month, expiry.day, 15, 30) - t).total_seconds(), 60.0) / (365.0 * 86400)

    def chain(self, index: str, d: date):
        """(expiry, ratio, strikes, {strike: iv}) for d's contract month, from the D-1 bhavcopy; cached."""
        key = (index, d)
        if key in self.iv_cache:
            return self.iv_cache[key]
        dp, day = self.prev_day(index, d)
        res = None
        if day is None:
            self.missing["no prior bhavcopy"] += 1
        else:
            months = sorted(x for x in IO.monthly_of(day.expiries) if (x - d).days >= 3 and x in day.strikes and x in day.futs)
            if not months:
                self.missing["no monthly expiry"] += 1
            else:
                x = months[0]
                fp = day.futs[x]
                ratio = fp / self.idx[index].prev_close[d]
                ks = day.strikes[x]
                tp = self.years(datetime(dp.year, dp.month, dp.day, 15, 30), x)
                ka = min(ks, key=lambda z: abs(z - fp))
                sa = day.opts.get((x, ka, "CE"))
                iv_atm = b76_iv(sa, fp, ka, tp, "CE") if sa else None
                ivs, fb = {}, set()
                for k in ks:
                    st = day.opts.get((x, k, "CE"))
                    iv = b76_iv(st, fp, k, tp, "CE") if st else None
                    if iv is None:
                        iv = iv_atm
                        fb.add(k)
                    if iv is not None:
                        ivs[k] = iv
                res = (x, ratio, ks, ivs, fb)
        self.iv_cache[key] = res
        return res

    def strike(self, t: Trade, trial: str, entry_cut: float):
        ch = self.chain(t.index, t.d)
        if ch is None:
            return None
        x, ratio, ks, ivs, fb = ch
        f0 = t.entry * ratio
        T0 = self.years(t.entry_t, x)
        if trial == "itm":
            atm = min(ks, key=lambda k: abs(k - f0))
            i = ks.index(atm)
            if i == 0:
                self.missing["no ITM strike"] += 1
                return None
            k = ks[i - 1]
        else:
            target = 0.01 * t.entry
            best = None
            for k in ks:
                if k not in ivs or abs(k / f0 - 1) > 0.05:
                    continue
                p = b76_price(f0, k, T0, max(ivs[k] - entry_cut, 0.01), "CE")
                key = (abs(p - target), k)               # ties -> the lower strike
                if best is None or key < best[0]:
                    best = (key, k)
            if best is None:
                self.missing["no 1% strike"] += 1
                return None
            k = best[1]
        if k not in ivs:
            self.missing["no IV"] += 1
            return None
        return x, ratio, k, ivs[k], k in fb

    def price(self, t: Trade, trial: str, cuts=GRADED, count=False):
        key = (t.index, t.d, t.entry_t, t.exit_t, t.exit, trial, cuts)
        if not count and key in self.memo:
            return self.memo[key]
        out = self._price(t, trial, cuts, count)
        self.memo[key] = out
        return out

    def _price(self, t: Trade, trial: str, cuts, count):
        entry_cut, exit_cut = cuts
        s = self.strike(t, trial, GRADED[0])          # the strike rule is fixed by the graded pricing
        if s is None:
            return None
        x, ratio, k, iv, fallback = s
        if count and fallback:
            self.fallback[trial] += 1
        f0, f1 = t.entry * ratio, t.exit * ratio
        T0, T1 = self.years(t.entry_t, x), self.years(t.exit_t, x)
        iv0, iv1 = max(iv - entry_cut, 0.01), max(iv - exit_cut, 0.01)
        p0 = b76_price(f0, k, T0, iv0, "CE")
        p1 = b76_price(f1, k, T1, iv1, "CE")
        delta = abs(b76_delta(f0, k, T0, iv0, "CE"))
        b = entry_leg_cost(p0, COST_DATE)
        charges = b.total - b.stt + STAMP_BUY * p0 + entry_leg_cost(p1, COST_DATE).total
        h = HALF_SPREAD[t.index]
        spread = max(h * p0, SPREAD_FLOOR) + max(h * p1, SPREAD_FLOOR)
        unit = delta * t.entry / 1e4
        # decomposition (per share, in delta bps): delta move, IV change, the rest (gamma + theta)
        p1_flat = b76_price(f1, k, T1, iv0, "CE")
        return dict(gross=(p1 - p0) / unit, net=(p1 - p0 - charges - spread) / unit, charges=charges / unit,
                    spread=spread / unit, delta_pnl=delta * (f1 - f0) / unit, iv_pnl=(p1 - p1_flat) / unit,
                    rest=(p1_flat - p0 - delta * (f1 - f0)) / unit, p0=p0, p1=p1, k=k, iv=iv, delta=delta,
                    expiry=x, dte=(x - t.d).days, prem_pct=100 * p0 / t.entry)


# ---------------------------------------------------------------- stats

def pf(xs):
    w = sum(x for x in xs if x > 0)
    l = -sum(x for x in xs if x < 0)
    return w / l if l > 0 else float("inf")


def sharpe_trades(xs, first, last):
    if len(xs) < 2:
        return float("nan")
    per_year = len(xs) / (max((last - first).days, 1) / 365.25)
    sd = statistics.stdev(xs)
    return statistics.mean(xs) / sd * math.sqrt(per_year) if sd > 1e-12 else float("nan")


def tstat(xs):
    if len(xs) < 2:
        return float("nan")
    sd = statistics.stdev(xs)
    return statistics.mean(xs) / (sd / math.sqrt(len(xs))) if sd else float("nan")


def months_between(a, b):
    out, y, m = [], a.year, a.month
    while (y, m) <= (b.year, b.month):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def monthly(pairs, a, b):
    out = {m: 0.0 for m in months_between(a, b)}
    for t, x in pairs:
        out[t.d.strftime("%Y-%m")] += x / 1e4
    return list(out.values())


def f(x, nd=2, sign=True):
    if x is None or (isinstance(x, float) and (math.isnan(x))):
        return "n/a"
    if isinstance(x, float) and math.isinf(x):
        return "inf"
    return f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"


def summ(pairs, a, b):
    xs = [x for t, x in pairs if a <= t.d <= b]
    if not xs:
        return dict(n=0, net=float("nan"), pf=float("nan"), sh=float("nan"), t=float("nan"))
    return dict(n=len(xs), net=statistics.mean(xs), pf=pf(xs), sh=sharpe_trades(xs, a, b), t=tstat(xs))


# ---------------------------------------------------------------- placebo

def placebo_trades(ix: Index, real: list[Trade], rnd: random.Random, same_session: bool) -> list[Trade]:
    out = []
    for t in real:
        if same_session:
            d = t.d
            starts = [r for r in (ix.entry_row(d, time(hh, mm)) for hh in range(9, 14) for mm in range(0, 60, 5))
                      if r is not None and E.SIG_FIRST <= ix.ts[r].time() <= E.SIG_LAST]
            j = rnd.choice(starts) + 1
        else:
            d = rnd.choice(ix.by_year[t.d.year])
            j = ix.entry_row(d, t.entry_t.time())
            if j is None:
                continue
        out.append(ix.walk(d, j))
    return out


# ---------------------------------------------------------------- modes

def setup():
    fo = IO.load()
    idx = {n: Index(n, fo) for n in INDICES}
    return fo, idx, Pricer(fo, idx)


def mode_worked():
    fo, idx, pr = setup()
    lines = ["ST-RSI-R1-BB-v2 worked days (5 per index, seed 20261212). Times IST; bar = start time.",
             "Graded pricing: entry at D-1 settlement IV - 1.5 vol pts, exit at that IV. Option P&L in bps of delta notional.", ""]
    rnd = random.Random(SEED0)
    for n, ix in idx.items():
        real = ix.real_trades()
        by_reason = defaultdict(list)
        for t in real:
            by_reason[t.reason].append(t)
        pick = [rnd.choice(by_reason[r]) for r in ("stop", "trail", "flip", "eod") if by_reason[r]]
        pick += rnd.sample([t for t in real if t not in pick], 5 - len(pick))
        for t0 in sorted(pick, key=lambda t: t.d):
            s = ix.sig[t0.d]
            t = ix.walk(t0.d, s.i_sig + 1, keep_path=True)
            r = ix.dd.loc[t.d]
            i = s.i_sig
            lines.append(f"== {n} {t.d} ==")
            lines.append(f"D-1 H/L/C -> R1 {r['r1']:.1f}; D-1 ATR(14) {r['atr']:.1f}; stop {STOP_ATR} ATR = {STOP_ATR * r['atr']:.1f} pts, trail arms at +{TRAIL_AT * r['atr']:.1f}")
            lines.append(f"Signal bar {ix.ts[i].strftime('%H:%M')} (close {s.t_sig_close}): close {ix.c[i]:.1f} > R1 {r['r1']:.1f}, > BB upper {ix.bbu[i]:.1f}; RSI {ix.rsi[i]:.1f}; Supertrend {'up' if ix.st[i] == -1 else 'down'}")
            lines.append(f"Entry {t.entry_t.strftime('%H:%M')} open {t.entry:.1f}; exit {t.exit_t.strftime('%H:%M')} {t.exit:.1f} ({t.reason}); spot gross {t.gross_bps:+.1f} bps; MFE {t.mfe_atr:.2f} ATR, MAE {t.mae_atr:.2f} ATR")
            for row in t.path[:8] + ([("...",)] if len(t.path) > 10 else []) + (t.path[-2:] if len(t.path) > 10 else t.path[8:]):
                if len(row) == 1:
                    lines.append("   ...")
                else:
                    tt, o, h, l, c, st, note = row
                    lines.append(f"   {tt} O {o:.1f} H {h:.1f} L {l:.1f} C {c:.1f} | stop {st:.1f} | {note}")
            for trial in TRIALS:
                p = pr.price(t, trial)
                if p is None:
                    lines.append(f"   {trial}: no price")
                    continue
                lines.append(f"   {trial}: CE {p['k']:.0f} exp {p['expiry']} ({p['dte']}d), D-1 IV {100 * p['iv']:.1f}% (entry {100 * (p['iv'] - 0.015):.1f}%), "
                             f"delta {p['delta']:.2f}; premium {p['p0']:.1f} ({p['prem_pct']:.2f}% of index) -> {p['p1']:.1f}; "
                             f"gross {p['gross']:+.1f} = delta {p['delta_pnl']:+.1f} + IV {p['iv_pnl']:+.1f} + gamma/theta {p['rest']:+.1f}; "
                             f"charges {p['charges']:.1f}, spread {p['spread']:.1f}; net {p['net']:+.1f}")
            lines.append("")
    WORKED.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def cell_gate(pairs, plc95):
    is_ = summ(pairs, START, IS_END)
    seen = summ(pairs, SEEN_START, END)
    dsr = deflated_sharpe(monthly([(t, x) for t, x in pairs if t.d <= IS_END], START, IS_END), N_TRIALS)
    g = dict(is_=is_, seen=seen, dsr=dsr, plc=plc95)
    g["G1"] = is_["pf"] > 1.15
    g["G2"] = is_["sh"] > 0.60
    g["G3"] = is_["net"] > plc95
    g["G4"] = seen["n"] > 0 and seen["net"] > 0
    g["G5"] = dsr["dsr"] == dsr["dsr"] and dsr["dsr"] > 0.50
    g["pass"] = all(g[f"G{i}"] for i in range(1, 6))
    return g


def ok(b):
    return "PASS" if b else "fail"


def table(rows, head):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows] + [""]


def mode_full():
    fo, idx, pr = setup()
    L = ["# ST-RSI-R1-BB-v2, NIFTY and BANKNIFTY monthly calls: results (2026-12-12)", "",
         "Pre-registered in `docs/ST_RSI_R1_BB_V2_PREREG_2026-12-12.md` (09c6c3a), committed before this run. "
         f"Window {START} .. {END}; discovery to {IS_END}, seen period from {SEEN_START}. N = {N_TRIALS}. "
         "Graded pricing (user): entry at the strike's D-1 settlement IV - 1.5 vol points, exit at that IV, which is favourable to the trade. "
         "Produced by `python -m research.st_rsi.run full`; the verdict section at the end is hand-written after reading the tables.", ""]
    cells, all_rows = {}, []
    spot_rows, rep_rows = [], []
    for n, ix in idx.items():
        real = ix.real_trades()
        # placebos on the spot path (option pricing applied per cell below)
        plc_sets = [placebo_trades(ix, real, random.Random(SEED0 + s), False) for s in range(SEEDS)]
        same_sets = [placebo_trades(ix, real, random.Random(SEED0 + 10_000 + s), True) for s in range(SEEDS)]
        # spot reference
        for label, a, b in (("discovery", START, IS_END), ("seen 2024-26", SEEN_START, END)):
            g = [t.gross_bps for t in real if a <= t.d <= b]
            spot_rows.append([n, label, len(g), f(statistics.mean(g)), f(pf(g), 2, False), f(tstat(g)),
                              f(statistics.mean(x - 3.5 for x in g)), f(statistics.mean(x - 8.39 for x in g))])
        # v1 replication (user's audit, 2026-12-12): ST-flip exit only, expiry days kept, closes 09:20-14:45
        rep_rows.append([n] + v1_replication(ix, fo))
        for trial in TRIALS:
            pairs, recs = [], []
            for t in real:
                p = pr.price(t, trial, count=True)
                if p is not None:
                    pairs.append((t, p["net"]))
                    recs.append((t, p))
            means = []
            for ps in plc_sets:
                xs = [q["net"] for q in (pr.price(t, trial) for t in ps if START <= t.d <= IS_END) if q is not None]
                means.append(statistics.mean(xs))
            means.sort()
            plc95 = means[int(0.95 * SEEDS) - 1]
            smeans = []
            for ps in same_sets:
                xs = [q["net"] for q in (pr.price(t, trial) for t in ps if START <= t.d <= IS_END) if q is not None]
                smeans.append(statistics.mean(xs))
            smeans.sort()
            g = cell_gate(pairs, plc95)
            g["same95"] = smeans[int(0.95 * SEEDS) - 1]
            g["recs"] = recs
            g["sens"] = {}
            for lab, cuts in PRICINGS.items():
                pp = [(t, pr.price(t, trial, cuts)["net"]) for t, _ in pairs]
                ms = []
                for ps in plc_sets:
                    xs = [q["net"] for q in (pr.price(t, trial, cuts) for t in ps if START <= t.d <= IS_END) if q is not None]
                    ms.append(statistics.mean(xs))
                ms.sort()
                g["sens"][lab] = cell_gate(pp, ms[int(0.95 * SEEDS) - 1])
            cells[(n, trial)] = g
            all_rows += [(n, trial, t, p) for t, p in recs]

    L += ["## Gate per cell (graded pricing)", ""]
    rows = []
    for (n, trial), g in cells.items():
        i, s, d = g["is_"], g["seen"], g["dsr"]
        rows.append([n, trial, f"{f(i['pf'], 2, False)} {ok(g['G1'])}", f"{f(i['sh'])} {ok(g['G2'])}",
                     f"{f(i['net'])} vs {f(g['plc'])} {ok(g['G3'])}", f"{f(s['net'])} (n {s['n']}, PF {f(s['pf'], 2, False)}) {ok(g['G4'])}",
                     f"{f(d['dsr'], 3, False)} {ok(g['G5'])}", f"**{'PASS' if g['pass'] else 'FAIL'}**"])
    L += table(rows, ["Index", "Trial", "G1 PF > 1.15", "G2 Sharpe > 0.60", "G3 net vs placebo 95th", "G4 2024-26 net > 0", "G5 DSR > 0.50", "Cell"])
    L += ["Discovery n and net per cell: " + "; ".join(f"{n} {tr} n {g['is_']['n']} net {f(g['is_']['net'])} bps (t {f(g['is_']['t'])})" for (n, tr), g in cells.items()) + ".",
          "Same-session random-time placebo, 95th pct of discovery mean (reported, not graded): " + "; ".join(f"{n} {tr} {f(g['same95'])}" for (n, tr), g in cells.items()) + ".",
          f"Trades without a price: {dict(pr.missing)}; IV from the D-1 ATM strike (fallback): {dict(pr.fallback)}.", ""]
    adv = []
    for n in INDICES:
        p = [(tr, cells[(n, tr)]) for tr in TRIALS if cells[(n, tr)]["pass"]]
        if p:
            adv.append(f"{n} {max(p, key=lambda z: z[1]['is_']['sh'])[0]}")
    L += [f"**Advancing to forward paper: {', '.join(adv) if adv else 'none'}.**", ""]

    L += ["## Every gate line under each pricing (only the first row of each cell is graded)", ""]
    rows = []
    for (n, trial), g in cells.items():
        for lab, h in g["sens"].items():
            a, b = h["is_"], h["seen"]
            rows.append([n, trial, lab, f"{f(a['pf'], 2, False)} {ok(h['G1'])}", f"{f(a['sh'])} {ok(h['G2'])}",
                         f"{f(a['net'])} vs {f(h['plc'])} {ok(h['G3'])}", f"{f(b['net'])} (PF {f(b['pf'], 2, False)}) {ok(h['G4'])}",
                         f"{f(h['dsr']['dsr'], 3, False)} {ok(h['G5'])}", "PASS" if h["pass"] else "fail"])
    L += table(rows, ["Index", "Trial", "Pricing", "G1 disc. PF", "G2 disc. Sharpe", "G3 disc. net vs placebo 95th", "G4 2024-26 net", "G5 DSR", "All five"])

    L += ["## Spot reference (index points, frozen exits)", ""]
    L += table(spot_rows, ["Index", "Period", "n", "Gross bps", "PF", "t", "Net at 3.5 bps", "Net at 8.39 bps"])
    L += ["## Replication of the user's v1 audit (reported, not graded)", "",
          "v1 per the user (2026-12-12): entry at the signal close, exit on a Supertrend flip (at that close) or 15:15, expiry days kept, signal closes 09:20-14:45. Audit: NIFTY +7.10 bps (448 trades), BANKNIFTY +10.32 (512).", ""]
    L += table(rep_rows, ["Index", "n", "Gross bps", "PF", "t", "Flip exits", "2024-26 gross"])

    L += ["## Option leg decomposition, all years (graded pricing, means in bps of delta notional)", ""]
    rows = []
    for (n, trial), g in cells.items():
        ps = [p for _, p in g["recs"]]
        m = lambda k: f(statistics.mean(p[k] for p in ps))
        rows.append([n, trial, len(ps), m("delta_pnl"), m("iv_pnl"), m("rest"), m("gross"), m("charges"), m("spread"), m("net"),
                     f(statistics.mean(p["delta"] for p in ps), 2, False), f(statistics.mean(p["dte"] for p in ps), 1, False),
                     f(statistics.mean(p["prem_pct"] for p in ps), 2, False)])
    L += table(rows, ["Index", "Trial", "n", "Delta", "IV", "Gamma+theta", "Gross", "Charges", "Spread", "Net", "Mean delta", "Mean DTE", "Premium % index"])

    def brk(key, title):
        out = []
        for (n, trial), g in cells.items():
            grp = defaultdict(list)
            for t, p in g["recs"]:
                grp[key(t, p)].append(p["net"])
            rows = [[n, trial, k, len(v), f(statistics.mean(v)), f(pf(v), 2, False)] for k, v in sorted(grp.items())]
            out += rows
        return [f"### By {title}", ""] + table(out, ["Index", "Trial", title, "n", "Net", "PF"])

    L += ["## Breakdowns (graded pricing, net bps of delta notional)", ""]
    L += brk(lambda t, p: t.d.year, "year")
    L += brk(lambda t, p: t.reason, "exit reason")
    L += brk(lambda t, p: "09:30-10:00" if t.sig_t <= "10:00" else ("10:05-11:30" if t.sig_t <= "11:30" else "11:35-13:35"), "entry time")
    L += brk(lambda t, p: "DTE 3-10" if p["dte"] <= 10 else ("DTE 11-20" if p["dte"] <= 20 else "DTE 21+"), "DTE bucket")
    L += brk(lambda t, p: "delta < 0.45" if p["delta"] < 0.45 else ("0.45-0.60" if p["delta"] < 0.60 else "delta >= 0.60"), "entry delta")
    L += ["Realised intraday IV change on signal days from the recorded chains (prereg diagnostic 6): not in this run. "
          "The chain archive is on the VM, not in this repo's data cache; it is a separate read.", ""]
    OUT_DOC.write_text("\n".join(L) + "\n", encoding="utf-8")
    write_trades(all_rows)
    print("\n".join(L))


def v1_replication(ix: Index, fo: dict):
    df = E.load_bars(ix.name)
    sig = E.signals(df, ix.dd, ix.name, time(9, 15), time(14, 40))
    xs, flips, seen = [], 0, []
    for d, s in sorted(sig.items()):
        if not (START <= d <= END) or ix.dd.at[d, "nbars"] < E.MIN_SESSION_BARS or (d, E.EOD_BAR) not in ix.row:
            continue
        i = s.i_sig
        eod = ix.row[(d, E.EOD_BAR)]
        k = i + 1
        while k < eod and ix.st[k] != 1:
            k += 1
        flips += k < eod
        x = (ix.c[k] / s.sig_close - 1) * 1e4
        xs.append(x)
        if d >= SEEN_START:
            seen.append(x)
    return [len(xs), f(statistics.mean(xs)), f(pf(xs), 2, False), f(tstat(xs)), flips, f(statistics.mean(seen))]


def write_trades(rows):
    import csv
    LAB_TRADES.mkdir(parents=True, exist_ok=True)
    for trial in TRIALS:
        with open(LAB_TRADES / f"st_rsi_v2_{trial}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["trade_id", "symbol", "side", "entry_time", "entry_price", "exit_time", "exit_price", "qty",
                        "gross", "cost", "net", "chart_symbol", "note"])
            for i, (n, tr, t, p) in enumerate([r for r in rows if r[1] == trial], 1):
                w.writerow([i, f"{n} {p['expiry']:%d%b%y} {p['k']:.0f} CE (modelled)", "long", t.entry_t.strftime("%Y-%m-%d %H:%M"),
                            round(p["p0"], 2), t.exit_t.strftime("%Y-%m-%d %H:%M"), round(p["p1"], 2), "1 lot",
                            round(p["gross"], 2), round(p["charges"] + p["spread"], 2), round(p["net"], 2), n,
                            f"exit {t.reason} · index {t.entry:.1f} -> {t.exit:.1f} · delta {p['delta']:.2f} · DTE {p['dte']}"])


if __name__ == "__main__":
    {"worked": mode_worked, "full": mode_full}[sys.argv[1]]()
