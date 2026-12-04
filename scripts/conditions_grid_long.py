#!/usr/bin/env python3
"""
Strategy x conditions grid on 2010-2026 daily data (TUNING round; rules committed d548c7a in
docs/CONDITIONS_GRID_LONG_2026-12-02.md before this code).

    python scripts/conditions_grid_long.py            # build trades (cached) + report
    python scripts/conditions_grid_long.py --rebuild  # ignore the trade cache
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.market_map.l1_store import Store  # noqa: E402

SNAP = Path.home() / ".quantos" / "l1_snap_20261113"
OUT = Path("research/conditions")
CACHE = Path.home() / ".quantos" / "research_tuning" / "conditions_grid_long_trades.pkl"
FO_OLD = Path("data_cache/fo_lists/fo_by_month.json")
FO_RAW = Path("data_cache/nse_bhavcopy/raw")
NIFTY_CSV = Path("data_cache/conditions/raw/yahoo__NSEI.csv")

TOP_N, MED_N = 500, 60
LONG_RT = 0.0045                                   # 0.25% charges + 0.10% slippage x 2
SHORT_RT = 2 * 0.0003 + 0.0005 + 2 * 0.0005        # round-3 futures constants + 0.05% slippage x 2
ATR_N, BO_ATR, VOL_MULT, VOL_LEN, MAX_W, STOP_ATR = 14, 0.1, 1.5, 20, 35.0, 2.0
MOM_TOP = 20
FAIL_W, FAIL_ATR, SHORT_T, STOP_PAD = 10, 0.5, 10, 0.1
DIP_R5, DIP_MAX, DIP_T, DIP_STOP = -0.05, 5, 10, 3.0
SEL_END, CHK_START = pd.Period("2018-12", "M"), pd.Period("2019-01", "M")
LABELS = {"trend": ("nifty_vs_sma10", 0.0), "high vol": ("rv3_z", 0.0), "FII buying": ("fii3", 0.0),
          "rates rising": ("in10y_chg3", 0.0), "geopolitics rising": ("gpr_ind_chg3", 0.0),
          "after a strong year": ("nifty_r12", 0.15)}
STRATS = ["S1 Darvas", "S2 Momentum", "S3 Failed-breakout short", "S4 Dip buy"]


# ------------------------------------------------------------------ data
class Stock:
    def __init__(self, sym: str, df: pd.DataFrame):
        self.sym = sym
        self.d = df["date"].values.astype("datetime64[D]")
        self.o, self.h, self.l, self.c = (df[k].to_numpy(float) for k in ("o", "h", "l", "c"))
        self.v = df["vol"].to_numpy(float)
        pc = np.concatenate([[self.c[0]], self.c[:-1]])
        tr = np.maximum(self.h - self.l, np.maximum(np.abs(self.h - pc), np.abs(self.l - pc)))
        tr[0] = self.h[0] - self.l[0]
        self.atr = pd.Series(tr).ewm(alpha=1 / ATR_N, adjust=False).mean().to_numpy()   # Wilder
        self.atr[:ATR_N] = np.nan
        c = pd.Series(self.c)
        self.sma200 = c.rolling(200).mean().to_numpy()
        self.sma5 = c.rolling(5).mean().to_numpy()
        self.r5 = (c / c.shift(5) - 1).to_numpy()
        self.vsma = pd.Series(self.v).rolling(VOL_LEN).mean().to_numpy()
        self.month = pd.PeriodIndex(pd.DatetimeIndex(self.d), freq="M")
        self.box = self._boxes()

    def _boxes(self):
        """(ceiling, floor) known before each day's open: `_detect_box` run over completed W-FRI weeks."""
        s = pd.DataFrame({"h": self.h, "l": self.l}, index=pd.DatetimeIndex(self.d))
        wk = s.resample("W-FRI").agg({"h": "max", "l": "min"}).dropna()
        ceil = np.full(len(wk), np.nan)
        flo = np.full(len(wk), np.nan)
        pc = pf = None
        cc = fc = 0
        bc = bf = np.nan
        H, L = wk["h"].to_numpy(), wk["l"].to_numpy()
        ceil[0], flo[0] = bc, bf
        for i in range(1, len(wk)):
            ph, pl = H[i - 1], L[i - 1]
            if pc is None:
                pc, cc = ph, 0
            elif ph <= pc:
                cc += 1
            else:
                pc, cc = ph, 0
            if pf is None:
                pf, fc = pl, 0
            elif pl >= pf:
                fc += 1
            else:
                pf, fc = pl, 0
            if cc >= 3 and fc >= 3:
                bc, bf = pc, pf
                cc = fc = 0
                pc, pf = H[i], L[i]
            ceil[i], flo[i] = bc, bf
        # day in week w (week ending Fri) sees state after the last COMPLETED week (index w-1)
        wk_end = wk.index.values.astype("datetime64[D]")
        w = np.searchsorted(wk_end, self.d, side="left")     # index of the week containing the day
        prev = w - 1
        bcd = np.where(prev >= 0, ceil[np.clip(prev, 0, None)], np.nan)
        bfd = np.where(prev >= 0, flo[np.clip(prev, 0, None)], np.nan)
        return bcd, bfd


def load_stocks(actions: dict | None = None):
    """actions: a full {sym: [action]} map to adjust with instead of the snapshot's actions.json."""
    st = Store(SNAP)
    etfs = st.etfs()
    stocks, vals, eq = {}, {}, {}
    for sym in st.symbols():
        if sym in etfs:
            continue
        df, _ = st.adjusted(sym, actions)
        if df is None or df.empty:
            continue
        df = df[df["date"] >= "2009-06-01"]
        vals[sym] = pd.Series(df["val"].to_numpy(float), index=pd.DatetimeIndex(df["date"]))
        eq[sym] = pd.Series((df["series"] == "EQ").to_numpy(), index=pd.DatetimeIndex(df["date"]))
        for seg, g in df.groupby("seg"):
            if len(g) >= 60:
                stocks[f"{sym}#{seg}"] = Stock(sym, g.reset_index(drop=True))
    return stocks, pd.DataFrame(vals), pd.DataFrame(eq)


def universes(V: pd.DataFrame, E: pd.DataFrame) -> dict:
    """{month M: set(sym)} ranked at the last session of M-1."""
    days = V.index
    me = pd.Series(days, index=days).groupby(days.to_period("M")).last()
    out = {}
    for m, d in me.items():
        k = days.get_loc(d)
        if k < MED_N:
            continue
        win = V.iloc[k - MED_N + 1:k + 1]
        ok = (win.notna().sum() >= MED_N) & E.iloc[k].fillna(False).astype(bool)
        med = win.loc[:, ok].median()
        out[m + 1] = set(med.sort_values(ascending=False).index[:TOP_N])
    return out


def fo_lists() -> dict:
    out = {pd.Period(k, "M"): set(v["symbols"]) for k, v in json.loads(FO_OLD.read_text()).items()}
    from core.fno import bhavcopy_futures as bf
    from core.fno import bhavcopy_options as bo
    first = {}
    for p in sorted(FO_RAW.glob("*.zip")):
        first.setdefault(p.stem[:6], p)
    for ym, p in first.items():
        d = date(int(ym[:4]), int(ym[4:]), int(p.stem[6:]))
        m = pd.Period(f"{ym[:4]}-{ym[4:]}", "M")
        if m not in out:
            out[m] = {r.symbol for r in bf.parse_csv(bo.read_zip_text(p.read_bytes()), d, None, kind="stock")}
    return out


class Nifty:
    def __init__(self):
        n = pd.read_csv(NIFTY_CSV, parse_dates=["date"]).set_index("date").sort_index()
        n = n[(n.c > 0) & (n.o > 0)]
        self.o, self.c = n["o"], n["c"]
        self.idx = n.index

    def px(self, d, kind: str) -> float:
        k = self.idx.searchsorted(pd.Timestamp(d), side="right") - 1      # last session on or before d
        return float((self.o if kind == "o" else self.c).iloc[max(k, 0)])

    def ret(self, d0, k0, d1, k1) -> float:
        return self.px(d1, k1) / self.px(d0, k0) - 1


def trade(strat, s: Stock, i_in, kin, px_in, i_out, kout, px_out, side, nifty: Nifty, why):
    raw = (px_out / px_in - 1) * side - (LONG_RT if side > 0 else SHORT_RT)
    nr = nifty.ret(s.d[i_in], kin, s.d[i_out], kout)
    return dict(strat=strat, sym=s.sym, entry=pd.Timestamp(s.d[i_in]), exit=pd.Timestamp(s.d[i_out]),
                raw=raw, hedged=raw - side * nr, why=why)


# ------------------------------------------------------------------ strategies
def darvas_signals(s: Stock):
    bc, bf = s.box
    out = []
    for t in range(1, len(s.c) - 1):
        c0, f0 = bc[t], bf[t]
        if np.isnan(c0) or np.isnan(s.atr[t]) or np.isnan(s.vsma[t]) or s.vsma[t] <= 0:
            continue
        if s.c[t] > c0 + BO_ATR * s.atr[t] and s.c[t - 1] <= c0 and s.v[t] >= VOL_MULT * s.vsma[t] \
                and (c0 - f0) / f0 * 100 <= MAX_W:
            out.append(t)
    return out


def s1_darvas(s: Stock, uni, nifty):
    bc, bf = s.box
    res, busy = [], -1
    for t in darvas_signals(s):
        if t <= busy or s.sym not in uni.get(s.month[t], ()):
            continue
        ceil, flo = bc[t], bf[t]
        stop, target, seen = ceil - STOP_ATR * s.atr[t], ceil + (ceil - flo), ceil
        e = t + 1
        px_in = s.o[e]
        out = None
        for j in range(e, len(s.c)):
            if j > e and not np.isnan(bc[j]) and bc[j] > seen:          # new higher box, known before j's open
                stop = max(stop, bc[j] - STOP_ATR * s.atr[j - 1])
                target, seen = bc[j] + (bc[j] - bf[j]), bc[j]
            if s.o[j] <= stop and j > e:
                out = (j, "o", s.o[j], "stop gap")
            elif s.o[j] >= target and j > e:
                out = (j, "o", s.o[j], "target gap")
            elif s.l[j] <= stop:
                out = (j, "c", min(stop, s.o[j]), "stop")
            elif s.h[j] >= target:
                out = (j, "c", max(target, s.o[j]), "target")
            if out:
                break
        if out is None:
            out = (len(s.c) - 1, "c", s.c[-1], "open at data end")
        j, k, px, why = out
        res.append(trade("S1 Darvas", s, e, "o", px_in, j, k, px, +1, nifty, why))
        busy = j
    return res


def s3_short(s: Stock, fo, nifty):
    bc = s.box[0]
    res, busy = [], -1
    for t in darvas_signals(s):
        if s.sym not in fo.get(s.month[t], ()):
            continue
        ceil = bc[t]
        f = next((k for k in range(t + 1, min(t + FAIL_W, len(s.c) - 2) + 1)
                  if not np.isnan(s.atr[k]) and s.c[k] < ceil - FAIL_ATR * s.atr[k]), None)
        if f is None or f + 1 <= busy:
            continue
        e = f + 1
        stop = s.h[t:f + 1].max() + STOP_PAD * s.atr[f]
        px_in = s.o[e]
        last = min(e + SHORT_T - 1, len(s.c) - 1)
        out = None
        for j in range(e, last + 1):
            if j > e and s.o[j] >= stop:
                out = (j, "o", s.o[j], "stop gap")
            elif s.h[j] >= stop:
                out = (j, "c", max(stop, s.o[j]), "stop")
            if out:
                break
        if out is None:
            out = (last, "c", s.c[last], "time")
        j, k, px, why = out
        res.append(trade("S3 Failed-breakout short", s, e, "o", px_in, j, k, px, -1, nifty, why))
        busy = j
    return res


def s4_dips(stocks: dict, uni, nifty):
    """Day by day across stocks: up to DIP_MAX new entries a day, lowest 5-day return first."""
    by_day = {}
    for key, s in stocks.items():
        ok = (s.c > s.sma200) & (s.r5 <= DIP_R5) & ~np.isnan(s.atr)
        for t in np.nonzero(ok)[0]:
            if t + 1 < len(s.c) and s.sym in uni.get(s.month[t], ()):
                by_day.setdefault(s.d[t], []).append((s.r5[t], key, t))
    res, busy = [], {}
    for d in sorted(by_day):
        n = 0
        for r5, key, t in sorted(by_day[d]):
            if n >= DIP_MAX:
                break
            if busy.get(key, -1) >= t:
                continue
            s = stocks[key]
            e = t + 1
            px_in, stop = s.o[e], s.o[e] - DIP_STOP * s.atr[t]
            last = min(e + DIP_T - 1, len(s.c) - 1)
            out = None
            for j in range(e, last + 1):
                if j > e and s.o[j] <= stop:
                    out = (j, "o", s.o[j], "stop gap")
                elif s.l[j] <= stop:
                    out = (j, "c", min(stop, s.o[j]), "stop")
                elif s.c[j] > s.sma5[j] and j + 1 < len(s.c) and j < last:
                    out = (j + 1, "o", s.o[j + 1], "close > SMA5")
                if out:
                    break
            if out is None:
                out = (last, "c", s.c[last], "time")
            j, k, px, why = out
            res.append(trade("S4 Dip buy", s, e, "o", px_in, j, k, px, +1, nifty, why))
            busy[key] = j
            n += 1
    return res


def s2_momentum(stocks: dict, uni, nifty):
    """Month-end rank by 12-1 return; hold top 20 next month; one row per stock-month.
    Costs: entry half (LONG_RT/2) when a name joins, exit half when it leaves (or at the data end)."""
    by_sym = {}
    for key, s in stocks.items():
        by_sym.setdefault(s.sym, []).append(s)
    res, prev_rows = [], {}
    months = sorted(m for m in uni if m >= pd.Period("2011-02", "M"))
    for m in months:
        prev_end = (m - 1).to_timestamp(how="end").normalize()
        cand = []
        for sym in uni[m]:
            for s in by_sym.get(sym, []):
                k = np.searchsorted(s.d, np.datetime64(prev_end.date()), side="right") - 1
                if k >= 252 and s.d[k] >= np.datetime64((prev_end - pd.Timedelta(days=7)).date()):
                    cand.append((s.c[k - 21] / s.c[k - 252] - 1, sym, s, k))
        cand.sort(key=lambda x: -x[0])
        rows = {}
        for _, sym, s, k in cand[:MOM_TOP]:
            mm = np.nonzero(s.month == m)[0]
            if len(mm) == 0:
                continue
            cont = sym in prev_rows
            i_in, kin, px_in = (k, "c", s.c[k]) if cont else (mm[0], "o", s.o[mm[0]])
            row = trade("S2 Momentum", s, i_in, kin, px_in, mm[-1], "c", s.c[mm[-1]], +1, nifty,
                        "continuing" if cont else "new")
            back = LONG_RT - (0 if cont else LONG_RT / 2)       # trade() charged a full round trip
            row["raw"] += back
            row["hedged"] += back
            rows[sym] = row
        for sym, r in prev_rows.items():
            if sym not in rows:
                r["raw"] -= LONG_RT / 2
                r["hedged"] -= LONG_RT / 2
        res += rows.values()
        prev_rows = rows
    for r in prev_rows.values():
        r["raw"] -= LONG_RT / 2
        r["hedged"] -= LONG_RT / 2
    return res


# ------------------------------------------------------------------ grid
def load_table():
    T = pd.read_csv(OUT / "monthly_table.csv", index_col=0)
    T.index = pd.PeriodIndex(T.index, freq="M")
    r = T["rv3"]
    T["rv3_z"] = (r - r.rolling(60, min_periods=36).mean()) / r.rolling(60, min_periods=36).std()
    return T


def welch(a, b):
    return stats.ttest_ind(a, b, equal_var=False).statistic if len(a) >= 3 and len(b) >= 3 else np.nan


def report(tr: pd.DataFrame, T: pd.DataFrame, data_end) -> list:
    tr = tr.copy()
    tr["m"] = tr.entry.dt.to_period("M")
    out = [f"# Strategy x conditions grid, 2010-2026 daily (TUNED): results ({date.today()})", "",
           f"Rules d548c7a, committed before this code. Data: L1 snapshot through {data_end}. "
           "Judged metric = net trade return minus NIFTY over the same window (sign-adjusted for shorts).", ""]
    chosen, n_sel_t = [], 0
    body = []
    for st in STRATS:
        g = tr[tr.strat == st]
        if g.empty:
            body += [f"## {st}: no trades", ""]
            continue
        mon = g.groupby("m").agg(h=("hedged", "mean"), r=("raw", "mean"), n=("hedged", "size"))
        sel, chk = mon[mon.index <= SEL_END], mon[mon.index >= CHK_START]
        stops = g.why.str.contains("stop").mean()
        body += [f"## {st}", "",
                 f"{len(g)} trades, {len(mon)} months {mon.index.min()}..{mon.index.max()}; stop exits {stops:.0%}.",
                 f"- Per trade: hedged {g.hedged.mean():+.2%} (raw {g.raw.mean():+.2%}); "
                 f"2010-2018 hedged {g[g.m <= SEL_END].hedged.mean():+.2%}, 2019-2026 {g[g.m >= CHK_START].hedged.mean():+.2%}",
                 f"- Monthly hedged mean: selection {sel.h.mean():+.2%} (t {stats.ttest_1samp(sel.h, 0).statistic:+.2f}), "
                 f"check {chk.h.mean():+.2%} (t {stats.ttest_1samp(chk.h, 0).statistic:+.2f})", ""]
        yr = g.groupby(g.entry.dt.year).agg(n=("hedged", "size"), h=("hedged", "mean"), r=("raw", "mean"))
        body += ["| Year | Trades | Hedged/trade | Raw/trade |", "|---|---|---|---|"]
        body += [f"| {y} | {int(r.n)} | {r.h:+.2%} | {r.r:+.2%} |" for y, r in yr.iterrows()]
        body += ["", "| Cell | Sel. months | Sel. cell mean | Sel. rest | Sel. t | Chosen | Chk. months | Chk. cell mean | Chk. rest | Chk. t | Holds |",
                 "|---|---|---|---|---|---|---|---|---|---|---|"]
        lab_all = T.reindex(mon.index - 1)
        lab_all.index = mon.index
        for lname, (col, thr) in LABELS.items():
            x = lab_all[col]
            for on in (True, False):
                cell = ((x > thr) if on else (x <= thr)) & x.notna()
                rest = x.notna() & ~cell
                s_in, s_out = sel.h[cell[sel.index]], sel.h[rest[sel.index]]
                c_in, c_out = chk.h[cell[chk.index]], chk.h[rest[chk.index]]
                ts = welch(s_in, s_out)
                pick = len(s_in) >= 3 and s_in.mean() > 0 and ts >= 2.0
                n_sel_t += bool(ts >= 2.0)
                tc = welch(c_in, c_out)
                holds = pick and c_in.mean() > 0 and c_in.mean() - c_out.mean() > 0
                if pick:
                    chosen.append((st, lname, on, holds, s_in.mean(), ts, c_in.mean(), c_out.mean(), tc, len(c_in)))
                f = lambda v: "-" if pd.isna(v) else f"{v:+.2%}"
                body.append(f"| {lname} {'on' if on else 'off'} | {len(s_in)} | {f(s_in.mean())} | {f(s_out.mean())} | "
                            f"{ts:+.2f} | {'yes' if pick else '-'} | {len(c_in)} | {f(c_in.mean())} | {f(c_out.mean())} | "
                            f"{tc:+.2f} | {'**HOLDS (tuned)**' if holds else ('no' if pick else '-')} |")
        body.append("")
    held = [c for c in chosen if c[3]]
    summ = [f"**Summary:** {len(STRATS) * 12} cells; {n_sel_t} reached t >= 2 in 2010-2018 (about {0.025 * len(STRATS) * 12:.1f} by chance); "
            f"chosen {len(chosen)}; held in 2019-2026: {len(held)}.", ""]
    for st, ln, on, h, sm, ts, cm_, co, tc, nc in chosen:
        summ.append(f"- {st} / {ln} {'on' if on else 'off'}: selection {sm:+.2%} (t {ts:+.2f}); "
                    f"check cell {cm_:+.2%} vs rest {co:+.2%} (t {tc:+.2f}, {nc} months) -> {'HOLDS (tuned)' if h else 'does not hold'}")
    return out + summ + [""] + body


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rebuild", action="store_true")
    a = ap.parse_args(argv)
    if CACHE.exists() and not a.rebuild:
        tr, data_end = pickle.loads(CACHE.read_bytes())
    else:
        print("loading stocks...", flush=True)
        stocks, V, E = load_stocks()
        data_end = V.index.max().date()
        uni = universes(V, E)
        fo = fo_lists()
        nifty = Nifty()
        print(f"{len(stocks)} series; {len(uni)} universe months; {len(fo)} F&O months", flush=True)
        ever = set().union(*uni.values())
        rows = []
        for n, (key, s) in enumerate(stocks.items()):
            if s.sym in ever:
                rows += s1_darvas(s, uni, nifty)
            if any(s.sym in v for v in fo.values()):
                rows += s3_short(s, fo, nifty)
            if n % 500 == 0:
                print(f"  {n} series, {len(rows)} trades", flush=True)
        rows += s4_dips({k: s for k, s in stocks.items() if s.sym in ever}, uni, nifty)
        print(f"  dips done, {len(rows)} trades", flush=True)
        rows += s2_momentum({k: s for k, s in stocks.items() if s.sym in ever}, uni, nifty)
        tr = pd.DataFrame(rows)
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_bytes(pickle.dumps((tr, data_end)))
    T = load_table()
    out = report(tr, T, data_end)
    p = OUT / f"grid_long_results_{date.today()}.md"
    p.write_text("\n".join(out) + "\n", encoding="utf-8")
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
