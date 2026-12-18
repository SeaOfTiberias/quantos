"""Intraday funnel, step 1 data check (docs/INTRADAY_FUNNEL_PREREG_2026-12-18.md). NO P&L.

Replays the live watcher's rule (core/ops/intraday_watch.py, the same functions) on history:
  - the pool for each session D from the L1 store's daily bars to D-1, F&O members of D's month only;
  - each pool stock's 5-minute state machine on D (W.step, 8 calendar days of warm-up, as the live job fetches);
and reports sessions, F&O coverage by the M5 store, pool sizes, armed and triggered counts by year and side,
the Breeze request estimate for the real trades (listed strikes from D-1's F&O bhavcopy) and the lot-size
source. Writes data_cache/intraday_funnel/triggers.csv (the trigger list) and check.md.

    QUANTOS_L1_STORE=data_cache/l1_store_vm python -m research.intraday_funnel.check [--start 2019-03-01] [--end 2026-12-17]
"""
from __future__ import annotations

import argparse
import json
import os
import random
import time as _time
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from core.ops import intraday_watch as W

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data_cache" / "intraday_funnel"
FO_OLD = ROOT / "data_cache" / "fo_lists" / "fo_by_month.json"
FO_RAW = ROOT / "data_cache" / "nse_bhavcopy" / "raw"
WARM_DAYS = 8                     # calendar days of 5-minute history before D, as scripts/intraday_watch.py fetches


# ─── F&O membership ──────────────────────────────────────────────────────────

def fo_by_month() -> dict[str, set]:
    from core.fno import bhavcopy_futures as bf
    from core.fno import bhavcopy_options as bo
    out = {k: set(v["symbols"]) for k, v in json.loads(FO_OLD.read_text()).items()}
    first = {}
    for p in sorted(FO_RAW.glob("*.zip")):
        first.setdefault(p.stem[:6], p)
    for ym, p in first.items():
        key = f"{ym[:4]}-{ym[4:]}"
        if key in out:
            continue
        d = date(int(ym[:4]), int(ym[4:]), int(p.stem[6:]))
        out[key] = {r.symbol for r in bf.parse_csv(bo.read_zip_text(p.read_bytes()), d, None, kind="stock")}
    return out


_CHAIN = []
_CANON: dict = {}


def fo_for(fo: dict, d: date) -> set:
    """D's month's F&O list under today's symbols (renames joined through data_cache/nse_symbolchange.csv, so a stock
    the stores keep under its new name is found); a month after the local archive ends carries the last list forward."""
    k = f"{d:%Y-%m}"
    if k not in fo:
        prev = [m for m in fo if m < k]
        k = max(prev) if prev else None
    if k is None:
        return set()
    if k not in _CANON:
        if not _CHAIN:
            from core.techno_funda.symbols import SymbolChain
            _CHAIN.append(SymbolChain.load(ROOT / "data_cache" / "nse_symbolchange.csv"))
        on = date(int(k[:4]), int(k[5:]), 1)
        _CANON[k] = {_CHAIN[0].canonical(s, on) for s in fo[k]}
    return _CANON[k]


# ─── pool, vectorised (checked against W.pool_row) ───────────────────────────

def pool_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Per row t (the session D-1), the pool_row verdict for the session after it: side, vol_x, age, level.
    Same logic as W.pool_row on rows[:t+1]: the first break found among t, t-1, t-2 decides."""
    h, l, c, v = (df[k].to_numpy(float) for k in ("h", "l", "c", "vol"))
    n = len(df)
    hi20 = pd.Series(h).shift(1).rolling(W.BREAKOUT_N).max().to_numpy()
    lo20 = pd.Series(l).shift(1).rolling(W.BREAKOUT_N).min().to_numpy()
    av20 = pd.Series(v).shift(1).rolling(W.BREAKOUT_N).mean().to_numpy()
    sma50 = pd.Series(c).rolling(50).mean().to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        vx = np.where(av20 > 0, v / av20, np.nan)
    brk = np.zeros(n, dtype=int)                       # +1 long break, -1 short break, 0 none
    ok = (vx >= W.VOL_X)
    brk[(c > hi20) & ok] = 1
    brk[(c < lo20) & ok & ~((c > hi20) & ok)] = -1
    side = np.zeros(n, dtype=int)
    vxo = np.full(n, np.nan)
    age = np.full(n, -1)
    min_len = max(W.BREAKOUT_N, 50) + W.FRESH_DAYS
    for t in range(n):
        if t + 1 < min_len:
            continue
        for k in range(W.FRESH_DAYS):
            j = t - k
            if brk[j] == 0:
                continue
            lvl = hi20[j] if brk[j] == 1 else lo20[j]
            sg = brk[j]
            if sg * (c[t] - lvl) > 0 and sg * (c[t] - sma50[t]) > 0:
                side[t], vxo[t], age[t] = sg, vx[j], k
            break
    return pd.DataFrame(dict(date=df["date"].to_numpy(), side=side, vol_x=vxo, age=age))


# ─── main ────────────────────────────────────────────────────────────────────

def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2019-03-01")
    ap.add_argument("--end", default="2026-12-17")
    ap.add_argument("--limit-days", type=int, default=0, help="debug: only the first N sessions")
    a = ap.parse_args(argv)
    start, end = date.fromisoformat(a.start), date.fromisoformat(a.end)
    from core.market_map.l1_store import Store, default_root
    from core.market_map.m5_store import M5Store
    from core.reference import trading_days
    t0 = _time.time()
    st = Store(default_root())
    m5 = M5Store(st.root)
    fo = fo_by_month()
    sessions = [d for d in trading_days(start, end)]
    if a.limit_days:
        sessions = sessions[:a.limit_days]
    all_fo = set().union(*(fo_for(fo, d) for d in sessions))
    print(f"{len(sessions)} sessions, {len(all_fo)} F&O names over the window", flush=True)

    # daily bars + pool verdicts per symbol
    daily, pools = {}, defaultdict(list)          # pools[D] = [(age, -vx, sym, side)]
    have_daily = set(st.symbols())
    sample_checks = mism = 0
    rng = random.Random(20261218)
    for sym in sorted(all_fo & have_daily):
        a_df, _ = st.adjusted(sym)
        a_df = a_df[a_df["c"] == a_df["c"]].reset_index(drop=True)
        if len(a_df) < 60:
            continue
        daily[sym] = a_df
        pf = pool_frame(a_df)
        dates = pd.to_datetime(a_df["date"]).dt.date.to_numpy()
        for t in range(len(a_df) - 1):
            D = dates[t + 1]
            if D < start or D > end:
                continue
            if sample_checks < 400 and rng.random() < 0.01:           # vectorised == live pool_row
                rows = [dict(o=float(r.o), h=float(r.h), l=float(r.l), c=float(r.c), vol=float(r.vol))
                        for r in a_df.iloc[:t + 1].itertuples()]
                live = W.pool_row(sym, rows)
                vec = pf.side.iat[t]
                sample_checks += 1
                if (live is None) != (vec == 0) or (live and {"long": 1, "short": -1}[live["side"]] != vec):
                    mism += 1
            if pf.side.iat[t] != 0 and sym in fo_for(fo, D):
                pools[D].append((int(pf.age.iat[t]), -float(pf.vol_x.iat[t]), sym, "long" if pf.side.iat[t] == 1 else "short", t))
    print(f"pool frames built ({_time.time() - t0:.0f}s); vectorised vs pool_row: {mism} mismatches in {sample_checks} samples", flush=True)

    # 5-minute data per symbol: the full adjusted frame once (dates for coverage), Bar lists only for the days needed
    m5_frames: dict[str, pd.DataFrame] = {}

    def m5_frame(sym: str) -> pd.DataFrame:
        if sym not in m5_frames:
            df = m5.adjusted(sym, daily[sym], st.actions().get(sym, []))
            if df is None or not len(df):
                df = pd.DataFrame(columns=["dt", "o", "h", "l", "c", "vol"])
            else:
                hm = df["dt"].dt.hour * 100 + df["dt"].dt.minute
                df = df[hm <= 1525]
                df = df.assign(d=df["dt"].dt.date)
            m5_frames.clear()                                          # one symbol at a time
            m5_frames[sym] = df
        return m5_frames[sym]

    def m5_days(sym: str, keep: set) -> dict[date, list]:
        df = m5_frame(sym)
        if not len(df):
            return {}
        sub = df[df["d"].isin(keep)]
        by = defaultdict(list)
        for d, o, h, l, c, v, dt in zip(sub["d"], sub["o"], sub["h"], sub["l"], sub["c"], sub["vol"], sub["dt"]):
            by[d].append(W.Bar(dt.to_pydatetime(), float(o), float(h), float(l), float(c), float(v)))
        return dict(by)

    # coverage: F&O members with 5-minute bars, per year (every 20th session)
    cov = Counter(); cov_n = Counter()
    samp = sessions[::20]
    m5_dates = {}
    for sym in sorted(all_fo):
        if sym in daily:
            r = m5.read_raw(sym)                                       # dates only: no adjustment needed
            m5_dates[sym] = set(r["dt"].dt.date.unique()) if r is not None and len(r) else set()
    for d in samp:
        for sym in fo_for(fo, d):
            cov_n[d.year] += 1
            if d in m5_dates.get(sym, ()):
                cov[d.year] += 1
    print(f"coverage done ({_time.time() - t0:.0f}s)", flush=True)

    # replay the state machine on every pool stock-day, grouped by symbol for the cache
    by_sym = defaultdict(list)
    pool_sizes = {}
    for D in sessions:
        chosen = sorted(pools.get(D, []))[:W.POOL_MAX]
        pool_sizes[D] = len(chosen)
        for age, nvx, sym, side, t in chosen:
            by_sym[sym].append((D, side, age, -nvx, t))
    trig_rows, armed = [], Counter()
    no_bars = no_base = 0
    for i, (sym, items) in enumerate(sorted(by_sym.items())):
        all_d = sorted(m5_dates.get(sym, ()))
        keep = set()
        for D, *_ in items:
            prior_all = [d for d in all_d if d < D]
            keep.update(prior_all[-max(W.RVOL_DAYS, 8):])
            keep.add(D)
        days = m5_days(sym, keep)
        dl = sorted(days)
        a_df = daily[sym]
        for D, side, age, vx, t in items:
            today = days.get(D)
            if not today:
                no_bars += 1
                continue
            prior = [d for d in dl if d < D]
            base = W.rvol_baseline([days[d] for d in prior[-W.RVOL_DAYS:]])
            if not base:
                no_base += 1
                continue
            warm = [b for d in prior if d >= D - timedelta(days=WARM_DAYS) for b in days[d]]
            prev = a_df.iloc[t]
            rows = [dict(h=float(r.h), l=float(r.l), c=float(r.c)) for r in a_df.iloc[max(0, t - 39):t + 1].itertuples()]
            ctx = dict(side=side, **W.pivots(float(prev.h), float(prev.l), float(prev.c)), atr=W.wilder_atr(rows),
                       baseline=base, day=D.isoformat())
            s = W.new_state()
            evs = W.step(s, warm + today, ctx, datetime.combine(D, datetime.max.time()))
            if any(e["event"] == "armed" for e in evs):
                armed[(D.year, side)] += 1
            for e in evs:
                if e["event"] == "triggered":
                    trig_rows.append(dict(day=D.isoformat(), sym=sym, side=side, age=age, vol_x=round(vx, 2), bar=e["bar"],
                                          close=e["close"], vwap=e["vwap"], rvol=e["rvol"], rsi=e["rsi"], n=e["n"],
                                          atr=round(ctx["atr"], 2), raw_f=float(prev.raw_c) / float(prev.c)))
        if i % 50 == 0:
            print(f"  {i}/{len(by_sym)} symbols, {len(trig_rows)} triggers ({_time.time() - t0:.0f}s)", flush=True)

    OUT.mkdir(parents=True, exist_ok=True)
    tr = pd.DataFrame(trig_rows)
    tr.to_csv(OUT / "triggers.csv", index=False)

    # Breeze request estimate: listed strikes between entry and 1.5 ATR beyond, nearest monthly >= D+3 (D-1 bhavcopy)
    req = est_requests(tr) if len(tr) else dict(n=0)

    L = ["# Intraday funnel, step 1 data check (no P&L)", "",
         f"Window {start} .. {end}: {len(sessions)} sessions. Rule: core/ops/intraday_watch.py as deployed. "
         f"Run {datetime.now():%Y-%m-%d %H:%M}, {_time.time() - t0:.0f}s.", "",
         f"- Vectorised pool vs the live `pool_row`: **{mism} mismatches in {sample_checks} random samples**.",
         f"- Pool stock-days replayed: {sum(len(v) for v in by_sym.values())}; skipped for no 5-minute bars on D: {no_bars}; "
         f"no volume baseline: {no_base}.", "",
         "## F&O members with 5-minute bars (sampled every 20th session)", "", "| Year | Members sampled | With bars | % |", "|---|---|---|---|"]
    for y in sorted(cov_n):
        L.append(f"| {y} | {cov_n[y]} | {cov[y]} | {100 * cov[y] / cov_n[y]:.1f} |")
    ps = pd.Series(pool_sizes)
    L += ["", "## Pool size per session", "",
          f"mean {ps.mean():.1f}, median {ps.median():.0f}, sessions with 0: {(ps == 0).sum()}, at the cap of {W.POOL_MAX}: {(ps == W.POOL_MAX).sum()}", "",
          "## Armed stock-days and triggers by year and side", "", "| Year | Long armed | Long triggers | Short armed | Short triggers |", "|---|---|---|---|---|"]
    years = sorted({d.year for d in sessions})
    for y in years:
        lt = int(((tr.side == "long") & (tr.day.str[:4] == str(y))).sum()) if len(tr) else 0
        stt = int(((tr.side == "short") & (tr.day.str[:4] == str(y))).sum()) if len(tr) else 0
        L.append(f"| {y} | {armed[(y, 'long')]} | {lt} | {armed[(y, 'short')]} | {stt} |")
    if len(tr):
        L += ["", f"Total triggers: {len(tr)} (long {int((tr.side == 'long').sum())}, short {int((tr.side == 'short').sum())}); "
              f"second triggers of a day: {int((tr.n == 2).sum())}; distinct stocks: {tr.sym.nunique()}.",
              f"Discovery (to 2024-12-31): {int((tr.day <= '2024-12-31').sum())}; holdout (2025-01-01 on): {int((tr.day >= '2025-01-01').sum())} "
              "(counts only: no outcome looked at)."]
    L += ["", "## Breeze requests for the real trades", ""] + req.get("lines", [f"{req.get('n', 0)} requests"])
    (OUT / "check.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))
    return 0


def est_requests(tr: pd.DataFrame) -> dict:
    from core.fno import bhavcopy_futures as bf
    from core.fno import bhavcopy_options as bo
    zips = {p.stem: p for p in FO_RAW.glob("*.zip")}
    zdates = sorted(zips)
    uniq, missing_bhav, no_expiry, n_strikes, lots_new, lots_none, stale_bhav = set(), 0, 0, [], 0, 0, 0
    for day, g in tr.groupby("day"):
        d = date.fromisoformat(day)
        prev = [z for z in zdates if z < d.strftime("%Y%m%d")]
        if prev and (d - datetime.strptime(prev[-1], "%Y%m%d").date()).days > 5:
            stale_bhav += len(g)
        if not prev:
            missing_bhav += len(g)
            continue
        raw = zips[prev[-1]].read_bytes()
        text = bo.read_zip_text(raw)
        from research.intraday_funnel.worked import listed_name
        names = {s_: listed_name(s_, d, text) for s_ in set(g.sym)}
        rows = bo.parse_csv(text, d, set(names.values()))
        fut = {r.symbol: r for r in bf.parse_csv(text, d, set(names.values()), kind="stock")}
        for r in g.itertuples():
            sr = [x for x in rows if x.symbol == names[r.sym]]
            exps = sorted({x.expiry for x in sr if (x.expiry - d).days >= 3})
            monthly = [e for e in exps if not any(e2.month == e.month and e2.year == e.year and e2 > e for e2 in exps)]
            if not monthly:
                no_expiry += 1
                continue
            x = monthly[0]
            right = "CE" if r.side == "long" else "PE"
            sg = 1 if r.side == "long" else -1
            raw_px, raw_atr = r.close * r.raw_f, r.atr * r.raw_f        # strikes are in that day's unadjusted prices
            ks = sorted({k.strike for k in sr if k.expiry == x and k.opt == right and 0 <= sg * (k.strike - raw_px) <= 1.5 * raw_atr})
            n_strikes.append(len(ks))
            for k in ks:
                uniq.add((r.sym, day, x.isoformat(), k, right))
            f = fut.get(names[r.sym])
            if f is not None and getattr(f, "lot_size", None):
                lots_new += 1
            else:
                lots_none += 1
    n = len(uniq)
    lines = [f"- Unique (stock, day, expiry, strike, right) requests for the real trades: **{n}**, "
             f"mean {np.mean(n_strikes) if n_strikes else 0:.1f} strikes a trade (long leg + short-leg candidates within 1.5 ATR).",
             f"- At ~25 requests a minute: **{n / 25 / 60:.1f} hours**; the timing placebo adds the same days' other strikes "
             f"(estimated at most ~+50%: {n * 1.5 / 25 / 60:.1f} hours in all).",
             f"- Triggers with no D-1 bhavcopy: {missing_bhav}; whose latest local bhavcopy is > 5 days before D "
             f"(local archive ends {zdates[-1]}; refresh before step 3): {stale_bhav}; with no monthly expiry >= D+3: {no_expiry}.",
             f"- Lot size in the bhavcopy (new format, from 2024-07): {lots_new} triggers; not printed (old format): {lots_none}. "
             "The old-format years need another lot-size source before step 3 (the R cap is in rupees)."]
    return dict(n=n, lines=lines)


if __name__ == "__main__":
    raise SystemExit(main())
