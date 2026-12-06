"""ATR-30m-VWAP-v2: data check, worked days, Stage A and round B1 (docs/ATR_30M_VWAP_PREREG_2026-12-06.md).

    python -m research.atr_vwap.run check
    python -m research.atr_vwap.run worked
    python -m research.atr_vwap.run full --tv <dir with nifty.csv, bn.csv>   (writes the results doc)
"""
from __future__ import annotations

import argparse
import csv
import random
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

from research.atr_vwap import engine as E

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.measure_overnight_futures import COST_2026, round_trip_bps  # noqa: E402
from scripts.measure_e4_book import deflated_sharpe  # noqa: E402

INDICES = {"NIFTY": 65, "BANKNIFTY": 30}         # 2026 lot sizes (charges only: the Rs 20 brokerage cap)
START, END = date(2019, 1, 1), date(2026, 11, 30)
IS_END = date(2023, 12, 31)
SEEN_START = date(2024, 1, 1)
N_TRIALS = 256
SEEDS, SEED0 = 200, 20261206
MIN_IS_TRADES = 150
B0 = E.Config()


def load() -> dict[str, list[E.Session]]:
    return {n: E.load_sessions(ROOT / f"data_cache/index_5m/{n}.csv", ROOT / f"data_cache/futvol_5m/{n}.csv")
            for n in INDICES}


@lru_cache(maxsize=4096)
def _charges(index: str, px_bucket: int) -> float:
    return round_trip_bps(float(px_bucket), INDICES[index], COST_2026, 0.0)


def charges(index: str, px: float) -> float:
    return _charges(index, int(round(px / 50.0)) * 50)


def nets(trades, mult=1.0):
    return [t.gross_bps - E.cost_bps(t, charges, mult) for t in trades]


# ---------------------------------------------------------------- Alpha 50

def alpha50_monthly() -> dict[str, float]:
    last: dict[str, float] = {}
    with open(ROOT / "data_cache/indices/NIFTYALPHA50.csv", newline="") as f:
        for r in csv.DictReader(f):
            last[r["date"][:7]] = float(r["close"])
    ms = sorted(last)
    return {m: last[m] / last[p] - 1 for p, m in zip(ms, ms[1:])}


# ---------------------------------------------------------------- grading

def window_trades(real, twin, a, b):
    k = [i for i, t in enumerate(real) if a <= t.d <= b]
    return [real[i] for i in k], [twin[i] for i in k]


def mid_date(sessions, a, b):
    ds = sorted({s.d for ss in sessions.values() for s in ss if a <= s.d <= b})
    return ds[len(ds) // 2]


def basic(trades, a, b):
    if not trades:
        return dict(n=0, gross=float("nan"), cost=float("nan"), net=float("nan"), pf=float("nan"),
                    sharpe=float("nan"), win=float("nan"))
    x = nets(trades)
    return dict(n=len(trades), gross=statistics.mean(t.gross_bps for t in trades),
                cost=statistics.mean(t.gross_bps - v for t, v in zip(trades, x)),
                net=statistics.mean(x), pf=E.pf(x), sharpe=E.sharpe_trades(x, a, b),
                win=sum(v > 0 for v in x) / len(x))


def placebo(trades, twins, seeds=SEEDS):
    xr, xt = nets(trades), nets(twins)
    means = []
    for s in range(seeds):
        rnd = random.Random(SEED0 + s)
        pick = [xr[i] if rnd.random() < 0.5 else xt[i] for i in range(len(trades))]
        means.append(statistics.mean(pick))
    means.sort()
    return means[int(0.95 * len(means)) - 1], statistics.mean(means)


def grade(trades, twins, sessions, a, b, a50, n_trials):
    """The regular bar R1-R7 on one window."""
    g = {}
    m = basic(trades, a, b)
    g["all"] = m
    g["R1"] = m["n"] > 0 and m["pf"] > 1.0 and m["sharpe"] > 0.5
    g["idx"] = {n: basic([t for t in trades if t.index == n], a, b) for n in INDICES}
    g["R2"] = all(v["n"] > 0 and v["pf"] > 1.0 for v in g["idx"].values())
    mid = mid_date(sessions, a, b)
    h1 = [t for t in trades if t.d < mid]
    h2 = [t for t in trades if t.d >= mid]
    g["halves"] = (mid, basic(h1, a, mid - timedelta(days=1)), basic(h2, mid, b))
    g["R3"] = all(h["n"] > 0 and h["pf"] > 1.0 for h in g["halves"][1:])
    x2 = nets(trades, 2.0)
    g["pf2"] = E.pf(x2) if x2 else float("nan")
    g["net2"] = statistics.mean(x2) if x2 else float("nan")
    g["R4"] = bool(x2) and g["pf2"] > 1.0
    # R5: Alpha 50 on the same months
    x = nets(trades)
    mr = E.monthly_returns(trades, x, a, b)
    months = [k for k in mr if k in a50]
    s_r = [mr[k] for k in months]
    a_r = [a50[k] for k in months]
    s_sh, a_sh = E.ann_sharpe_monthly(s_r), E.ann_sharpe_monthly(a_r)
    sd_s, sd_a = statistics.stdev(s_r), statistics.stdev(a_r)
    vm = [r * sd_a / sd_s for r in s_r] if sd_s > 0 else s_r
    g["a50"] = dict(months=len(months), s_sharpe=s_sh, a_sharpe=a_sh, s_cagr_1x=E.cagr(s_r),
                    s_cagr_volmatched=E.cagr(vm), a_cagr=E.cagr(a_r), lev=sd_a / sd_s if sd_s else float("nan"))
    g["R5"] = s_sh > a_sh and E.cagr(vm) > E.cagr(a_r)
    p95, pmean = placebo(trades, twins) if trades else (float("nan"), float("nan"))
    g["placebo"] = (p95, pmean)
    g["R6"] = bool(trades) and m["net"] > p95
    d = deflated_sharpe(s_r, n_trials)
    g["dsr"] = d
    g["R7"] = d["dsr"] == d["dsr"] and d["dsr"] > 0.95
    g["pass"] = all(g[f"R{i}"] for i in range(1, 8))
    # Rs 10 lakh view, one lot each, 2026 lot sizes (not graded)
    eq, peak, dd = 1_000_000.0, 1_000_000.0, 0.0
    for t, v in zip(trades, x):
        eq += v / 1e4 * t.entry * INDICES[t.index]
        peak = max(peak, eq)
        dd = max(dd, (peak - eq) / peak)
    yrs = ((b - a).days + 1) / 365.25
    g["rs10l"] = dict(end=eq, cagr=(eq / 1e6) ** (1 / yrs) - 1 if eq > 0 else float("nan"), maxdd=dd)
    return g


# ---------------------------------------------------------------- formatting

def f(x, p=2, sign=True):
    if x != x:
        return "n/a"
    if x == float("inf"):
        return "inf"
    return f"{x:+.{p}f}" if sign else f"{x:.{p}f}"


def ok(b):
    return "PASS" if b else "fail"


def grade_table(g, label, n_trials=N_TRIALS):
    m = g["all"]
    a5 = g["a50"]
    mid, h1, h2 = g["halves"]
    rows = [
        f"| R1 edge | PF {f(m['pf'], 2, False)}, Sharpe {f(m['sharpe'])} (n {m['n']}, net {f(m['net'])} bps/trade) | {ok(g['R1'])} |",
        "| R2 each index | " + "; ".join(f"{n} PF {f(v['pf'], 2, False)} (n {v['n']}, net {f(v['net'])})" for n, v in g["idx"].items()) + f" | {ok(g['R2'])} |",
        f"| R3 halves (split {mid}) | PF {f(h1['pf'], 2, False)} / {f(h2['pf'], 2, False)} | {ok(g['R3'])} |",
        f"| R4 2x costs | PF {f(g['pf2'], 2, False)}, net {f(g['net2'])} bps/trade | {ok(g['R4'])} |",
        f"| R5 beats Alpha 50 ({a5['months']} months) | Sharpe {f(a5['s_sharpe'])} vs {f(a5['a_sharpe'])}; vol-matched CAGR {f(100 * a5['s_cagr_volmatched'], 1)}% vs {f(100 * a5['a_cagr'], 1)}% (x{f(a5['lev'], 1, False)}) | {ok(g['R5'])} |",
        f"| R6 placebo | net {f(m['net'])} vs placebo 95th pct {f(g['placebo'][0])} (mean {f(g['placebo'][1])}) | {ok(g['R6'])} |",
        f"| R7 deflated Sharpe (N {n_trials}) | DSR {f(g['dsr']['dsr'], 3, False)} (monthly SR {f(g['dsr']['sr'], 3)}) | {ok(g['R7'])} |",
    ]
    r = g["rs10l"]
    return [f"**{label}: {'PASS' if g['pass'] else 'FAIL'}**", "", "| Test | Value | |", "|---|---|---|", *rows, "",
            f"Not graded: Rs 10 lakh, one lot each (2026 lot sizes): ends Rs {r['end'] / 1e5:.2f} lakh, "
            f"CAGR {f(100 * r['cagr'], 1)}%, max drawdown {100 * r['maxdd']:.1f}%. Unlevered (1x notional per index) "
            f"CAGR {f(100 * a5['s_cagr_1x'], 2)}% vs Alpha 50 {f(100 * a5['a_cagr'], 1)}%.", ""]


def breakdown(trades, key, title, order=None):
    g = defaultdict(list)
    for t, v in zip(trades, nets(trades)):
        g[key(t)].append((t.gross_bps, v))
    keys = order or sorted(g)
    out = [f"| {title} | n | gross bps | net bps | PF | win |", "|---|---|---|---|---|---|"]
    for k in keys:
        if k not in g:
            continue
        xs = g[k]
        n = [v for _, v in xs]
        out.append(f"| {k} | {len(xs)} | {f(statistics.mean(x for x, _ in xs))} | {f(statistics.mean(n))} | "
                   f"{f(E.pf(n), 2, False)} | {sum(v > 0 for v in n) / len(n):.0%} |")
    return out + [""]


def monthly_expiry(d: date) -> date:
    """Approximate monthly F&O expiry: last Thursday (last Tuesday from 2025-09), not holiday-shifted."""
    wd = 3 if d < date(2025, 9, 1) else 1
    nxt = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    x = nxt - timedelta(days=1)
    while x.weekday() != wd:
        x -= timedelta(days=1)
    return x


def terciles(vals):
    s = sorted(vals)
    return s[len(s) // 3], s[2 * len(s) // 3]


def diagnosis(trades, sessions):
    out = ["### Diagnosis of B0 (whole window, reported, no verdict)", ""]
    x = nets(trades)
    out += [f"- Gross {f(statistics.mean(t.gross_bps for t in trades))} bps/trade; costs "
            f"{f(statistics.mean(t.gross_bps - v for t, v in zip(trades, x)), 2, False)} bps/trade "
            f"(charges at 2026 rates plus slippage); net {f(statistics.mean(x))}.", ""]
    out += breakdown(trades, lambda t: t.reason, "Exit", ["stop", "vwap", "eod"])
    out += breakdown(trades, lambda t: E.hhmm(t.signal_min), "Signal bar close")
    out += breakdown(trades, lambda t: "long" if t.side > 0 else "short", "Side")
    out += breakdown(trades, lambda t: t.index, "Index")
    out += breakdown(trades, lambda t: t.d.year, "Year")
    out += breakdown(trades, lambda t: t.d.strftime("%a"), "Weekday", ["Mon", "Tue", "Wed", "Thu", "Fri"])
    exp = {}
    for ss in sessions.values():
        for s in ss:
            e = monthly_expiry(s.d)
            exp[s.d] = e
    # expiry day = last session on/before the nominal monthly expiry
    sd = sorted({s.d for ss in sessions.values() for s in ss})
    last_on_or_before = {}
    for d in sd:
        e = exp[d]
        if d <= e:
            last_on_or_before[e] = d
    exp_days = set(last_on_or_before.values())
    out += breakdown(trades, lambda t: "monthly expiry day" if t.d in exp_days else "other", "Day")
    sess = {(n, s.d): s for n, ss in sessions.items() for s in ss}
    gaps = {id(t): abs(sess[(t.index, t.d)].open - sess[(t.index, t.d)].prev_close) / t.atr for t in trades}
    g1, g2 = terciles(list(gaps.values()))
    out += breakdown(trades, lambda t: "small" if gaps[id(t)] < g1 else ("mid" if gaps[id(t)] < g2 else "large"),
                     f"Gap/ATR tercile ({g1:.2f}, {g2:.2f})", ["small", "mid", "large"])
    atrp = {id(t): t.atr / t.entry * 100 for t in trades}
    a1, a2 = terciles(list(atrp.values()))
    out += breakdown(trades, lambda t: "low" if atrp[id(t)] < a1 else ("mid" if atrp[id(t)] < a2 else "high"),
                     f"ATR % of price tercile ({a1:.2f}%, {a2:.2f}%)", ["low", "mid", "high"])
    st = [t for t in trades if t.reason == "stop"]
    later = sum(1 for t in st if t.later_1atr)
    held = [t for t in trades if t.reason != "stop" and t.mfe_atr > 0]
    give = [(t.mfe_atr - t.gross_bps / 1e4 * t.entry / t.atr) / t.mfe_atr for t in held]
    out += ["**Excursions (ATR units):**", "",
            f"- Mean MFE {statistics.mean(t.mfe_atr for t in trades):.2f}, mean MAE {statistics.mean(t.mae_atr for t in trades):.2f}.",
            f"- Stopped trades that later reached +1 ATR their way by 15:15: {later} of {len(st)} ({later / max(len(st), 1):.0%}). A high share means the stop is too tight.",
            f"- VWAP and EOD exits gave back a median {statistics.median(give):.0%} of their best move (mean MFE {statistics.mean(t.mfe_atr for t in held):.2f} ATR).",
            ""]
    return out


# ---------------------------------------------------------------- TradingView replication

def tv_load(p: Path):
    rows = list(csv.DictReader(open(p, encoding="utf-8-sig")))
    T = {}
    for r in rows:
        n = int(r["Trade number"])
        if r["Type"].startswith("Entry"):
            T.setdefault(n, {})["e"] = (r["Date and time"], 1 if "long" in r["Type"] else -1)
    return [v["e"] for v in T.values() if "e" in v]


def replication(sessions, tv_dir: Path):
    out = ["### Replication check (B0 at 30 minutes vs the TradingView trade lists; tests the engine)", "",
           "| Index | TV trades in window | ours | same day + side | same day + side + signal bar |", "|---|---|---|---|---|"]
    real, _ = E.run(sessions, B0, START, END)
    for n, fn in (("NIFTY", "nifty.csv"), ("BANKNIFTY", "bn.csv")):
        tv = tv_load(tv_dir / fn)
        tvk = {}
        for ts, side in tv:
            d = datetime.strptime(ts, "%Y-%m-%d %H:%M")
            if START <= d.date() <= END:
                tvk[d.date()] = (side, d.hour * 60 + d.minute - (9 * 60 + 15) + 30)
        ours = {t.d: (t.side, t.signal_min) for t in real if t.index == n}
        lo = min(tvk)
        ours_w = {d: v for d, v in ours.items() if d >= lo}
        both = [d for d in tvk if d in ours_w and ours_w[d][0] == tvk[d][0]]
        exact = [d for d in both if ours_w[d][1] == tvk[d][1]]
        out.append(f"| {n} | {len(tvk)} (from {lo}) | {len(ours_w)} | {len(both)} ({len(both) / len(tvk):.0%}) | {len(exact)} ({len(exact) / len(tvk):.0%}) |")
    return out + ["", "TradingView's entries are stamped with the signal bar's start (09:15 = the 09:15-09:45 bar). "
                  "TradingView's 31 NIFTY overnight holds re-enter differently, so some mismatch is expected there.", ""]


# ---------------------------------------------------------------- modes

def mode_check(sessions):
    print("Data check (no P&L)")
    for n, ss in sessions.items():
        yrs = Counter(s.d.year for s in ss)
        miss = Counter()
        for s in ss:
            miss[s.d.year] += s.vol_missing
        print(n, "sessions kept", len(ss), "first", ss[0].d, "last", ss[-1].d)
        print("  by year:", dict(sorted(yrs.items())))
        print("  5m bars without futures volume, by year:", dict(sorted(miss.items())))
        zero = Counter(s.d.year for s in ss if sum(b.v for b in s.bars5) == 0)
        print("  sessions with zero futures volume:", dict(sorted(zero.items())))
        g = sum(1 for s in ss if s.atr > 0 and abs(s.open - s.prev_close) > 0.6 * s.atr)
        print("  sessions skipped by the gap filter:", g)
    real, _ = E.run(sessions, B0, START, END)
    print("B0 signals:", len(real), "per index", Counter(t.index for t in real))
    print("  per signal bar close:", sorted(Counter(E.hhmm(t.signal_min) for t in real).items()))
    print("  per year:", sorted(Counter(t.d.year for t in real).items()))
    print("In-sample middle session:", mid_date(sessions, START, IS_END), "; whole window middle:", mid_date(sessions, START, END))


def mode_worked(sessions):
    rnd = random.Random(SEED0)
    for n, ss in sessions.items():
        days = [s for s in ss if s.d >= date(2020, 1, 1)]
        picked, tries = [], 0
        while len(picked) < 5 and tries < 500:
            s = rnd.choice(days)
            tries += 1
            r = E.run_session(s, B0, n)
            want = ["stop", "vwap", "eod", None, None][len(picked)]
            if (r is None and want is None and s.atr > 0) or (r and r[0].reason == want):
                picked.append((s, r))
        for s, r in picked:
            bars = E.aggregate(s.bars5, 30)
            vw = E.vwaps(bars)
            up, lo = s.open + 0.4 * s.atr, s.open - 0.4 * s.atr
            print(f"\n{n} {s.d}: open {s.open} prev close {s.prev_close} ATR {s.atr:.2f} gap {abs(s.open - s.prev_close) / s.atr:.2f} ATR; bands {lo:.2f} / {up:.2f}")
            for b, v in zip(bars, vw):
                if b.end <= E.EOD_MIN:
                    print(f"   {E.hhmm(b.start)}-{E.hhmm(b.end)} o {b.o:.2f} h {b.h:.2f} l {b.l:.2f} c {b.c:.2f} vwap {v:.2f} vol {b.v:.0f}")
            print("   15:15 price", E.price_at(s.bars5, E.EOD_MIN))
            if r:
                t = r[0]
                print(f"   -> {'LONG' if t.side > 0 else 'SHORT'} signal {E.hhmm(t.signal_min)} entry {t.entry} stop {t.entry - t.side * 0.25 * t.atr:.2f} "
                      f"exit {t.exit} at {E.hhmm(t.exit_min)} ({t.reason}) gross {t.gross_bps:+.1f} bps")
            else:
                print("   -> no trade")


def grid():
    out = []
    for k in (0.4, 0.6, 0.8):
        for stop, vx in ((0.25, True), (0.5, True), (0.25, False), (0.5, False)):
            for last in (330, 210):
                for trend in (False, True):
                    for tf in (5, 15, 30):
                        out.append(E.Config(k=k, stop=stop, vwap_exit=vx, last_cp=last, trend=trend, tf=tf))
    return out


def mode_full(sessions, tv_dir: Path, out_path: Path):
    a50 = alpha50_monthly()
    first = min(s.d for ss in sessions.values() for s in ss if s.atr > 0)
    L = ["# ATR-30m-VWAP-v2, NIFTY and BANKNIFTY futures: results (2026-12-06)", "",
         "Rules, bar and grid: `docs/ATR_30M_VWAP_PREREG_2026-12-06.md` (revision 3, committed bbcd158 before this run). "
         "Code: `research/atr_vwap/engine.py`, `run.py`. Index 5-minute bars from Fyers; VWAP weighted by the continuous "
         "front-month future's 5-minute volume (Fyers, fetched 2026-12-06). P&L in bps of the index at entry; "
         "costs at 2026 rates on every trade plus slippage (1 bp in, 1 bp out, 2 bps on stops). "
         f"Window {first} .. {END}.", ""]
    # Stage A
    real, twin = E.run(sessions, B0, START, END)
    gA = grade(real, twin, sessions, first, END, a50, 112)
    L += ["## Stage A: the rule as written (B0, 30-minute bars), whole window", ""]
    L += grade_table(gA, "Stage A, B0", 112)
    L += diagnosis(real, sessions)
    L += replication(sessions, tv_dir)
    # Stage B round B1
    L += ["## Round B1: 144 configurations, picked on in-sample (to 2023-12-31) only", ""]
    rows, cand = [], []
    for cfg in grid():
        r, tw = E.run(sessions, cfg, first, IS_END)
        m = basic(r, first, IS_END)
        x2 = nets(r, 2.0)
        idx_ok = all(basic([t for t in r if t.index == n], first, IS_END)["pf"] > 1.0 for n in INDICES)
        mid = mid_date(sessions, first, IS_END)
        h_ok = all(basic(h, first, IS_END)["pf"] > 1.0 for h in ([t for t in r if t.d < mid], [t for t in r if t.d >= mid]))
        r14 = m["n"] >= MIN_IS_TRADES and m["pf"] > 1.0 and m["sharpe"] > 0.5 and idx_ok and h_ok and E.pf(x2) > 1.0
        rows.append((cfg, m, E.pf(x2) if x2 else float("nan"), idx_ok, h_ok, r14))
        if r14:
            cand.append((m["sharpe"], cfg))
    rows.sort(key=lambda z: -(z[1]["sharpe"] if z[1]["sharpe"] == z[1]["sharpe"] else -99))
    L += [f"{len(cand)} of {len(rows)} configurations pass R1-R4 in-sample with at least {MIN_IS_TRADES} trades.", "",
          "| Config (k / exits / last checkpoint / trend / bars) | n | gross | net | PF | Sharpe | PF 2x | each index PF>1 | halves PF>1 |",
          "|---|---|---|---|---|---|---|---|---|"]
    for cfg, m, p2, io, ho, _ in rows:
        L.append(f"| {cfg.label()} | {m['n']} | {f(m['gross'])} | {f(m['net'])} | {f(m['pf'], 2, False)} | {f(m['sharpe'])} | "
                 f"{f(p2, 2, False)} | {'yes' if io else 'no'} | {'yes' if ho else 'no'} |")
    L += ["", "Exits: a = 0.25 ATR stop + VWAP exit; b = 0.5 ATR stop + VWAP exit; c = 0.25 ATR stop only; d = 0.5 ATR stop only.", ""]
    pick = max(cand, key=lambda z: z[0])[1] if cand else None
    best = rows[0][0]
    result = {"A": gA, "pick": None}
    if pick:
        r, tw = E.run(sessions, pick, first, IS_END)
        gB = grade(r, tw, sessions, first, IS_END, a50, N_TRIALS)
        L += [f"### Pick: {pick.label()}", ""] + grade_table(gB, f"Round B1 pick, in-sample {first} .. {IS_END}")
        rs, tws = E.run(sessions, pick, SEEN_START, END)
        ms = basic(rs, SEEN_START, END)
        seen_ok = ms["n"] > 0 and ms["pf"] > 1.0 and ms["sharpe"] > 0.5
        L += [f"**Seen period {SEEN_START} .. {END} (pick only):** n {ms['n']}, net {f(ms['net'])} bps/trade, "
              f"PF {f(ms['pf'], 2, False)}, Sharpe {f(ms['sharpe'])}: {'PASS' if seen_ok else 'fail'} (bar PF > 1.0 and Sharpe > 0.5).", ""]
        L += breakdown(rs, lambda t: t.d.year, "Seen period, year")
        result["pick"] = (pick, gB, ms, seen_ok)
    else:
        L += ["**No configuration passes R1-R4 in-sample: round B1 has no pick.** "
              f"The highest in-sample Sharpe is {best.label()} (reported, not graded).", ""]
        r, tw = E.run(sessions, best, first, IS_END)
        L += diagnosis(r, sessions)[2:]
    out_path.write_text("\n".join(L), encoding="utf-8")
    return result, real, rows


def mode_export(sessions):
    """Lab trade files: B0 (Stage A) and the round B1 pick over the whole window, net bps at 2026 costs."""
    pick = E.Config(k=0.8, stop=0.25, vwap_exit=True, last_cp=210, trend=False, tf=15)
    for fid, cfg in (("atr_vwap_b0", B0), ("atr_vwap_b1_pick", pick)):
        real, _ = E.run(sessions, cfg, START, END)
        x = nets(real)
        with open(ROOT / f"research/lab/trades/{fid}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["trade_id", "symbol", "side", "entry_time", "entry_price", "exit_time", "exit_price", "qty",
                        "gross", "cost", "net", "chart_symbol", "note"])
            for i, (t, v) in enumerate(zip(real, x), 1):
                w.writerow([i, f"{t.index} (index as futures proxy)", "long" if t.side > 0 else "short",
                            f"{t.d} {E.hhmm(t.signal_min)}", round(t.entry, 2), f"{t.d} {E.hhmm(t.exit_min)}",
                            round(t.exit, 2), "1 lot", round(t.gross_bps, 2), round(t.gross_bps - v, 2), round(v, 2),
                            t.index, f"{cfg.label()} · exit {t.reason} · ATR {t.atr:.1f}"])
        print(fid, len(real))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["check", "worked", "full", "export"])
    ap.add_argument("--tv", type=Path)
    ap.add_argument("--out", type=Path, default=ROOT / "docs/ATR_30M_VWAP_RESULTS_2026-12-06.md")
    a = ap.parse_args()
    sessions = load()
    if a.mode == "check":
        mode_check(sessions)
    elif a.mode == "worked":
        mode_worked(sessions)
    elif a.mode == "export":
        mode_export(sessions)
    else:
        mode_full(sessions, a.tv, a.out)


if __name__ == "__main__":
    main()
