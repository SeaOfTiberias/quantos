#!/usr/bin/env python3
"""
Darvas entries, managed on 15-minute bars, arm A (exits) and arm B (exits + pyramiding)
(pre-registration docs/DARVAS_INTRADAY_EXITS_PREREG_2026-12-01.md, signed off 2026-12-01).
Rules: core/darvas/intraday_exits.py.

    python scripts/measure_darvas_intraday_exits.py --build    # per-stock work, cached (slow, 4 processes)
    python scripts/measure_darvas_intraday_exits.py --check    # counts only, no P&L
    python scripts/measure_darvas_intraday_exits.py --worked   # 5 trades in full, no averages
    python scripts/measure_darvas_intraday_exits.py            # the single full run (placebo included)

Daily bars: the frozen L1 snapshot; 5-minute bars: the VM's m5 store copied 2026-12-01.
`analyse_symbol` runs with an exact pandas-free weekly roll-up (`weekly_fast`, checked call for call).
"""
from __future__ import annotations

import argparse
import math
import pickle
import random
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import core.darvas.weekly_discovery as wd  # noqa: E402
from core.darvas import intraday_exits as ix  # noqa: E402

SNAP = Path.home() / ".quantos" / "l1_snap_20261113"
M5ROOT = Path.home() / ".quantos" / "m5_vm_20261201"
CACHE = Path.home() / ".quantos" / "research_darvas_intraday"
START, END = date(2018, 2, 1), date(2026, 10, 31)
HALF = date(2022, 1, 1)
LOOKBACK = 756
ATR_MULT, ATR_N = 2.0, 14
BUCKET_B = (35.0, 50.0)
INTEGRITY = 0.01
N_PLACEBO, SEED = 200, 20261202
N_TRIALS, T_PASS, DSR_PASS = 43, 2.5, 0.95
MIN_MONTH = 3
TAX = 0.20


# ---------------------------------------------------------------- per stock (worker)

_member = None


def _init():
    global _member
    from scripts.measure_base_entry import universe_lookup
    wd._to_weekly = ix.weekly_fast
    _member = universe_lookup()


def daily_list(df):
    from core.brokers.base import OHLCV
    return [OHLCV(datetime(x.year, x.month, x.day, tzinfo=timezone.utc), float(o), float(h), float(l), float(c), int(v))
            for x, o, h, l, c, v in zip(df["date"], df["o"], df["h"], df["l"], df["c"], df["vol"].fillna(0))]


def box_at(daily, i, cfg):
    """The confirmed box analyse_symbol would report on day i: (ceiling, floor) or None."""
    w = daily[max(0, i - LOOKBACK + 1): i + 1]
    if len(w) < 60:
        return None
    weekly = wd._to_weekly(w)
    if len(weekly) < cfg["ceil_bars"] + cfg["floor_bars"] + 2:
        return None
    st = wd._detect_box(weekly, {**wd.DEFAULT_CONFIG, **cfg})
    if st.box_ceiling is None:
        return None
    width = (st.box_ceiling - st.box_floor) / st.box_floor * 100
    if width > cfg["max_box_width"]:
        return None
    return round(st.box_ceiling, 2), round(st.box_floor, 2)


def find_entries(sym, daily):
    from scripts.backtest_darvas_box_width import WIDE_CFG
    out = []
    vols = [b.volume for b in daily]
    for i in range(60, len(daily) - 1):
        d = daily[i].timestamp.date()
        if d < START or d > END:
            continue
        if daily[i].close <= daily[i - 1].close:
            continue
        w = vols[max(0, i - 19): i + 1]
        sm = sum(w) / len(w)
        if sm <= 0 or vols[i] / sm < WIDE_CFG.get("vol_mult", 1.5):
            continue
        if not _member(sym, d):
            continue
        r = wd.analyse_symbol(sym, daily[max(0, i - LOOKBACK + 1): i + 1], WIDE_CFG)
        if r is None or r.status != "FRESH BREAKOUT":
            continue
        stop0 = r.box_ceiling - ATR_MULT * wd._atr(daily[: i + 1], ATR_N)
        out.append(dict(sym=sym, i=i, breakout=d, width=r.box_width_pct, ceiling=r.box_ceiling,
                        mm_target=r.mm_target, stop0=stop0))
    return out


def load_m5(sym, seg_df, acts):
    from core.market_map.m5_store import M5Store
    m = M5Store(M5ROOT).adjusted(sym, seg_df, acts)
    if m is None or m.empty:
        return {}
    rows = zip([x.to_pydatetime() for x in m["dt"]], m["o"], m["h"], m["l"], m["c"])
    return ix.to_15m(rows)


def sessions_from(daily, j0, bars15, boxes):
    out = []
    for j in range(j0, len(daily)):
        d = daily[j].timestamp.date()
        b = bars15.get(d)
        fb = not b
        if fb:
            x = daily[j]
            b = [(x.open, x.high, x.low, x.close)]
        out.append(ix.Session(d, b, boxes.get(j), fb))
    return out


def ok_open(daily, j, bars15):
    b = bars15.get(daily[j].timestamp.date())
    return bool(b) and abs(b[0][0] / daily[j].open - 1) <= INTEGRITY


def ref_daily(sym, daily, e):
    """Reference only: the old daily-bar ATR trail (scripts/backtest_darvas_atr_stop.py) with gap fills at the open."""
    import scripts.backtest_darvas_atr_stop as atr
    atr.analyse_symbol = lambda s, d, cfg=None: wd.analyse_symbol(s, d[-LOOKBACK:], cfg)
    j, px, why = atr._simulate_exit_atr(sym, daily, e["i"] + 1, e["stop0"], e["mm_target"], e["ceiling"])
    if why == "stop":
        px = min(px, daily[j].open)
    en = daily[e["i"] + 1].open
    return dict(exit=px, reason=why, net_pct=(px - en) / en - (en + px) * ix.COST_SIDE / en)


def work(sym):
    out_p = CACHE / f"{sym}.pkl"
    if out_p.exists():
        return sym, "cached"
    from core.market_map.l1_store import Store
    from core.market_map.structure import latest_segment
    from scripts.backtest_darvas_box_width import WIDE_CFG
    st = Store(SNAP)
    df, _ = st.adjusted(sym)
    res = dict(sym=sym, entries=[], trades=[], placebo={})
    if df is None or len(df) < 300:
        pickle.dump(res, open(out_p, "wb"))
        return sym, "short"
    seg = latest_segment(df)
    daily = daily_list(seg)
    ents = find_entries(sym, daily)
    res["entries"] = ents
    if not ents:
        pickle.dump(res, open(out_p, "wb"))
        return sym, "no entries"
    bars15 = load_m5(sym, seg, st.actions().get(sym, []))
    first = min(e["i"] for e in ents)
    m0 = daily[first + 1].timestamp.date().replace(day=1)
    j_lo = next(j for j in range(len(daily)) if daily[j].timestamp.date() >= m0 - timedelta(days=10))
    boxes = {j: box_at(daily, j, WIDE_CFG) for j in range(j_lo, len(daily))}
    allss = sessions_from(daily, j_lo, bars15, boxes)

    def ss_at(j):
        return allss[j - j_lo:]

    by_month = defaultdict(list)
    for j in range(max(j_lo, 1), len(daily)):
        dd = daily[j].timestamp.date()
        by_month[(dd.year, dd.month)].append(j)
    for e in ents:
        j = e["i"] + 1
        d = daily[j].timestamp.date()
        t = dict(sym=sym, breakout=e["breakout"], entry_d=d, width=e["width"], bucket_b=BUCKET_B[0] < e["width"] <= BUCKET_B[1],
                 entry=daily[j].open, stop0=e["stop0"], status="ok")
        if not bars15.get(d):
            t["status"] = "no intraday data"
        elif not ok_open(daily, j, bars15):
            t["status"] = "integrity drop"
        elif daily[j].open <= e["stop0"]:
            t["status"] = "opened at or below the stop"
        res["trades"].append(t)
        if t["status"] != "ok":
            continue
        ss = ss_at(j)
        t["A"] = ix.manage(ss, daily[j].open, e["stop0"], e["ceiling"], pyramid=False)
        t["B"] = ix.manage(ss, daily[j].open, e["stop0"], e["ceiling"], pyramid=True)
        t["ref"] = ref_daily(sym, daily, e) if t["bucket_b"] else None
        if not t["bucket_b"]:
            continue
        pct = (daily[j].open - e["stop0"]) / daily[j].open
        cands = [k for k in by_month[(d.year, d.month)] if ok_open(daily, k, bars15)]
        pl = []
        for s in range(N_PLACEBO):
            if not cands:
                pl.append(None)
                continue
            rng = random.Random(f"{SEED}-{s}-{sym}-{d.isoformat()}")
            k = rng.choice(cands)
            en = daily[k].open
            prev = boxes.get(k - 1)
            seen = prev[0] if prev else en
            ssk = ss_at(k)
            a = ix.manage(ssk, en, en * (1 - pct), seen, pyramid=False)
            b = ix.manage(ssk, en, en * (1 - pct), seen, pyramid=True)
            pl.append((a.net_r(), b.net_r()))
        res["placebo"][(sym, d)] = pl
    pickle.dump(res, open(out_p, "wb"))
    return sym, f"{len(ents)} entries"


# ---------------------------------------------------------------- build

def symbols():
    from core.market_map.l1_store import Store
    from scripts.measure_base_entry import universe_lookup
    m = universe_lookup()
    st = Store(SNAP)
    return [s for s in st.symbols() if m.names(s) & m.ever]


def build():
    from multiprocessing import Pool
    CACHE.mkdir(parents=True, exist_ok=True)
    syms = symbols()
    print(f"{len(syms)} symbols", file=sys.stderr, flush=True)
    with Pool(4, initializer=_init) as p:
        for n, (s, msg) in enumerate(p.imap_unordered(work, syms), 1):
            if n % 25 == 0 or n == len(syms):
                print(f"{n}/{len(syms)} {s}: {msg}", file=sys.stderr, flush=True)


def load_all():
    return [pickle.load(open(p, "rb")) for p in sorted(CACHE.glob("*.pkl"))]


# ---------------------------------------------------------------- statistics

def mean(xs):
    return statistics.mean(xs) if xs else float("nan")


def tstat(xs):
    if len(xs) < 3:
        return float("nan")
    sd = statistics.stdev(xs)
    return statistics.mean(xs) / (sd / math.sqrt(len(xs))) if sd else float("nan")


def monthly(pairs):
    by = defaultdict(list)
    for d, v in pairs:
        by[(d.year, d.month)].append(v)
    return [statistics.mean(v) for _, v in sorted(by.items()) if len(v) >= MIN_MONTH]


def after_tax(trades, arm):
    """Mean net % per trade after 20% STCG on each exit year's net gain (sum of per-trade %)."""
    by = defaultdict(float)
    for t in trades:
        by[t[arm].exit_d.year] += t[arm].net_pct()
    total = sum(v - TAX * v if v > 0 else v for v in by.values())
    return total / len(trades) if trades else float("nan")


# ---------------------------------------------------------------- reports

def check_report(res):
    tr = [t for r in res for t in r["trades"]]
    b = [t for t in tr if t["bucket_b"]]
    ok = [t for t in b if t["status"] == "ok"]
    out = ["# Darvas intraday exits: data check (counts only, no P&L)", "",
           f"Stocks scanned: {len(res)}; with any FRESH BREAKOUT in the universe {sum(1 for r in res if r['entries'])}",
           f"Breakouts 2018-02 .. 2026-10, all widths: {len(tr)}; Bucket B: {len(b)}",
           "Bucket B status: " + ", ".join(f"{k} {v}" for k, v in Counter(t['status'] for t in b).most_common()),
           "All widths status: " + ", ".join(f"{k} {v}" for k, v in Counter(t['status'] for t in tr).most_common()),
           "Bucket B tradable by entry year: " + ", ".join(f"{y} {n}" for y, n in sorted(Counter(t['entry_d'].year for t in ok).items())),
           f"Stocks without 5-minute data that had Bucket B breakouts: "
           f"{sorted({t['sym'] for t in b if t['status'] == 'no intraday data'})}"]
    for arm in ("A", "B"):
        x = [t[arm] for t in ok]
        out += ["", f"Arm {arm} (Bucket B, no P&L):",
                "- exits: " + ", ".join(f"{k} {v}" for k, v in Counter(y.reason for y in x).most_common()),
                f"- lock armed on {sum(1 for y in x if y.lock_d)} of {len(x)}",
                f"- held sessions: median {statistics.median([y.sessions for y in x]) if x else 0}, max {max([y.sessions for y in x] or [0])}",
                f"- daily-bar fallback sessions: {sum(y.fallback_sessions for y in x)} of {sum(y.sessions for y in x)}"]
        if arm == "B":
            out += [f"- adds taken {sum(len(y.units) - 1 for y in x)}, skipped by the 1R check {sum(y.adds_skipped for y in x)}; "
                    f"trades with 1 add {sum(1 for y in x if len(y.units) == 2)}, 2 adds {sum(1 for y in x if len(y.units) == 3)}"]
    pl = [p for r in res for v in r["placebo"].values() for p in v]
    out += ["", f"Placebo draws: {len(pl)} ({sum(1 for p in pl if p is None)} with no usable session in the month)"]
    return out


def worked(res):
    ok = [t for r in res for t in r["trades"] if t["bucket_b"] and t["status"] == "ok"]
    ok.sort(key=lambda t: (t["entry_d"], t["sym"]))
    picks, seen = [], set()
    wants = [("initial stop with a gap", lambda t: t["A"].reason == "initial stop" and t["A"].exit < t["stop0"] - 1e-9),
             ("lock exit", lambda t: t["A"].reason == "lock"),
             ("box trail exit", lambda t: t["A"].reason == "box trail"),
             ("two adds (arm B)", lambda t: len(t["B"].units) == 3),
             ("add skipped by the 1R check", lambda t: t["B"].adds_skipped > 0)]
    for label, f in wants:
        t = next((t for t in ok if f(t) and id(t) not in seen), None)
        if t:
            seen.add(id(t))
            picks.append((label, t))
    out = ["# Darvas intraday exits: worked trades (mechanics, no averages)", ""]
    for label, t in picks:
        out += [f"## {label}: {t['sym']} breakout {t['breakout']}, box width {t['width']:.1f}%",
                f"entry {t['entry']:.2f} on {t['entry_d']} (first 15-min open); initial stop {t['stop0']:.2f} "
                f"({(t['entry'] - t['stop0']) / t['entry']:.1%} below); 1R = {t['entry'] - t['stop0']:.2f}; "
                f"lock arms at a close >= {t['entry'] * ix.LOCK_TRIGGER:.2f}, stop then >= {t['entry'] * ix.LOCK_LEVEL:.2f}"]
        for arm in ("A", "B"):
            x = t[arm]
            units = "; ".join(f"{u:g} @ {f:.2f} on {d}" for u, f, d in x.units)
            out.append(f"- arm {arm}: units {units}; lock armed {x.lock_d or 'never'}; exit {x.exit:.2f} on {x.exit_d} "
                       f"({x.reason}); {x.sessions} sessions; gross {x.gross_r:+.2f}R, costs {x.cost_r:.2f}R, net {x.net_r():+.2f}R "
                       f"({x.net_pct():+.1%} of the starting position); adds skipped {x.adds_skipped}")
        if t.get("ref"):
            out.append(f"- reference (old daily ATR trail, gap fills): exit {t['ref']['exit']:.2f} ({t['ref']['reason']}), "
                       f"net {t['ref']['net_pct']:+.1%}")
        out.append("")
    return out


def full(res):
    ok = [t for r in res for t in r["trades"] if t["bucket_b"] and t["status"] == "ok"]
    allw = [t for r in res for t in r["trades"] if t["status"] == "ok"]
    plac = {k: v for r in res for k, v in r["placebo"].items()}
    out = ["# Darvas intraday exits: full run", "", f"Bucket B trades: {len(ok)}", ""]
    verdict = {}
    for ai, arm in enumerate(("A", "B")):
        nr = [(t["entry_d"], t[arm].net_r()) for t in ok]
        m = monthly(nr)
        real = mean([v for _, v in nr])
        h1 = mean([v for d, v in nr if d < HALF])
        h2 = mean([v for d, v in nr if d >= HALF])
        c2 = mean([t[arm].net_r(2.0) for t in ok])
        seeds = []
        for s in range(N_PLACEBO):
            vals = [plac[(t["sym"], t["entry_d"])][s] for t in ok]
            vals = [v[ai] for v in vals if v is not None]
            seeds.append(mean(vals))
        seeds.sort()
        p95 = seeds[int(0.95 * len(seeds)) - 1]
        from scripts.measure_e4_book import deflated_sharpe
        ds = deflated_sharpe(m, N_TRIALS)
        checks = {"1 mean net R > 0, t >= 2.5 (monthly)": real > 0 and tstat(m) >= T_PASS,
                  "2 both halves > 0": h1 > 0 and h2 > 0,
                  "3 > 0 at 2x costs": c2 > 0,
                  "4 above the random-entry placebo's 95th percentile": real > p95,
                  "5 deflated Sharpe > 0.95 (N = 43)": ds["dsr"] > DSR_PASS}
        verdict[arm] = all(checks.values())
        x = [t[arm] for t in ok]
        w = [y.net_r() for y in x if y.net_r() > 0]
        lo = [y.net_r() for y in x if y.net_r() <= 0]
        out += [f"## Arm {arm} ({'exits only' if arm == 'A' else 'exits + pyramiding'})", "",
                f"mean net R {real:+.3f} (t {tstat(m):.2f} on {len(m)} months); halves {h1:+.3f} / {h2:+.3f}; at 2x costs {c2:+.3f}",
                f"placebo (random entry, same exits, {N_PLACEBO} seeds): median {seeds[len(seeds) // 2]:+.3f}, 95th pct {p95:+.3f}",
                f"deflated Sharpe {ds['dsr']:.3f} (monthly SR {ds['sr']:.3f}, SR0 {ds['sr0']:.3f}, T {ds['T']})", ""]
        out += [f"- {k}: {'holds' if v else 'FAILS'}" for k, v in checks.items()]
        out += ["", f"**Arm {arm}: {'PASS' if verdict[arm] else 'FAIL'}**", "",
                f"Reported: mean net % per trade {mean([y.net_pct() for y in x]):+.2%} (after 20% STCG on yearly gains "
                f"{after_tax(ok, arm):+.2%}); win rate {len(w) / len(x):.0%}; mean win {mean(w):+.2f}R, mean loss {mean(lo):+.2f}R; "
                f"median sessions held {statistics.median([y.sessions for y in x])}",
                "Exits: " + ", ".join(f"{k} {v}" for k, v in Counter(y.reason for y in x).most_common()),
                "", "| Entry year | Trades | Net R | Net % | Win rate |", "|---|---|---|---|---|"]
        by = defaultdict(list)
        for t in ok:
            by[t["entry_d"].year].append(t[arm])
        for y, xs in sorted(by.items()):
            out.append(f"| {y} | {len(xs)} | {mean([z.net_r() for z in xs]):+.3f} | {mean([z.net_pct() for z in xs]):+.2%} | "
                       f"{sum(1 for z in xs if z.net_r() > 0) / len(xs):.0%} |")
        out.append("")
    out += ["## Reported, not scored", "",
            f"- Arm B minus arm A, same trades: {mean([t['B'].net_r() - t['A'].net_r() for t in ok]):+.3f} R per trade, "
            f"{mean([t['B'].net_pct() - t['A'].net_pct() for t in ok]):+.2%} per trade",
            f"- Old daily ATR trail on the same trades (gap fills, 0.15% a side): mean net {mean([t['ref']['net_pct'] for t in ok]):+.2%} per trade",
            f"- All box widths ({len(allw)} trades): arm A {mean([t['A'].net_r() for t in allw]):+.3f} R, "
            f"arm B {mean([t['B'].net_r() for t in allw]):+.3f} R",
            "", f"**VERDICT: arm A {'PASS' if verdict['A'] else 'FAIL'}, arm B {'PASS' if verdict['B'] else 'FAIL'}**"]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--worked", action="store_true")
    a = ap.parse_args(argv)
    if a.build:
        build()
        return 0
    res = load_all()
    out = check_report(res) if a.check else worked(res) if a.worked else full(res)
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
