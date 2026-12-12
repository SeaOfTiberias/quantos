"""ST-RSI round D (prereg docs/ST_RSI_ROUND_D_PREREG_2026-12-12.md, 421ff0b).

    python -m research.st_rsi.round_d requests   # Breeze request list (puts + BANKNIFTY re-entry/late calls not cached)
    python -m research.st_rsi.round_d full       # Part P (puts) + Part B (BANKNIFTY), gates, diagnostics

Reuses round C's index engine. Options: calls from data_cache/st_rsi_c/options.jsonl (round C), plus
data_cache/st_rsi_c/options_d.jsonl (this round; lines carry "right")."""
from __future__ import annotations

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

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from core.options.vrp.costs import entry_leg_cost  # noqa: E402
from research.st_rsi import round_c as C  # noqa: E402

N_TRIALS = 331
OPTS_D = C.CACHE / "options_d.jsonl"
REQS_D = C.CACHE / "requests_d.csv"
OUT_DOC = ROOT / "docs/ST_RSI_ROUND_D_RESULTS_2026-12-12.md"


@dataclass(frozen=True)
class Cfg:
    side: str              # "CE" long calls / "PE" long puts
    filt: str              # "none" / "range" (close beyond D-1 high for calls, D-1 low for puts)
    stop: bool
    reentry: bool = False
    first: time = time(9, 15)   # earliest signal bar start (09:15 -> close 09:18; 09:57 -> close 10:00)

    def label(self):
        return (f"{'puts' if self.side == 'PE' else 'calls'}/{self.filt}/{'stop' if self.stop else 'q0'}"
                f"/{'re-entry' if self.reentry else 'one'}/{'from 10:00' if self.first > time(9, 15) else 'from 09:18'}")


P0 = Cfg("PE", "none", False)
P1 = Cfg("PE", "range", True)
PART_B = [Cfg("CE", f, True, r, t) for r in (False, True) for t in (time(9, 15), time(9, 57)) for f in ("none", "range")]


def signal_ok(ix: C.Index, d, i, cfg: Cfg):
    if cfg.side == "CE":
        ok = ix.st[i] == -1 and ix.rsi[i] > 70
        return ok and (cfg.filt != "range" or ix.c[i] > ix.dd.at[d, "high_prev"])
    ok = ix.st[i] == 1 and ix.rsi[i] < 30
    return ok and (cfg.filt != "range" or ix.c[i] < ix.low_prev[d])


def exit_(ix: C.Index, d, i, cfg: Cfg):
    sgn = 1 if cfg.side == "CE" else -1
    atr = ix.dd.at[d, "atr_prev"]
    stop = ix.c[i] - sgn * 0.25 * atr
    for k in ix.rows[d]:
        if k <= i:
            continue
        if cfg.stop and ((sgn > 0 and ix.l[k] <= stop) or (sgn < 0 and ix.h[k] >= stop)):
            px = min(ix.o[k], stop) if sgn > 0 else max(ix.o[k], stop)
            return k, "stop", px
        if (sgn > 0 and ix.st[k] == 1) or (sgn < 0 and ix.st[k] == -1):
            return k, "st", ix.c[k]
        if ix.t[k] == C.SQUARE_OFF:
            return k, "eod", ix.c[k]
    k = ix.rows[d][-1]
    return k, "eod", ix.c[k]


def entries(ix: C.Index, d, cfg: Cfg):
    """[(signal row, exit row, reason, index exit)] for the session (1, or up to 2 with re-entry)."""
    out, after = [], -1
    for i in ix.rows[d]:
        if i <= after or not (cfg.first <= ix.t[i] <= C.SIG_LAST):
            continue
        if signal_ok(ix, d, i, cfg):
            k, why, px = exit_(ix, d, i, cfg)
            out.append((i, k, why, px))
            if not cfg.reentry or len(out) == 2:
                break
            after = k
    return out


def prep(idx):
    for ix in idx.values():
        ix.low_prev = ix.dd["low"].shift(1).to_dict()


def all_trades_idx(ix, cfg):
    return [(d, *e) for d in ix.kept for e in entries(ix, d, cfg)]


def mode_requests():
    fo, idx = C.setup()
    prep(idx)
    have = set()
    with open(C.OPTS, encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            have.add((r["index"], r["day"], r["expiry"], r["req_strike"], "CE"))
    reqs = set()
    plan = [(n, P0) for n in C.INDICES] + [(n, P1) for n in C.INDICES] + [("BANKNIFTY", c) for c in PART_B]
    counts = []
    for n, cfg in plan:
        ix = idx[n]
        ts = all_trades_idx(ix, cfg)
        counts.append(f"{n} {cfg.label()}: {len(ts)} trades")
        for d, i, k, why, px in ts:
            key = (n, d.isoformat(), ix.cur_exp[d].isoformat(), ix.strike(i), cfg.side)
            if key not in have:
                reqs.add(key)
    with open(REQS_D, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["index", "day", "expiry", "strike", "right"])
        for r in sorted(reqs):
            w.writerow(r)
    print("\n".join(counts))
    print(f"new requests: {len(reqs)} ({Counter(r[4] for r in reqs)}) -> {REQS_D}")


# ---------------------------------------------------------------- pricing + grading

def load_all_opts():
    out = {}
    for path, default in ((C.OPTS, "CE"), (OPTS_D, None)):
        if not path.exists():
            continue
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                out[(r["index"], r["day"], r["expiry"], r["req_strike"], r.get("right") or default)] = (r["strike"], {b[0]: b for b in r["bars"]})
    return out


@dataclass
class T:
    index: str
    d: date
    n_in_day: int
    entry_t: str
    exit_t: str
    reason: str
    idx_in: float
    idx_out: float
    sgn: int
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
    def net(self):
        return self.net_pts / self.idx_in * 1e4


def price_all(ix, cfg, opts, miss):
    out = []
    for d in ix.kept:
        for j, (i, k, why, px) in enumerate(entries(ix, d, cfg)):
            x = ix.cur_exp[d]
            key = (ix.name, d.isoformat(), x.isoformat(), ix.strike(i), cfg.side)
            if key not in opts:
                miss["not fetched"] += 1; continue
            strike, bars = opts[key]
            if not bars:
                miss["no option data"] += 1; continue
            t_in = ix.close_dt(i)
            t_out = ix.ts[k] + timedelta(minutes=1) if why == "stop" else ix.close_dt(k)
            p0, m0 = C.opt_open(bars, t_in)
            p1, m1 = C.opt_open(bars, t_out)
            if p0 is None or p1 is None:
                miss["minute missing"] += 1; continue
            h = C.HALF[(ix.name, x == d)]
            b = entry_leg_cost(p0, C.COST_DATE)
            cost = b.total - b.stt + C.STAMP_BUY * p0 + entry_leg_cost(p1, C.COST_DATE).total
            cost += max(h * p0, C.SPREAD_FLOOR) + max(h * p1, C.SPREAD_FLOOR)
            out.append(T(ix.name, d, j + 1, m0, m1, why, ix.c[i], px, 1 if cfg.side == "CE" else -1, strike, x, p0, p1, cost, (x - d).days))
    return out


def placebo(ix, cfg, trades):
    """Index move signed for the side; random session of the same year, same clock time, same exit rule."""
    sgn = 1 if cfg.side == "CE" else -1
    at = {(ix.d[i], ix.t[i]): i for i in range(len(ix.d))}
    by_year = defaultdict(list)
    for d in ix.kept:
        by_year[d.year].append(d)
    cache = {}

    def move(d, i):
        if (d, i) not in cache:
            k, why, px = exit_(ix, d, i, cfg)
            cache[(d, i)] = sgn * (px / ix.c[i] - 1) * 1e4
        return cache[(d, i)]

    disc = [t for t in trades if t.d <= C.IS_END]
    real = statistics.mean(t.sgn * (t.idx_out / t.idx_in - 1) * 1e4 for t in disc)
    means = []
    for s in range(C.SEEDS):
        rnd = random.Random(C.SEED0 + 7 + s)
        xs = []
        for t in disc:
            d2 = rnd.choice(by_year[t.d.year])
            hh, mm = map(int, t.entry_t.split(":"))
            sig = (datetime(2000, 1, 1, hh, mm) - timedelta(minutes=3)).time()
            j = at.get((d2, sig))
            if j is not None:
                xs.append(move(d2, j))
        means.append(statistics.mean(xs))
    means.sort()
    return real, means[int(0.95 * C.SEEDS) - 1]


def gate(ix, cfg, trades):
    from scripts.measure_e4_book import deflated_sharpe
    a, b = C.summ(trades, C.START, C.IS_END), C.summ(trades, C.SEEN_START, C.END)
    dsr = deflated_sharpe(C.monthly(trades, C.START, C.IS_END), N_TRIALS)
    rm, p95 = placebo(ix, cfg, trades)
    g = dict(a=a, b=b, dsr=dsr, rm=rm, p95=p95)
    g["G1"], g["G2"], g["G3"] = a["pf"] > 1.15, a["sh"] > 0.60, rm > p95
    g["G4"] = b["n"] > 0 and b["net"] > 0
    g["G5"] = dsr["dsr"] == dsr["dsr"] and dsr["dsr"] > 0.50
    g["pass"] = all(g[f"G{i}"] for i in range(1, 6))
    return g


def diag(name, trades, key, title):
    g = defaultdict(list)
    for t in trades:
        g[key(t)].append(t.net)
    return [[name, title, k, len(v), C.f(statistics.mean(v)), C.f(C.pf(v), 2, False), f"{sum(v):+.0f}"] for k, v in sorted(g.items())]


def mode_full():
    fo, idx = C.setup()
    prep(idx)
    opts = load_all_opts()
    L = ["# ST-RSI round D: put mirror and BANKNIFTY re-entry: results (2026-12-12)", "",
         f"Pre-registered in `docs/ST_RSI_ROUND_D_PREREG_2026-12-12.md` (421ff0b) before any P&L. Window {C.START} .. {C.END}; "
         f"discovery to {C.IS_END}. Real Breeze 1-minute option prices; 2026 charges + p75 spreads. N = {N_TRIALS}. "
         "Net in bps of index per option. Produced by `python -m research.st_rsi.round_d full`; the verdict is hand-written after the tables.", ""]
    shown, miss = {}, defaultdict(Counter)
    # Part P
    rows = []
    for cfg in (P0, P1):
        for n in C.INDICES:
            ts = price_all(idx[n], cfg, opts, miss[n])
            g = gate(idx[n], cfg, ts)
            shown[(n, cfg)] = ts
            rows.append(C.gate_rows(n, cfg.label(), g))
    L += ["## Part P: buying puts (mirror, untuned)", ""] + C.table(rows, C.GATE_HEAD)
    # Part B
    grid, best = [], None
    res_b = {}
    for cfg in PART_B:
        ts = price_all(idx["BANKNIFTY"], cfg, opts, miss["BANKNIFTY-B"])
        res_b[cfg] = ts
        a, b = C.summ(ts, C.START, C.IS_END), C.summ(ts, C.SEEN_START, C.END)
        q = a["n"] >= 60 and a["pf"] > 1.15 and a["sh"] > 0.60
        grid.append([cfg.label(), a["n"], C.f(a["net"]), C.f(a["pf"], 2, False), C.f(a["sh"]), b["n"], C.f(b["net"]), C.f(b["pf"], 2, False), "yes" if q else ""])
        if q and (best is None or a["sh"] > best[1]):
            best = (cfg, a["sh"])
    L += ["## Part B: BANKNIFTY grid (calls, all days, Q0 exit + 0.25 ATR stop)", ""]
    L += C.table(grid, ["Config", "Disc. n", "Disc. net", "Disc. PF", "Disc. Sharpe", "2024-26 n", "2024-26 net", "2024-26 PF", "Qualifies"])
    if best:
        cfg = best[0]
        g = gate(idx["BANKNIFTY"], cfg, res_b[cfg])
        shown[("BANKNIFTY", cfg)] = res_b[cfg]
        L += ["Part B pick (tuned):", ""] + C.table([C.gate_rows("BANKNIFTY", cfg.label(), g)], C.GATE_HEAD)
        firsts = [t.net for t in res_b[cfg] if t.n_in_day == 1]
        seconds = [t.net for t in res_b[cfg] if t.n_in_day == 2]
        if seconds:
            L += [f"First trades: n {len(firsts)}, net {statistics.mean(firsts):+.2f}, PF {C.pf(firsts):.2f}; "
                  f"second trades: n {len(seconds)}, net {statistics.mean(seconds):+.2f}, PF {C.pf(seconds):.2f}.", ""]
    else:
        L += ["Part B: no configuration qualified for the pick.", ""]
    L += [f"Missing option data: {dict((k, dict(v)) for k, v in miss.items())}.", ""]
    # diagnostics
    L += ["## Diagnostics (net bps of index per option)", ""]
    for title, key in (("year", lambda t: t.d.year), ("exit reason", lambda t: t.reason),
                       ("DTE", lambda t: "0 DTE" if t.dte == 0 else ("1-2 DTE" if t.dte <= 2 else "3+ DTE")),
                       ("entry hour", lambda t: t.entry_t[:2] + ":xx")):
        rows = []
        for (n, cfg), ts in shown.items():
            rows += diag(f"{n} {cfg.label()}", ts, key, title)
        L += [f"### By {title}", ""] + C.table(rows, ["Cell", "", title, "n", "Net/trade", "PF", "Sum"])
    rows = []
    for (n, cfg), ts in shown.items():
        xs = sorted((t.net for t in ts), reverse=True)
        rs = sum(t.net_pts for t in ts) * C.LOT_2026[n]
        rows.append([f"{n} {cfg.label()}", len(xs), f"{sum(xs):+.0f}", f"{sum(xs[:10]):+.0f}", f"{sum(xs) - sum(xs[:10]):+.0f}",
                     f"{100 * sum(1 for x in xs if x > 0) / max(1, len(xs)):.0f}%", f"Rs {rs:,.0f}"])
    L += ["### Concentration and rupees at 1 lot (2026 lot sizes)", ""] + C.table(rows, ["Cell", "n", "Sum", "Top 10", "Without top 10", "Win rate", "Rupees, full window"])
    OUT_DOC.write_text("\n".join(L) + "\n", encoding="utf-8")
    lab = ROOT / "research/lab/trades"
    for name, keys in (("st_rsi_d_puts", [k for k in shown if k[1].side == "PE"]), ("st_rsi_d_bn", [k for k in shown if k[1].side == "CE"])):
        if not keys:
            continue
        with open(lab / f"{name}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["trade_id", "symbol", "side", "entry_time", "entry_price", "exit_time", "exit_price", "qty", "gross", "cost", "net", "chart_symbol", "note"])
            j = 0
            for key in keys:
                n, cfg = key
                for t in shown[key]:
                    j += 1
                    w.writerow([j, f"{n} {t.expiry:%d%b%y} {t.k} {cfg.side}", "long", f"{t.d} {t.entry_t}", t.p0, f"{t.d} {t.exit_t}", t.p1, "1 lot",
                                round((t.p1 - t.p0) / t.idx_in * 1e4, 2), round(t.cost / t.idx_in * 1e4, 2), round(t.net, 2), n, f"{cfg.label()} · exit {t.reason} · DTE {t.dte}"])
    print("\n".join(L))


if __name__ == "__main__":
    {"requests": mode_requests, "full": mode_full}[sys.argv[1]]()
