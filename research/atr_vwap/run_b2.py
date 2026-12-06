"""ATR-30m-VWAP-v2 round B2 (lean): docs/ATR_30M_VWAP_PREREG_2026-12-06.md, revision 4.

    python -m research.atr_vwap.run_b2 worked     # option pricing worked cases
    python -m research.atr_vwap.run_b2 full       # appends the B2 section to the results doc
"""
from __future__ import annotations

import argparse
import bisect
import math
import random
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

from research.atr_vwap import engine as E
from research.atr_vwap import index_options as IO
from research.atr_vwap.run import ROOT, alpha50_monthly, f, load, mid_date

sys.path.insert(0, str(ROOT))
from scripts.measure_e4_book import deflated_sharpe  # noqa: E402
from scripts.measure_largecap_condor import b76_delta, b76_iv, b76_price  # noqa: E402
from core.options.vrp.costs import entry_leg_cost  # noqa: E402

COST_DATE = date(2026, 4, 1)
STAMP_BUY = 0.00003
HALF_SPREAD = {"NIFTY": 0.0030 / 2, "BANKNIFTY": 0.0032 / 2}   # p75 of recorded monthly spreads, half per side
SPREAD_FLOOR = 0.05
IV_CRUSH = 0.015
P1_COST, N_TRIALS = 3.5, 262
START, END = date(2019, 2, 12), date(2026, 11, 30)
IS_END, SEEN_START = date(2023, 12, 31), date(2024, 1, 1)
SEEDS, SEED0 = 200, 20261206
FROZEN = dict(tf=15, last_cp=210, gap=0.35, stop=0.25, vwap_exit=True)
GRID = [E.Config(k=k, trail_at=ta, **FROZEN) for k in (0.70, 0.85) for ta in (0.0, 0.60)]


# ---------------------------------------------------------------- options

class Pricer:
    def __init__(self, fo: dict, sessions: dict, iv_crush: float = IV_CRUSH):
        self.iv_crush = iv_crush
        self.fo = fo
        self.dates = sorted(fo)
        self.close = {(n, s.d): s.prev_close for n, ss in sessions.items() for s in ss}
        self.fallback = 0
        self.missing = Counter()

    def prev_day(self, index: str, d: date):
        i = bisect.bisect_left(self.dates, d) - 1
        while i >= 0:
            day = self.fo[self.dates[i]].get(index)
            if day and day.futs:
                return self.dates[i], day
            i -= 1
        return None, None

    @staticmethod
    def years(d_from: datetime, expiry: date) -> float:
        return max((datetime(expiry.year, expiry.month, expiry.day, 15, 30) - d_from).total_seconds(), 60.0) / (365.0 * 86400)

    def contract(self, t: E.Trade, mode: str):
        """(expiry, strike, right, iv, ratio, dp) for the trade, or None (counted in self.missing)."""
        dp, day = self.prev_day(t.index, t.d)
        if day is None:
            self.missing["no prior bhavcopy"] += 1
            return None
        months = sorted(x for x in IO.monthly_of(day.expiries) if (x - t.d).days >= 3 and x in day.strikes and x in day.futs)
        if not months:
            self.missing["no monthly expiry"] += 1
            return None
        x = months[0]
        prev_close = self.close.get((t.index, t.d))
        ratio = day.futs[x] / prev_close
        f0 = t.entry * ratio
        right = "CE" if t.side > 0 else "PE"
        ks = day.strikes[x]
        atm = min(ks, key=lambda k: abs(k - f0))
        if mode == "itm":
            i = ks.index(atm)
            j = i - 1 if right == "CE" else i + 1
            if not 0 <= j < len(ks):
                self.missing["no ITM strike"] += 1
                return None
            k = ks[j]
        else:
            k = atm
        fp = day.futs[x]
        tp = self.years(datetime(dp.year, dp.month, dp.day, 15, 30), x)
        iv = None
        st = day.opts.get((x, k, right))
        if st:
            iv = b76_iv(st, fp, k, tp, right)
        if iv is None:
            ka = min(ks, key=lambda z: abs(z - fp))
            sa = day.opts.get((x, ka, right))
            iv = b76_iv(sa, fp, ka, tp, right) if sa else None
            self.fallback += 1
            if iv is None:
                self.missing["no IV"] += 1
                return None
        return x, k, right, iv, ratio, dp

    def price(self, t: E.Trade, mode: str, tf: int):
        c = self.contract(t, mode)
        if c is None:
            return None
        x, k, right, iv, ratio, _ = c
        t0 = datetime(t.d.year, t.d.month, t.d.day, 9, 15) + timedelta(minutes=t.signal_min)
        exit_m = t.exit_min + (tf / 2 if t.reason in ("stop", "trail") else 0)   # intrabar stops: mid-bar
        t1 = datetime(t.d.year, t.d.month, t.d.day, 9, 15) + timedelta(minutes=exit_m)
        f0, f1 = t.entry * ratio, t.exit * ratio
        T0, T1 = self.years(t0, x), self.years(t1, x)
        p0 = b76_price(f0, k, T0, iv, right)
        p1 = b76_price(f1, k, T1, max(iv - self.iv_crush, 0.01), right)
        delta = abs(b76_delta(f0, k, T0, iv, right))
        b = entry_leg_cost(p0, COST_DATE)
        buy = b.total - b.stt + STAMP_BUY * p0
        sell = entry_leg_cost(p1, COST_DATE).total
        h = HALF_SPREAD[t.index]
        spread = max(h * p0, SPREAD_FLOOR) + max(h * p1, SPREAD_FLOOR)
        cost = buy + sell + spread
        unit = delta * t.entry / 1e4
        return dict(gross=(p1 - p0) / unit, cost=cost / unit, net=(p1 - p0 - cost) / unit, p0=p0, p1=p1,
                    k=k, right=right, iv=iv, delta=delta, expiry=x, dte=(x - t.d).days)


# ---------------------------------------------------------------- grading

def metrics(trades, net, a, b):
    xs = [net[id(t)] for t in trades if id(t) in net and a <= t.d <= b]
    ts = [t for t in trades if id(t) in net and a <= t.d <= b]
    if len(xs) < 2:
        return dict(n=len(xs), net=float("nan"), pf=float("nan"), sharpe=float("nan"), ts=ts, xs=xs)
    return dict(n=len(xs), net=statistics.mean(xs), pf=E.pf(xs), sharpe=E.sharpe_trades(xs, a, b), ts=ts, xs=xs)


def gate(trades, net, gross, twins, twin_net, sessions, a50, first):
    g = {}
    m = metrics(trades, net, first, IS_END)
    mr = E.monthly_returns(m["ts"], m["xs"], first, IS_END)
    d = deflated_sharpe(list(mr.values()), N_TRIALS)
    seen = metrics(trades, net, SEEN_START, END)
    y25 = metrics(trades, net, date(2025, 1, 1), date(2025, 12, 31))
    g.update(is_=m, dsr=d, seen=seen, y25=y25)
    g["G1"] = m["pf"] > 1.15
    g["G2"] = m["sharpe"] > 0.60
    g["G3"] = d["dsr"] == d["dsr"] and d["dsr"] > 0.50
    g["G4"] = seen["n"] > 0 and seen["net"] > 0
    g["G5"] = y25["n"] > 0 and y25["net"] > 0
    g["pass"] = all(g[f"G{i}"] for i in range(1, 6))
    # reported only (regular bar, in-sample)
    g["idx"] = {n: metrics([t for t in m["ts"] if t.index == n], net, first, IS_END) for n in ("NIFTY", "BANKNIFTY")}
    mid = mid_date(sessions, first, IS_END)
    g["halves"] = (mid, metrics(m["ts"], net, first, mid - timedelta(days=1)), metrics(m["ts"], net, mid, IS_END))
    g["gross"] = statistics.mean(gross[id(t)] for t in m["ts"])
    months = [k for k in mr if k in a50]
    s_r, a_r = [mr[k] for k in months], [a50[k] for k in months]
    g["a50"] = (E.ann_sharpe_monthly(s_r), E.ann_sharpe_monthly(a_r))
    if twins is not None:
        pairs = [(net[id(t)], twin_net.get(id(w))) for t, w in zip(trades, twins) if id(t) in net and first <= t.d <= IS_END]
        pairs = [(x, y) for x, y in pairs if y is not None]
        means = []
        for s in range(SEEDS):
            rnd = random.Random(SEED0 + s)
            means.append(statistics.mean(x if rnd.random() < 0.5 else y for x, y in pairs))
        means.sort()
        g["placebo"] = means[int(0.95 * SEEDS) - 1]
    return g


def ok(b):
    return "PASS" if b else "fail"


def gate_table(g, label):
    m, s, y = g["is_"], g["seen"], g["y25"]
    mid, h1, h2 = g["halves"]
    out = [f"**{label}: {'PASS' if g['pass'] else 'FAIL'}**", "", "| Gate | Value | |", "|---|---|---|",
           f"| G1 in-sample PF > 1.15 | {f(m['pf'], 2, False)} (n {m['n']}, net {f(m['net'])} bps/trade, gross {f(g['gross'])}) | {ok(g['G1'])} |",
           f"| G2 in-sample Sharpe > 0.60 | {f(m['sharpe'])} | {ok(g['G2'])} |",
           f"| G3 deflated Sharpe > 0.50 (N {N_TRIALS}) | {f(g['dsr']['dsr'], 3, False)} (monthly SR {f(g['dsr']['sr'], 3)}) | {ok(g['G3'])} |",
           f"| G4 2024-26 net > 0 | {f(s['net'])} bps/trade (n {s['n']}, PF {f(s['pf'], 2, False)}, Sharpe {f(s['sharpe'])}) | {ok(g['G4'])} |",
           f"| G5 2025 net > 0 | {f(y['net'])} bps/trade (n {y['n']}, PF {f(y['pf'], 2, False)}) | {ok(g['G5'])} |",
           "", "Reported, not gating (in-sample): "
           + "; ".join(f"{n} PF {f(v['pf'], 2, False)} (n {v['n']})" for n, v in g["idx"].items())
           + f"; halves (split {mid}) PF {f(h1['pf'], 2, False)} / {f(h2['pf'], 2, False)}"
           + f"; monthly Sharpe {f(g['a50'][0])} vs Alpha 50 {f(g['a50'][1])}"
           + (f"; time-matched placebo 95th pct {f(g['placebo'])} vs net {f(m['net'])}" if "placebo" in g else "")
           + ".", ""]
    return out


def by_year(trades, net, gross):
    g = defaultdict(list)
    for t in trades:
        if id(t) in net:
            g[t.d.year].append((gross[id(t)], net[id(t)]))
    out = ["| Year | n | gross | net | PF |", "|---|---|---|---|---|"]
    for y in sorted(g):
        xs = [v for _, v in g[y]]
        out.append(f"| {y} | {len(xs)} | {f(statistics.mean(a for a, _ in g[y]))} | {f(statistics.mean(xs))} | {f(E.pf(xs), 2, False)} |")
    return out + [""]


def by_key(trades, net, key, title):
    g = defaultdict(list)
    for t in trades:
        if id(t) in net:
            g[key(t)].append(net[id(t)])
    out = [f"| {title} | n | net | PF |", "|---|---|---|---|"]
    for k in sorted(g):
        out.append(f"| {k} | {len(g[k])} | {f(statistics.mean(g[k]))} | {f(E.pf(g[k]), 2, False)} |")
    return out + [""]


# ---------------------------------------------------------------- modes

def skip_set(fo):
    return {(n, d) for d, day in fo.items() for n, x in day.items() if d in x.expiries}


def mode_worked(sessions, fo):
    pr = Pricer(fo, sessions)
    skip = skip_set(fo)
    real, _ = E.run(sessions, GRID[0], START, END, skip)
    rnd = random.Random(SEED0)
    for t in rnd.sample(real, 6):
        for mode in ("itm", "atm"):
            c = pr.contract(t, mode)
            p = pr.price(t, mode, 15)
            if p is None:
                print(t.index, t.d, mode, "no price"); continue
            print(f"{t.index} {t.d} {'L' if t.side > 0 else 'S'} {mode}: entry {E.hhmm(t.signal_min)} idx {t.entry:.1f} -> {t.exit:.1f} at {E.hhmm(t.exit_min)} ({t.reason}); "
                  f"{p['right']} {p['k']:.0f} exp {p['expiry']} ({p['dte']}d) D-1 IV {100 * p['iv']:.1f}% delta {p['delta']:.2f}; "
                  f"prem {p['p0']:.1f} -> {p['p1']:.1f}; index gross {t.gross_bps:+.1f} bps, option gross {p['gross']:+.1f}, cost {p['cost']:.1f}, net {p['net']:+.1f} (bps of delta notional)")
    print("skip days:", Counter(n for n, _ in skip), "IV fallbacks so far", pr.fallback, dict(pr.missing))


def mode_full(sessions, fo, out_path: Path):
    a50 = alpha50_monthly()
    skip = skip_set(fo)
    first = START
    L = ["", "---", "", "## Round B2 (lean, revision 4): results", "",
         "Pre-registered in revision 4 (b092930) before this run. Window 2019-02-12 .. 2026-11-30 (the first day "
         "with a prior F&O bhavcopy). Frozen: 15-minute bars, last entry 12:45, gap <= 0.35 ATR, each index's "
         f"option expiry days skipped ({sum(1 for n, d in skip if n == 'NIFTY')} NIFTY and "
         f"{sum(1 for n, d in skip if n == 'BANKNIFTY')} BANKNIFTY days in the bhavcopy). N = {N_TRIALS}.", "",
         "### Part 1: 4 signal configurations at a flat 3.5 bps a round trip", "",
         "| Config | IS n | IS gross | IS net | IS PF | IS Sharpe | IS PF at 7 bps | 2024-26 net | 2025 net |",
         "|---|---|---|---|---|---|---|---|---|"]
    res = {}
    for cfg in GRID:
        real, twin = E.run(sessions, cfg, first, END, skip)
        net = {id(t): t.gross_bps - P1_COST for t in real}
        tnet = {id(w): w.gross_bps - P1_COST for w in twin}
        gross = {id(t): t.gross_bps for t in real}
        m = metrics(real, net, first, IS_END)
        m2 = metrics(real, {k: v - P1_COST for k, v in net.items()}, first, IS_END)
        s = metrics(real, net, SEEN_START, END)
        y = metrics(real, net, date(2025, 1, 1), date(2025, 12, 31))
        res[cfg] = (real, twin, net, tnet, gross, m)
        L.append(f"| {cfg.label()} | {m['n']} | {f(statistics.mean(gross[id(t)] for t in m['ts']))} | {f(m['net'])} | "
                 f"{f(m['pf'], 2, False)} | {f(m['sharpe'])} | {f(m2['pf'], 2, False)} | {f(s['net'])} (n {s['n']}) | {f(y['net'])} (n {y['n']}) |")
    win = max(GRID, key=lambda c: res[c][5]["sharpe"])
    real, twin, net, tnet, gross, _ = res[win]
    L += ["", f"Exit e = (a) + profit-lock trail (armed at +0.60 ATR, trailing 0.30 ATR). **Part 1 winner (highest in-sample Sharpe): {win.label()}.**", ""]
    g1 = gate(real, net, gross, twin, tnet, sessions, a50, first)
    L += gate_table(g1, "Part 1 winner at 3.5 bps (graded, reported)")
    L += by_year(real, net, gross)
    L += by_key(real, net, lambda t: t.reason, "Exit (Part 1 winner, all years)")
    # Part 2
    L += ["### Part 2: the winner through monthly options (Black-76 from D-1 settlement IV; exit at IV - 1.5 vol pts; 2026 charges + p75 spreads)", ""]
    pr = Pricer(fo, sessions)
    parts = {}
    for mode in ("itm", "atm"):
        onet, ogross, twnet, info = {}, {}, {}, {}
        for t, w in zip(real, twin):
            p = pr.price(t, mode, win.tf)
            if p:
                onet[id(t)], ogross[id(t)], info[id(t)] = p["net"], p["gross"], p
            q = pr.price(w, mode, win.tf)
            if q:
                twnet[id(w)] = q["net"]
        g = gate(real, onet, ogross, twin, twnet, sessions, a50, first)
        parts[mode] = (g, onet, ogross, info)
    L += ["| Mapping | IS n | IS gross | IS cost | IS net | IS PF | IS Sharpe | mean delta | mean DTE |", "|---|---|---|---|---|---|---|---|---|"]
    for mode, (g, onet, ogross, info) in parts.items():
        ts = g["is_"]["ts"]
        L.append(f"| {mode.upper()} | {g['is_']['n']} | {f(statistics.mean(ogross[id(t)] for t in ts))} | "
                 f"{f(statistics.mean(info[id(t)]['cost'] for t in ts), 2, False)} | {f(g['is_']['net'])} | {f(g['is_']['pf'], 2, False)} | "
                 f"{f(g['is_']['sharpe'])} | {statistics.mean(info[id(t)]['delta'] for t in ts):.2f} | {statistics.mean(info[id(t)]['dte'] for t in ts):.0f} |")
    pick = max(parts, key=lambda k: parts[k][0]["is_"]["sharpe"])
    g, onet, ogross, info = parts[pick]
    L += ["", f"Trades without an option price: {dict(pr.missing)}; IV from the D-1 ATM strike (fallback) {pr.fallback} times "
          "(counted across both mappings and the placebo twins).", "",
          f"**Part 2 pick (higher in-sample Sharpe): {pick.upper()}.**", ""]
    L += gate_table(g, f"Round B2 gate, Part 2 pick ({win.label()} via {pick.upper()} monthly option)")
    L += by_year(real, onet, ogross)
    L += by_key(real, onet, lambda t: t.index, "Index (all years)")
    L += ["**Sensitivity to the IV-crush penalty (reported, NOT graded; the verdict above uses the pre-registered -1.5 vol points):**", "",
          "| Mapping | IV penalty | IS net | IS PF | IS Sharpe | 2024-26 net | 2025 net |", "|---|---|---|---|---|---|---|"]
    for mode in ("itm", "atm"):
        for crush in (0.015, 0.005, 0.0):
            p2 = Pricer(fo, sessions, crush)
            nn = {}
            for t in real:
                q = p2.price(t, mode, win.tf)
                if q:
                    nn[id(t)] = q["net"]
            mi, ms, my = metrics(real, nn, first, IS_END), metrics(real, nn, SEEN_START, END), metrics(real, nn, date(2025, 1, 1), date(2025, 12, 31))
            L.append(f"| {mode.upper()} | -{100 * crush:.1f} vol pts | {f(mi['net'])} | {f(mi['pf'], 2, False)} | {f(mi['sharpe'])} | {f(ms['net'])} | {f(my['net'])} |")
    L.append("")
    out_path.write_text(out_path.read_text(encoding="utf-8").rstrip("\n") + "\n" + "\n".join(L) + "\n", encoding="utf-8")
    print("Part 1 winner", win.label(), "pass" if g1["pass"] else "fail", "; Part 2 pick", pick, "PASS" if g["pass"] else "FAIL")
    return win, pick, g1, g, real, onet, ogross, info


def mode_export(sessions, fo, win_k, win_trail, mode):
    import csv
    cfg = E.Config(k=win_k, trail_at=win_trail, **FROZEN)
    skip = skip_set(fo)
    real, _ = E.run(sessions, cfg, START, END, skip)
    pr = Pricer(fo, sessions)
    with open(ROOT / "research/lab/trades/atr_vwap_b2.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["trade_id", "symbol", "side", "entry_time", "entry_price", "exit_time", "exit_price", "qty",
                    "gross", "cost", "net", "chart_symbol", "note"])
        i = 0
        for t in real:
            p = pr.price(t, mode, cfg.tf)
            if not p:
                continue
            i += 1
            w.writerow([i, f"{t.index} {p['expiry']:%d%b%y} {p['k']:.0f} {p['right']} (modelled)", "long",
                        f"{t.d} {E.hhmm(t.signal_min)}", round(p["p0"], 2), f"{t.d} {E.hhmm(t.exit_min)}", round(p["p1"], 2),
                        "1 lot", round(p["gross"], 2), round(p["cost"], 2), round(p["net"], 2), t.index,
                        f"{cfg.label()} · {mode.upper()} · index {t.entry:.1f}->{t.exit:.1f} ({t.reason}) · delta {p['delta']:.2f}"])
    print("exported", i)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["worked", "full", "export"])
    ap.add_argument("--out", type=Path, default=ROOT / "docs/ATR_30M_VWAP_RESULTS_2026-12-06.md")
    ap.add_argument("--k", type=float)
    ap.add_argument("--trail", type=float, default=0.0)
    ap.add_argument("--map", default="itm")
    a = ap.parse_args()
    sessions = load()
    fo = IO.load()
    if a.mode == "worked":
        mode_worked(sessions, fo)
    elif a.mode == "full":
        mode_full(sessions, fo, a.out)
    else:
        mode_export(sessions, fo, a.k, a.trail, a.map)


if __name__ == "__main__":
    main()
