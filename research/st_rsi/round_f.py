"""ST-RSI round F (prereg docs/ST_RSI_ROUND_F_PREREG_2026-12-13.md, 6dc3b12 + amendment 1 06008a0).

    python -m research.st_rsi.round_f check    # signals per index/year/version + Breeze request list (no P&L)
    python -m research.st_rsi.round_f full     # 8 cells graded, diagnostics, Lab trades

The user's Quantman setup: 3m candles; entry = close > Supertrend(10,2) AND RSI(14) > 70 AND close > D-1
Traditional R1 AND close > BB(20,2) upper; exit = close < Supertrend or 15:15; current-week ATM.
Legs: buy CE (as configured) or sell PE (amendment 1). Versions: A one trade a day, B up to 3 (Re-Execute on).
Reuses round C's index engine (3m bars, Supertrend, RSI, expiries, fills, spreads)."""
from __future__ import annotations

import csv
import json
import statistics
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from core.options.vrp.costs import entry_leg_cost, stt_sell_rate  # noqa: E402
from research.st_rsi import engine as E  # noqa: E402
from research.st_rsi import round_c as C  # noqa: E402
from research.st_rsi import round_d as D  # noqa: E402

N_TRIALS = 347
OPTS_F = C.CACHE / "options_f.jsonl"
REQS_F = C.CACHE / "requests_f.csv"
OUT_DOC = ROOT / "docs/ST_RSI_ROUND_F_RESULTS_2026-12-13.md"
MARGIN_PCT = 0.12                      # assumed short-option margin, share of index notional per lot (reported only)
MAX_B = 3


@dataclass(frozen=True)
class Cfg:
    leg: str            # "long_ce" / "short_pe"
    version: str        # "A" one a day / "B" up to 3

    @property
    def right(self):
        return "CE" if self.leg == "long_ce" else "PE"

    def label(self):
        return f"{'buy CE' if self.leg == 'long_ce' else 'sell PE'} / {self.version}"


CELLS = [Cfg(l, v) for l in ("long_ce", "short_pe") for v in ("A", "B")]


def prep(idx):
    """Adds BB(20,2) upper on the 3m closes and D-1 Traditional R1 to round C's Index objects."""
    for ix in idx.values():
        ix.bbu2 = E.bb_upper(ix.c, 20, 2.0)
        dd = ix.dd
        p = (dd["high"] + dd["low"] + dd["close"]) / 3
        ix.r1_prev = (2 * p - dd["low"]).shift(1).to_dict()


def signal_ok(ix, d, i) -> bool:
    r1 = ix.r1_prev.get(d)
    return (ix.st[i] == -1 and ix.rsi[i] > 70 and r1 is not None and not pd.isna(r1) and ix.c[i] > r1
            and not pd.isna(ix.bbu2[i]) and ix.c[i] > ix.bbu2[i])


def entries(ix, d, version: str):
    """[(signal row, exit row, reason, index exit)]: A = first signal only; B = up to 3, each after the last exit bar."""
    out, after = [], -1
    for i in ix.rows[d]:
        if i <= after or not (C.SIG_FIRST <= ix.t[i] <= C.SIG_LAST):
            continue
        if signal_ok(ix, d, i):
            k, why, px = ix.exit(d, i, False)
            out.append((i, k, why, px))
            if version == "A" or len(out) == MAX_B:
                break
            after = k
    return out


# ---------------------------------------------------------------- data check + requests

def mode_check():
    fo, idx = C.setup()
    prep(idx)
    have = set(D.load_all_opts())
    for path in (OPTS_F,):
        if path.exists():
            with open(path, encoding="utf-8") as fh:
                for line in fh:
                    r = json.loads(line)
                    have.add((r["index"], r["day"], r["expiry"], r["req_strike"], r["right"]))
    L = [f"ST-RSI round F data check. Window {C.START} .. {C.END}. Index only, no P&L.", ""]
    reqs = set()
    for n, ix in idx.items():
        for v in ("A", "B"):
            es = [(d, e) for d in ix.kept for e in entries(ix, d, v)]
            cy = Counter(d.year for d, _ in es)
            days = len({d for d, _ in es})
            L.append(f"{n} version {v}: {len(es)} trades on {days} days | " + ", ".join(f"{y} {cy[y]}" for y in sorted(cy)))
            if v == "A":
                hr = Counter(ix.close_dt(e[0]).strftime("%H") for _, e in es)
                L.append("   A signal close hour: " + ", ".join(f"{h} {hr[h]}" for h in sorted(hr)))
                rc = Counter(e[2] for _, e in es)
                L.append(f"   A exit reasons: {dict(rc)}; expiry-day trades {sum(1 for d, _ in es if ix.is_exp[d])}")
                hp = sum(1 for d, e in es if ix.c[e[0]] > ix.dd.at[d, 'high_prev'])
                L.append(f"   A signals also above D-1 high (round C filter): {hp}/{len(es)}")
            else:
                nd = Counter(Counter(d for d, _ in es).values())
                L.append(f"   B trades per active day: {dict(sorted(nd.items()))}")
            for d, e in es:
                for right in ("CE", "PE"):
                    key = (n, d.isoformat(), ix.cur_exp[d].isoformat(), ix.strike(e[0]), right)
                    if key not in have:
                        reqs.add(key)
        L.append("")
    with open(REQS_F, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["index", "day", "expiry", "strike", "right"])
        for r in sorted(reqs):
            w.writerow(r)
    L.append(f"Breeze requests not cached: {len(reqs)} ({dict(Counter(r[4] for r in reqs))}) -> {REQS_F.relative_to(ROOT)}")
    Path(__file__).with_name("round_f_check_2026-12-13.txt").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


# ---------------------------------------------------------------- pricing + grading

def load_opts():
    out = D.load_all_opts()
    if OPTS_F.exists():
        with open(OPTS_F, encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                out[(r["index"], r["day"], r["expiry"], r["req_strike"], r["right"])] = (r["strike"], {b[0]: b for b in r["bars"]})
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
    sgn: int            # +1: every cell is long the index
    k: int
    expiry: date
    p0: float           # option price at entry (paid for CE, received for PE)
    p1: float
    cost: float         # points per option, charges + spread
    dte: int
    short: bool
    charges_then: float = 0.0
    spread: float = 0.0

    @property
    def gross_pts(self):
        return (self.p0 - self.p1) if self.short else (self.p1 - self.p0)

    @property
    def net_pts(self):
        return self.gross_pts - self.cost

    @property
    def net(self):
        return self.net_pts / self.idx_in * 1e4


def leg_costs(p_open, p_close, short: bool, when: date):
    """Charges in points per option: the sale pays STT; the purchase pays stamp, not STT."""
    sell_px, buy_px = (p_open, p_close) if short else (p_close, p_open)
    s = entry_leg_cost(sell_px, when)
    b = entry_leg_cost(buy_px, when)
    return s.total + (b.total - b.stt) + C.STAMP_BUY * buy_px


def price_all(ix, cfg: Cfg, opts, miss):
    out = []
    short = cfg.leg == "short_pe"
    for d in ix.kept:
        for j, (i, k, why, px) in enumerate(entries(ix, d, cfg.version)):
            x = ix.cur_exp[d]
            key = (ix.name, d.isoformat(), x.isoformat(), ix.strike(i), cfg.right)
            if key not in opts:
                miss["not fetched"] += 1; continue
            strike, bars = opts[key]
            if not bars:
                miss["no option data"] += 1; continue
            p0, m0 = C.opt_open(bars, ix.close_dt(i))
            p1, m1 = C.opt_open(bars, ix.close_dt(k))
            if p0 is None or p1 is None:
                miss["minute missing"] += 1; continue
            h = C.HALF[(ix.name, x == d)]
            spread = max(h * p0, C.SPREAD_FLOOR) + max(h * p1, C.SPREAD_FLOOR)
            cost = leg_costs(p0, p1, short, C.COST_DATE) + spread
            out.append(T(ix.name, d, j + 1, m0, m1, why, ix.c[i], px, 1, strike, x, p0, p1, cost, (x - d).days, short,
                         leg_costs(p0, p1, short, d), spread))
    return out


def margin_rs(t: T) -> float:
    return MARGIN_PCT * t.idx_in * C.LOT_2026[t.index]


def mode_full():
    fo, idx = C.setup()
    prep(idx)
    opts = load_opts()
    miss = defaultdict(Counter)
    res, gates = {}, {}
    for n in C.INDICES:
        ix = idx[n]
        for cfg in CELLS:
            ts = price_all(ix, cfg, opts, miss[n])
            res[(n, cfg)] = ts
            dcfg = D.Cfg("CE", "none", False)          # placebo: index move signed long, Q0 exit (no stop)
            D.N_TRIALS = N_TRIALS
            gates[(n, cfg)] = D.gate(ix, dcfg, ts)
    L = ["# ST-RSI round F: the user's Quantman setup (four conditions), buy CE and sell PE: results (2026-12-13)", "",
         f"Pre-registered in `docs/ST_RSI_ROUND_F_PREREG_2026-12-13.md` (6dc3b12, amendment 1 06008a0) before any P&L. "
         f"Window {C.START} .. {C.END}; discovery to {C.IS_END}. Real Breeze 1-minute option prices; 2026 charges + p75 spreads. "
         f"N = {N_TRIALS}. Net in bps of index per option. Produced by `python -m research.st_rsi.round_f full`; "
         "the verdict is hand-written after the tables.", "",
         "## Gates (confirmation round, no tuning)", ""]
    L += C.table([C.gate_rows(n, cfg.label(), gates[(n, cfg)]) for n in C.INDICES for cfg in CELLS], C.GATE_HEAD)
    L += [f"Missing option data: {dict((k, dict(v)) for k, v in miss.items())}.", ""]
    # Quantman reconciliation
    rows = []
    for (n, cfg), ts in res.items():
        lot = C.LOT_2026[n]
        win = [t for t in ts if date(2019, 4, 1) <= t.d <= date(2026, 6, 30)]
        g = sum(t.gross_pts for t in win) * lot
        then = sum(t.gross_pts - t.charges_then for t in win) * lot
        net = sum(t.net_pts for t in win) * lot
        rows.append([n, cfg.label(), len(win), f"Rs {g:,.0f}", f"Rs {then:,.0f}", f"Rs {net:,.0f}"])
    L += ["## Quantman reconciliation, 2019-04 .. 2026-06, Rs at 1 lot (2026 lot sizes; Quantman showed Rs 3,14,954)", ""]
    L += C.table(rows, ["Index", "Cell", "Trades", "No costs, no spread", "Charges then, no spread", "Verdict costs (2026 + spread)"])
    # diagnostics
    L += ["## Diagnostics (net bps of index per option)", ""]
    for title, key in (("year", lambda t: t.d.year), ("exit reason", lambda t: t.reason),
                       ("DTE", lambda t: "0 DTE" if t.dte == 0 else ("1-2 DTE" if t.dte <= 2 else "3+ DTE")),
                       ("entry hour", lambda t: t.entry_t[:2] + ":xx")):
        rows = []
        for (n, cfg), ts in res.items():
            rows += D.diag(f"{n} {cfg.label()}", ts, key, title)
        L += [f"### By {title}", ""] + C.table(rows, ["Cell", "", title, "n", "Net/trade", "PF", "Sum"])
    rows = []
    for (n, cfg), ts in res.items():
        if cfg.version != "B":
            continue
        for j in (1, 2, 3):
            xs = [t.net for t in ts if t.n_in_day == j]
            if xs:
                rows.append([n, cfg.label(), j, len(xs), C.f(statistics.mean(xs)), C.f(C.pf(xs), 2, False)])
    L += ["### Version B by trade of the day", ""] + C.table(rows, ["Index", "Cell", "Trade #", "n", "Net/trade", "PF"])
    rows = []
    for (n, cfg), ts in res.items():
        xs = sorted((t.net for t in ts), reverse=True)
        lot = C.LOT_2026[n]
        rs = sum(t.net_pts for t in ts) * lot
        seen = [t for t in ts if t.d >= C.SEEN_START]
        rs_seen = sum(t.net_pts for t in seen) * lot
        rows.append([f"{n} {cfg.label()}", len(xs), f"{sum(xs):+.0f}", f"{sum(xs[:10]):+.0f}", f"{sum(xs) - sum(xs[:10]):+.0f}",
                     f"{100 * sum(1 for x in xs if x > 0) / max(1, len(xs)):.0f}%", f"Rs {rs:,.0f}", f"Rs {rs_seen:,.0f}"])
    L += ["### Concentration and rupees at 1 lot", ""] + C.table(rows, ["Cell", "n", "Sum", "Top 10", "Without top 10", "Win rate", "Rupees, full window", "Rupees, 2024-26"])
    rows = []
    for (n, cfg), ts in res.items():
        if cfg.leg != "short_pe" or not ts:
            continue
        lot = C.LOT_2026[n]
        worst = min(ts, key=lambda t: t.net_pts)
        for lab, a, b in (("2019-23", C.START, C.IS_END), ("2024-26", C.SEEN_START, C.END)):
            sub = [t for t in ts if a <= t.d <= b]
            if not sub:
                continue
            rom = statistics.mean(t.net_pts * lot / margin_rs(t) for t in sub) * 100
            rows.append([n, cfg.label(), lab, len(sub), f"{rom:+.3f}%", f"Rs {statistics.mean(margin_rs(t) for t in sub):,.0f}"])
        rows.append([n, cfg.label(), "worst trade", worst.d, f"Rs {worst.net_pts * lot:,.0f}", f"{-worst.net_pts / worst.p0:.1f}x premium"])
    L += [f"### Short put: return on assumed margin ({MARGIN_PCT:.0%} of notional per lot; not a broker quote)", ""]
    L += C.table(rows, ["Index", "Cell", "Period", "n", "Net per trade on margin", "Avg margin"])
    a_days = {n: {t.d for t in res[(n, Cfg('long_ce', 'A'))]} for n in C.INDICES}
    for n in C.INDICES:
        ix = idx[n]
        tot = len(a_days[n])
        both = sum(1 for t in res[(n, Cfg('long_ce', 'A'))] if t.idx_in > ix.dd.at[t.d, "high_prev"])
        L.append(f"- {n}: version A signals also above the D-1 high (round C pick filter): {both}/{tot}.")
    L.append("")
    OUT_DOC.write_text("\n".join(L) + "\n", encoding="utf-8")
    lab = ROOT / "research/lab/trades"
    for name, leg in (("st_rsi_f_ce", "long_ce"), ("st_rsi_f_pe", "short_pe")):
        with open(lab / f"{name}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["trade_id", "symbol", "side", "entry_time", "entry_price", "exit_time", "exit_price", "qty", "gross", "cost", "net", "chart_symbol", "note"])
            j = 0
            for (n, cfg), ts in res.items():
                if cfg.leg != leg:
                    continue
                for t in ts:
                    j += 1
                    w.writerow([j, f"{n} {t.expiry:%d%b%y} {t.k} {cfg.right}", "short" if t.short else "long", f"{t.d} {t.entry_t}", t.p0,
                                f"{t.d} {t.exit_t}", t.p1, "1 lot", round(t.gross_pts / t.idx_in * 1e4, 2), round(t.cost / t.idx_in * 1e4, 2),
                                round(t.net, 2), n, f"{cfg.label()} · trade {t.n_in_day} of day · exit {t.reason} · DTE {t.dte}"])
    print("\n".join(L))


if __name__ == "__main__":
    {"check": mode_check, "full": mode_full}[sys.argv[1]]()
