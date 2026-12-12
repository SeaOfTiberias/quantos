"""ST-RSI round C (prereg docs/ST_RSI_ROUND_C_PREREG_2026-12-12.md, a00bd40).

    python -m research.st_rsi.round_c check      # signals per config/year + Breeze request list (no P&L)
    python -m research.st_rsi.round_c worked     # 5 worked trades per index (needs the option cache)
    python -m research.st_rsi.round_c full       # Q0 + 48-config grid, gate, diagnostics

Index: 3-minute bars (data_cache/index_3m). Options: real 1-minute bars from ICICI Breeze, cached in
data_cache/st_rsi_c/options.jsonl (one line per (index, day, expiry, strike))."""
from __future__ import annotations

import bisect
import csv
import json
import math
import random
import statistics
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from core.options.vrp.costs import entry_leg_cost  # noqa: E402
from research.atr_vwap import index_options as IO  # noqa: E402
from research.st_rsi import engine as E  # noqa: E402

IDX3 = ROOT / "data_cache/index_3m"
CACHE = ROOT / "data_cache/st_rsi_c"
REQS = CACHE / "requests.csv"
OPTS = CACHE / "options.jsonl"
START, END = date(2019, 4, 1), date(2026, 11, 27)
IS_END, SEEN_START = date(2023, 12, 31), date(2024, 1, 1)
N_TRIALS = 319
SEEDS, SEED0 = 200, 20261213
MIN_BARS = 100
SIG_FIRST, SIG_LAST = time(9, 15), time(14, 57)        # bar starts; closes 09:18 .. 15:00
SQUARE_OFF = time(15, 12)                               # the 3m bar whose close is 15:15
STEP = {"NIFTY": 50, "BANKNIFTY": 100}
BREEZE_CODE = {"NIFTY": "NIFTY", "BANKNIFTY": "CNXBAN"}
LOT_2026 = {"NIFTY": 65, "BANKNIFTY": 30}
HALF = {("NIFTY", True): 0.0033 / 2, ("NIFTY", False): 0.0025 / 2,
        ("BANKNIFTY", True): 0.0047 / 2, ("BANKNIFTY", False): 0.0033 / 2}
SPREAD_FLOOR = 0.05
COST_DATE = date(2026, 4, 1)
STAMP_BUY = 0.00003
INDICES = ("NIFTY", "BANKNIFTY")
EXPIRY_MODES = ("all", "expiry_only", "skip_expiry")
FILTERS = ("none", "narrow_cpr", "daily_trend", "beyond_range")
EXITS = ("q0", "q0_stop")
CONFIGS = [(e, f, x) for e in EXPIRY_MODES for f in FILTERS for x in EXITS]
Q0 = ("all", "none", "q0")


def label(c):
    return "/".join(c)


# ---------------------------------------------------------------- index side

class Index:
    def __init__(self, name: str, fo: dict):
        self.name = name
        df = pd.read_csv(IDX3 / f"{name}.csv")
        df["ts"] = pd.to_datetime(df["ts_ist"])
        df = df.drop(columns="ts_ist").sort_values("ts").reset_index(drop=True)
        df["d"] = df["ts"].dt.date
        df["t"] = df["ts"].dt.time
        h, l, c = (df[k].to_numpy(float) for k in ("high", "low", "close"))
        self.st = E.supertrend_dir(h, l, c, 10, 2.0)
        self.rsi = E.rsi(c, 14)
        self.ts = df["ts"].to_list()
        self.d = df["d"].to_list()
        self.t = df["t"].to_list()
        self.o, self.h, self.l, self.c = df["open"].to_numpy(float), h, l, c
        g = df.groupby("d")
        dd = pd.DataFrame({"high": g["high"].max(), "low": g["low"].min(), "close": g["close"].last(), "nbars": g.size()})
        p = (dd["high"] + dd["low"] + dd["close"]) / 3
        bc = (dd["high"] + dd["low"]) / 2
        width = ((2 * p - bc) - bc).abs() / p
        pct30 = width.shift(1).rolling(60).quantile(0.30)        # the 60 sessions before that day
        dd["narrow_prev"] = (width < pct30).shift(1)            # D-1's CPR narrow, used on D
        dd["sma20_prev"] = dd["close"].rolling(20).mean().shift(1)
        dd["close_prev"] = dd["close"].shift(1)
        dd["high_prev"] = dd["high"].shift(1)
        atr = E.rma(E.true_range(dd["high"].to_numpy(), dd["low"].to_numpy(), dd["close"].to_numpy()), 14)
        dd["atr_prev"] = pd.Series(atr, index=dd.index).shift(1)
        dd["prev_d"] = pd.Series(dd.index, index=dd.index).shift(1)
        self.dd = dd
        self.rows = defaultdict(list)
        for i, d in enumerate(self.d):
            self.rows[d].append(i)
        fo_days = sorted(fo)
        self.cur_exp, self.is_exp, self.kept = {}, {}, []
        for d, r in dd.iterrows():
            if not (START <= d <= END) or r["nbars"] < MIN_BARS or pd.isna(r["atr_prev"]) or pd.isna(r["sma20_prev"]):
                continue
            j = bisect.bisect_left(fo_days, d) - 1
            if j < 0 or fo_days[j] != r["prev_d"] or name not in fo[fo_days[j]]:
                continue
            xs = sorted(x for x in fo[fo_days[j]][name].expiries if x >= d)
            if not xs:
                continue
            if not any(self.t[i] == SQUARE_OFF for i in self.rows[d]):
                continue
            self.cur_exp[d] = xs[0]
            self.is_exp[d] = xs[0] == d
            self.kept.append(d)
        self.by_year = defaultdict(list)
        for d in self.kept:
            self.by_year[d.year].append(d)

    def day_ok(self, d, mode, filt):
        if mode == "expiry_only" and not self.is_exp[d]:
            return False
        if mode == "skip_expiry" and self.is_exp[d]:
            return False
        r = self.dd.loc[d]
        if filt == "narrow_cpr" and r["narrow_prev"] is not True:
            return False
        if filt == "daily_trend" and not r["close_prev"] > r["sma20_prev"]:
            return False
        return True

    def entry(self, d, mode, filt):
        """Row of the first qualifying signal bar on d, or None."""
        if not self.day_ok(d, mode, filt):
            return None
        hp = self.dd.at[d, "high_prev"]
        for i in self.rows[d]:
            if not (SIG_FIRST <= self.t[i] <= SIG_LAST):
                continue
            if self.st[i] == -1 and self.rsi[i] > 70 and (filt != "beyond_range" or self.c[i] > hp):
                return i
        return None

    def exit(self, d, i, stop_on: bool):
        """(row, reason, index_exit) after a signal at row i. Supertrend close exits at that close; the stop
        exits intrabar (index at the stop); 15:15 at the 15:12 bar close."""
        stop = self.c[i] - 0.25 * self.dd.at[d, "atr_prev"] if stop_on else -math.inf
        for k in self.rows[d]:
            if k <= i:
                continue
            if self.l[k] <= stop:
                return k, "stop", min(self.o[k], stop)
            if self.st[k] == 1:
                return k, "st", self.c[k]
            if self.t[k] == SQUARE_OFF:
                return k, "eod", self.c[k]
        k = self.rows[d][-1]
        return k, "eod", self.c[k]

    def close_dt(self, i):          # a 3m bar's close time
        return self.ts[i] + timedelta(minutes=3)

    def strike(self, i):
        s = STEP[self.name]
        return int(round(self.c[i] / s) * s)


def setup():
    fo = IO.load()
    return fo, {n: Index(n, fo) for n in INDICES}


def all_entries(ix: Index):
    """{config: [(d, row)]} for every config (exit variants share entries)."""
    out = {}
    for mode in EXPIRY_MODES:
        for filt in FILTERS:
            es = [(d, i) for d in ix.kept if (i := ix.entry(d, mode, filt)) is not None]
            for x in EXITS:
                out[(mode, filt, x)] = es
    return out


def mode_check():
    fo, idx = setup()
    CACHE.mkdir(parents=True, exist_ok=True)
    L = [f"ST-RSI round C data check. Window {START} .. {END}. Index only, no P&L.", ""]
    reqs = set()
    for n, ix in idx.items():
        ent = all_entries(ix)
        ny = Counter(d.year for d in ix.kept)
        ne = Counter(d.year for d in ix.kept if ix.is_exp[d])
        L.append(f"== {n} == sessions kept {len(ix.kept)} (expiry days {sum(ne.values())}); by year: "
                 + ", ".join(f"{y} {ny[y]}/{ne[y]}" for y in sorted(ny)))
        L.append("signals per config (exit variants share entries): config | total | by year")
        for (mode, filt, x), es in ent.items():
            if x != "q0":
                continue
            cy = Counter(d.year for d, _ in es)
            L.append(f"   {mode}/{filt} | {len(es)} | " + ", ".join(f"{y} {cy[y]}" for y in sorted(cy)))
            for d, i in es:
                reqs.add((n, d.isoformat(), ix.cur_exp[d].isoformat(), ix.strike(i)))
        q0 = ent[Q0]
        tt = Counter(ix.close_dt(i).strftime("%H") for _, i in q0)
        L.append("   Q0 signal close hour: " + ", ".join(f"{h} {tt[h]}" for h in sorted(tt)))
        L.append("")
    with open(REQS, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["index", "day", "expiry", "strike"])
        for r in sorted(reqs):
            w.writerow(r)
    L.append(f"Breeze request list: {len(reqs)} unique (index, day, expiry, strike) -> {REQS.relative_to(ROOT)}")
    (Path(__file__).with_name("round_c_check_2026-12-12.txt")).write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


# ---------------------------------------------------------------- option side

def load_opts():
    out = {}
    with open(OPTS, encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            bars = {b[0]: b for b in r["bars"]}
            out[(r["index"], r["day"], r["expiry"], r["req_strike"])] = (r["strike"], bars)
    return out


def opt_open(bars: dict, dt: datetime):
    """Open of the 1-minute option bar starting at dt, or the next one within 3 minutes."""
    for m in range(4):
        b = bars.get((dt + timedelta(minutes=m)).strftime("%H:%M"))
        if b:
            return float(b[1]), (dt + timedelta(minutes=m)).strftime("%H:%M")
    return None, None


@dataclass
class Trade:
    index: str
    d: date
    cfg: tuple
    entry_t: str
    exit_t: str
    reason: str
    idx_in: float
    idx_out: float
    k: int
    expiry: date
    p0: float
    p1: float
    cost: float
    dte: int

    @property
    def net_pts(self):
        return self.p1 - self.p0 - self.cost

    @property
    def net(self):                      # bps of index per option
        return self.net_pts / self.idx_in * 1e4

    @property
    def gross(self):
        return (self.p1 - self.p0) / self.idx_in * 1e4

    @property
    def idx_bps(self):
        return (self.idx_out / self.idx_in - 1) * 1e4


def price(ix: Index, opts, cfg, d, i, miss: Counter):
    x = ix.cur_exp[d]
    key = (ix.name, d.isoformat(), x.isoformat(), ix.strike(i))
    if key not in opts:
        miss["not fetched"] += 1
        return None
    k, bars = opts[key]
    if not bars:
        miss["no option data"] += 1
        return None
    k_exit, reason, idx_out = ix.exit(d, i, cfg[2] == "q0_stop")
    t_in = ix.close_dt(i)
    t_out = ix.ts[k_exit] + timedelta(minutes=1) if reason == "stop" else ix.close_dt(k_exit)
    p0, m0 = opt_open(bars, t_in)
    p1, m1 = opt_open(bars, t_out)
    if p0 is None or p1 is None:
        miss["minute missing"] += 1
        return None
    zero = x == d
    h = HALF[(ix.name, zero)]
    b = entry_leg_cost(p0, COST_DATE)
    cost = b.total - b.stt + STAMP_BUY * p0 + entry_leg_cost(p1, COST_DATE).total
    cost += max(h * p0, SPREAD_FLOOR) + max(h * p1, SPREAD_FLOOR)
    return Trade(ix.name, d, cfg, m0, m1, reason, ix.c[i], idx_out, k, x, p0, p1, cost, (x - d).days)


# ---------------------------------------------------------------- stats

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
    y, m = a.year, a.month
    while (y, m) <= (b.year, b.month):
        out[f"{y:04d}-{m:02d}"] = 0.0
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    for t in ts:
        if a <= t.d <= b:
            out[t.d.strftime("%Y-%m")] += t.net / 1e4
    return list(out.values())


def f(x, nd=2, sign=True):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    if isinstance(x, float) and math.isinf(x):
        return "inf"
    return f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"


def table(rows, head):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows] + [""]


def placebo95(ix: Index, cfg, real: list, ents: list):
    """Index-path placebo: random session of the same year (allowed by the expiry mode), entry at the
    same clock time, same exit rule. Returns (real discovery mean index bps, 95th pct of placebo means)."""
    mode = cfg[0]
    pool = defaultdict(list)
    for d in ix.kept:
        if (mode == "expiry_only" and not ix.is_exp[d]) or (mode == "skip_expiry" and ix.is_exp[d]):
            continue
        pool[d.year].append(d)
    at = {(ix.d[i], ix.t[i]): i for i in range(len(ix.d))}
    cache = {}

    def move(d, i):
        if (d, i) not in cache:
            _, _, out = ix.exit(d, i, cfg[2] == "q0_stop")
            cache[(d, i)] = (out / ix.c[i] - 1) * 1e4
        return cache[(d, i)]

    disc = [(d, i) for d, i in ents if d <= IS_END]
    real_mean = statistics.mean(move(d, i) for d, i in disc)
    means = []
    for s in range(SEEDS):
        rnd = random.Random(SEED0 + s)
        xs = []
        for d, i in disc:
            d2 = rnd.choice(pool[d.year])
            j = at.get((d2, ix.t[i]))
            if j is not None:
                xs.append(move(d2, j))
        means.append(statistics.mean(xs))
    means.sort()
    return real_mean, means[int(0.95 * SEEDS) - 1]


def gate(ix, cfg, trades, ents):
    a = summ(trades, START, IS_END); b = summ(trades, SEEN_START, END)
    from scripts.measure_e4_book import deflated_sharpe
    dsr = deflated_sharpe(monthly(trades, START, IS_END), N_TRIALS)
    rm, p95 = placebo95(ix, cfg, trades, ents)
    g = dict(a=a, b=b, dsr=dsr, rm=rm, p95=p95)
    g["G1"], g["G2"] = a["pf"] > 1.15, a["sh"] > 0.60
    g["G3"], g["G4"] = rm > p95, b["n"] > 0 and b["net"] > 0
    g["G5"] = dsr["dsr"] == dsr["dsr"] and dsr["dsr"] > 0.50
    g["pass"] = all(g[f"G{i}"] for i in range(1, 6))
    return g


def ok(x):
    return "PASS" if x else "fail"


def gate_rows(n, lab, g):
    a, b = g["a"], g["b"]
    return [n, lab, f"{f(a['pf'], 2, False)} {ok(g['G1'])}", f"{f(a['sh'])} {ok(g['G2'])}",
            f"{f(g['rm'])} vs {f(g['p95'])} {ok(g['G3'])}", f"{f(b['net'])} (n {b['n']}, PF {f(b['pf'], 2, False)}) {ok(g['G4'])}",
            f"{f(g['dsr']['dsr'], 3, False)} {ok(g['G5'])}", f"**{'PASS' if g['pass'] else 'FAIL'}**"]


GATE_HEAD = ["Index", "Config", "G1 disc. PF > 1.15", "G2 disc. Sharpe > 0.60", "G3 index move vs placebo 95th (bps)",
             "G4 2024-26 net > 0", "G5 DSR > 0.50", "Result"]

USER_CONTRACTS = [("NIFTY", date(2024, 9, 12), 24850), ("BANKNIFTY", date(2024, 6, 19), 51100), ("BANKNIFTY", date(2024, 7, 31), 51600),
                  ("BANKNIFTY", date(2024, 9, 18), 51300), ("BANKNIFTY", date(2024, 4, 30), 48500)]


def run_all():
    fo, idx = setup()
    opts = load_opts()
    res, ents_all, miss = {}, {}, {n: Counter() for n in INDICES}
    for n, ix in idx.items():
        ents = all_entries(ix)
        ents_all[n] = ents
        for cfg, es in ents.items():
            res[(n, cfg)] = [t for d, i in es if (t := price(ix, opts, cfg, d, i, miss[n])) is not None]
    return fo, idx, res, ents_all, miss


def mode_worked():
    fo, idx, res, ents_all, miss = run_all()
    L = ["ST-RSI round C worked trades (Q0 and Q0+stop), real Breeze option prices. Times IST.", ""]
    rnd = random.Random(SEED0)
    for n, ix in idx.items():
        q0 = res[(n, Q0)]
        pick = [t for t in q0 if (n, t.d) == ("NIFTY", date(2024, 9, 12))]
        pick += rnd.sample([t for t in q0 if t not in pick], 5 - len(pick))
        for t in sorted(pick, key=lambda z: z.d):
            r = ix.dd.loc[t.d]
            ts = [x for x in res[(n, ("all", "none", "q0_stop"))] if x.d == t.d]
            L.append(f"== {n} {t.d} ({t.d:%a}) == expiry {t.expiry} ({t.dte} DTE); D-1 ATR {r['atr_prev']:.1f}")
            i = next(i for i in ix.rows[t.d] if ix.close_dt(i).strftime('%H:%M') <= t.entry_t and ix.st[i] == -1 and ix.rsi[i] > 70)
            L.append(f"   signal bar {ix.ts[i]:%H:%M} close {ix.c[i]:.1f}: Supertrend up, RSI {ix.rsi[i]:.1f} -> CE {t.k} bought at the {t.entry_t} minute open {t.p0:.2f}")
            L.append(f"   Q0 exit: {t.reason} -> option {t.exit_t} open {t.p1:.2f}; index {t.idx_in:.1f} -> {t.idx_out:.1f} ({t.idx_bps:+.1f} bps); "
                     f"option {t.p1 - t.p0:+.2f} pts, cost {t.cost:.2f}, net {t.net_pts:+.2f} pts = {t.net:+.2f} bps of index = Rs {t.net_pts * LOT_2026[n]:+,.0f}/lot (2026 lot)")
            for z in ts:
                L.append(f"   Q0+stop: {z.reason} at {z.exit_t}, option {z.p1:.2f}, net {z.net:+.2f} bps")
            L.append("")
    L.append(f"Missing: {dict((n, dict(m)) for n, m in miss.items())}")
    Path(__file__).with_name("round_c_worked_2026-12-12.txt").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


def mode_full():
    fo, idx, res, ents_all, miss = run_all()
    L = ["# ST-RSI round C: results (2026-12-12)", "",
         f"Pre-registered in `docs/ST_RSI_ROUND_C_PREREG_2026-12-12.md` (a00bd40) before any P&L. Window {START} .. {END}; "
         f"discovery to {IS_END}. Real 1-minute option prices from ICICI Breeze; 2026 charges + p75 recorded spreads. N = {N_TRIALS}. "
         "Net is in bps of index per option (option points / index x 1e4). Produced by `python -m research.st_rsi.round_c full`; "
         "the verdict section is hand-written after reading the tables.", ""]
    # grid table
    rows, picks = [], {}
    for n in INDICES:
        best = None
        for cfg in CONFIGS:
            ts = res[(n, cfg)]
            a, b = summ(ts, START, IS_END), summ(ts, SEEN_START, END)
            q = a["n"] >= 60 and a["pf"] > 1.15 and a["sh"] > 0.60
            rows.append([n, label(cfg) + (" (Q0)" if cfg == Q0 else ""), a["n"], f(a["net"]), f(a["pf"], 2, False), f(a["sh"]),
                         b["n"], f(b["net"]), f(b["pf"], 2, False), "yes" if q else ""])
            if q and (best is None or a["sh"] > best[1]):
                best = (cfg, a["sh"])
        picks[n] = best[0] if best else None
    L += ["## Grid (24 configurations per index)", ""]
    L += table(rows, ["Index", "Config (expiry/filter/exit)", "Disc. n", "Disc. net", "Disc. PF", "Disc. Sharpe", "2024-26 n", "2024-26 net", "2024-26 PF", "Qualifies for pick"])
    # gates
    L += ["## Gate: Q0 (the Quantman rule as written) and the Stage C pick per index", ""]
    grows, gates = [], {}
    for n, ix in idx.items():
        for lab, cfg in (("Q0 " + label(Q0), Q0), ("pick (tuned) " + (label(picks[n]) if picks[n] else "none"), picks[n])):
            if cfg is None:
                grows.append([n, lab, "", "", "", "", "", "no configuration qualified"]); continue
            g = gate(ix, cfg, res[(n, cfg)], ents_all[n][cfg])
            gates[(n, cfg)] = g
            grows.append(gate_rows(n, lab, g))
    L += table(grows, GATE_HEAD)
    L += [f"Missing option data: {dict((n, dict(m)) for n, m in miss.items())}.", ""]
    # diagnostics for Q0 and picks
    show = [(n, Q0) for n in INDICES] + [(n, picks[n]) for n in INDICES if picks[n] and picks[n] != Q0]

    def brk(key, title):
        out = []
        for n, cfg in show:
            g = defaultdict(list)
            for t in res[(n, cfg)]:
                g[key(t)].append(t.net)
            out += [[n, label(cfg), k, len(v), f(statistics.mean(v)), f(pf(v), 2, False), f"{sum(v):+.0f}"] for k, v in sorted(g.items())]
        return [f"### By {title}", ""] + table(out, ["Index", "Config", title, "n", "Net/trade", "PF", "Sum"])

    L += ["## Diagnostics (Q0 and the picks; net bps of index per option)", ""]
    L += brk(lambda t: t.d.year, "year")
    L += brk(lambda t: t.reason, "exit reason")
    L += brk(lambda t: "0 DTE" if t.dte == 0 else ("1-2 DTE" if t.dte <= 2 else "3+ DTE"), "DTE")
    L += brk(lambda t: t.entry_t[:2] + ":xx", "entry hour")
    # concentration
    rows = []
    for n, cfg in show:
        xs = sorted((t.net for t in res[(n, cfg)]), reverse=True)
        tot = sum(xs)
        rows.append([n, label(cfg), len(xs), f"{tot:+.0f}", f"{sum(xs[:5]):+.0f}", f"{sum(xs[:10]):+.0f}", f"{tot - sum(xs[:10]):+.0f}",
                     f"{100 * sum(1 for x in xs if x > 0) / len(xs):.0f}%"])
    L += ["### Concentration", ""] + table(rows, ["Index", "Config", "n", "Sum (bps)", "Top 5", "Top 10", "Sum without top 10", "Win rate"])
    # rupees
    rows = []
    for n, cfg in show:
        ts = res[(n, cfg)]
        r_all = sum(t.net_pts for t in ts) * LOT_2026[n]
        r_q = sum(t.net_pts for t in ts if t.d <= date(2026, 6, 30)) * LOT_2026[n]
        rows.append([n, label(cfg), f"Rs {r_all:,.0f}", f"Rs {r_q:,.0f}"])
    L += ["### Rupees at 1 lot (2026 lot sizes; Quantman showed Rs 3,14,954 for 2019-04 .. 2026-06, sizing unknown)", ""]
    L += table(rows, ["Index", "Config", "Net, full window", "Net, 2019-04 .. 2026-06"])
    # user's contracts
    rows = []
    for n, d, k in USER_CONTRACTS:
        for cfg in (Q0,) + ((picks[n],) if picks[n] and picks[n] != Q0 else ()):
            t = next((t for t in res[(n, cfg)] if t.d == d), None)
            rows.append([n, d, k, label(cfg), "no trade" if t is None else f"CE {t.k} {t.entry_t} {t.p0:.1f} -> {t.exit_t} {t.p1:.1f} ({t.reason}), net {t.net:+.1f} bps"])
    L += ["### The user's five P&L contracts", ""] + table(rows, ["Index", "Day", "User's strike", "Config", "What the rule did"])
    OUT_DOC = ROOT / "docs/ST_RSI_ROUND_C_RESULTS_2026-12-12.md"
    OUT_DOC.write_text("\n".join(L) + "\n", encoding="utf-8")
    # lab trades
    lab = ROOT / "research/lab/trades"
    for n, cfg in show:
        name = "st_rsi_c_q0" if cfg == Q0 else "st_rsi_c_pick"
        path = lab / f"{name}.csv"
        new = not path.exists() or (n == INDICES[0])
        with open(path, "w" if new else "a", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(["trade_id", "symbol", "side", "entry_time", "entry_price", "exit_time", "exit_price", "qty", "gross", "cost", "net", "chart_symbol", "note"])
            for j, t in enumerate(res[(n, cfg)], 1):
                w.writerow([f"{n[0]}{j}", f"{n} {t.expiry:%d%b%y} {t.k} CE", "long", f"{t.d} {t.entry_t}", t.p0, f"{t.d} {t.exit_t}", t.p1, "1 lot",
                            round(t.gross, 2), round(t.cost / t.idx_in * 1e4, 2), round(t.net, 2), n, f"{label(cfg)} · exit {t.reason} · DTE {t.dte}"])
    print("\n".join(L))


if __name__ == "__main__":
    {"check": mode_check, "worked": mode_worked, "full": mode_full}[sys.argv[1]]()
