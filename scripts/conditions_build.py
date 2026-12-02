#!/usr/bin/env python3
"""
Market conditions model, step 1b: the monthly table (docs/MARKET_CONDITIONS_MODEL_PLAN_2026-12-02.md).
One row per month-end. Every feature uses only data public by that month-end; GPR is lagged one
month (published early the next month). Targets look 3 months ahead.

    python scripts/conditions_build.py     # writes research/conditions/monthly_table.csv + coverage
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

RAW = Path("data_cache/conditions/raw")
OUT = Path("research/conditions")

# Dated events. type: supply = physical oil-supply risk; risk = fear only; india = India-specific conflict/terror.
# 2026-03-02 = the GPR daily peak of the 2026 Gulf/Hormuz shock (date from data, not memory).
EVENTS = [
    ("1999-05-03", "Kargil conflict", "india"),
    ("2001-09-11", "9/11 attacks", "risk"),
    ("2001-12-13", "Parliament attack, India-Pakistan standoff", "india"),
    ("2003-03-20", "Iraq War begins", "supply"),
    ("2008-11-26", "Mumbai attacks", "india"),
    ("2011-02-15", "Libya uprising, oil output cut", "supply"),
    ("2014-02-27", "Crimea annexation", "risk"),
    ("2016-09-18", "Uri attack, surgical strikes", "india"),
    ("2019-02-14", "Pulwama / Balakot", "india"),
    ("2019-09-14", "Abqaiq attack", "supply"),
    ("2020-01-03", "US-Iran escalation", "risk"),
    ("2020-06-15", "Galwan clash", "india"),
    ("2022-02-24", "Russia-Ukraine war", "supply"),
    ("2023-11-19", "Red Sea shipping attacks", "supply"),
    ("2025-05-07", "India-Pakistan strikes", "india"),
    ("2026-03-02", "Gulf / Hormuz shock (GPR daily peak)", "supply"),
]
ELECTIONS = ["1999-10-06", "2004-05-13", "2009-05-16", "2014-05-16", "2019-05-23", "2024-06-04"]
SHOCK_DAYS = 90


def yahoo(name: str) -> pd.Series:
    df = pd.read_csv(RAW / f"yahoo_{name}.csv", parse_dates=["date"])
    return df.set_index("date")["c"].astype(float).sort_index()


def month_end(s: pd.Series) -> pd.Series:
    """Last available value in each calendar month, indexed by month period."""
    return s.groupby(s.index.to_period("M")).last()


def nifty_daily() -> pd.Series:
    """NIFTY daily closes; before NIFTY's Yahoo start, Sensex returns chained backwards (spliced)."""
    n, s = yahoo("_NSEI"), yahoo("_BSESN")
    n = n[n > 0]
    first = n.index[0]
    sb = s[s.index <= first]
    scaled = sb / sb.iloc[-1] * n.iloc[0]
    return pd.concat([scaled[scaled.index < first], n]).sort_index()


def tv_monthly(key: str) -> pd.Series:
    j = json.load(open(RAW / "tv_monthly.json"))[key]
    p = pd.period_range(j["first"], periods=len(j["c"]), freq="M")
    return pd.Series(j["c"], index=p, dtype=float)


def build() -> pd.DataFrame:
    nd = nifty_daily()
    nm = month_end(nd)
    idx = pd.period_range("1998-12", "2026-11", freq="M")
    T = pd.DataFrame(index=idx)
    T["nifty"] = nm.reindex(idx)
    lg = np.log(T["nifty"])
    for k in (1, 3, 6, 12):
        T[f"nifty_r{k}"] = lg - lg.shift(k)
    roll_max = nd.rolling(252, min_periods=200).max()
    T["nifty_dd12"] = (nd / roll_max - 1).pipe(month_end).reindex(idx)
    T["nifty_vs_sma10"] = T["nifty"] / T["nifty"].rolling(10).mean() - 1
    lr = np.log(nd).diff()
    T["rv1"] = (lr.rolling(21).std() * np.sqrt(252)).pipe(month_end).reindex(idx)
    T["rv3"] = (lr.rolling(63).std() * np.sqrt(252)).pipe(month_end).reindex(idx)
    # targets: 3 months ahead
    T["y_ret3"] = lg.shift(-3) - lg
    T["y_up3"] = (T["y_ret3"] > 0).astype(float).where(T["y_ret3"].notna())
    dd = []
    for p in idx:
        a, b = p.to_timestamp(how="end"), (p + 3).to_timestamp(how="end")
        w = nd[(nd.index > a) & (nd.index <= b)]
        base = T.at[p, "nifty"]
        dd.append(np.nan if (p + 3) > idx[-1] or w.empty else float(w.min() / base - 1))
    T["y_mindd3"] = dd
    T["y_dd8"] = (T["y_mindd3"] <= -0.08).astype(float).where(T["y_mindd3"].notna())
    # VIX
    vix = month_end(yahoo("_INDIAVIX")).reindex(idx)
    T["vix"] = vix
    T["vix_chg1"] = vix - vix.shift(1)
    # breadth proxy: NIFTY 500 vs NIFTY 50
    n500 = np.log(month_end(yahoo("_CRSLDX")).reindex(idx))
    T["n500_rel3"] = (n500 - n500.shift(3)) - T["nifty_r3"]
    T["y_broad3"] = ((n500.shift(-3) - n500) - T["y_ret3"] > 0).astype(float).where((n500.shift(-3) - n500).notna() & T["y_ret3"].notna())
    # valuation (2012-06 on only)
    pe = json.load(open(RAW / "nse_pe_monthly.json"))
    pes = pd.Series({pd.Period(k, "M"): float(v["pe"]) for k, v in pe.items()}).reindex(idx)
    T["pe"] = pes
    # rates
    y10 = tv_monthly("IN10Y").reindex(idx)
    T["in10y"] = y10
    T["in10y_chg3"] = y10 - y10.shift(3)
    T["in10y_chg12"] = y10 - y10.shift(12)
    T["earn_yield_gap"] = 100 / pes - y10
    rp = json.load(open(RAW / "tv_monthly.json"))["REPO"]["points"]
    repo = pd.Series({pd.Period(m, "M"): v for m, v in rp}).reindex(idx).ffill()
    repo[idx < pd.Period("2008-07", "M")] = np.nan
    T["repo"] = repo
    chg = repo.diff()
    last_dir, since, dirs, sinces = np.nan, np.nan, [], []
    for p, c in chg.items():
        if np.isnan(repo[p]):
            dirs.append(np.nan); sinces.append(np.nan); continue
        if not np.isnan(c) and c != 0:
            last_dir, since = np.sign(c), 0
        elif not np.isnan(since):
            since += 1
        dirs.append(last_dir if not np.isnan(since) else 0.0)
        sinces.append(since)
    T["repo_last_dir"] = dirs
    T["repo_months_since"] = sinces
    # FII flows (equity, INR crore), scaled by the trailing 36-month std of monthly flows
    fj = json.load(open(RAW / "nsdl_fpi_monthly.json"))
    mn = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
    f = {}
    for y, v in fj.items():
        for i, m in enumerate(mn, 1):
            if m in v["rows"]:
                f[pd.Period(f"{y}-{i:02d}", "M")] = float(v["rows"][m][0].replace(",", ""))
    fii = pd.Series(f).reindex(idx)
    sd = fii.rolling(36, min_periods=24).std()
    T["fii1"] = fii / sd
    T["fii3"] = fii.rolling(3).sum() / (sd * np.sqrt(3))
    T["fii12"] = fii.rolling(12).sum() / (sd * np.sqrt(12))
    prior = fii.shift(3).rolling(6).sum()
    T["fii_returning"] = ((fii.rolling(3).sum() > 0) & (prior < 0)).astype(float).where(prior.notna())
    # global
    for name, col in (("_GSPC", "spx"), ("DX_Y_NYB", "dxy"), ("INR_X", "usdinr"), ("GC_F", "gold")):
        s = np.log(month_end(yahoo(name)).reindex(idx))
        T[f"{col}_r3"] = s - s.shift(3)
        if col == "spx":
            T["spx_r12"] = s - s.shift(12)
    us10 = month_end(yahoo("_TNX")).reindex(idx)
    T["us10y_chg3"] = us10 - us10.shift(3)
    b = pd.read_excel(RAW / "eia_brent_monthly.xls", "Data 1", skiprows=2)
    b.columns = ["d", "brent"]
    brent = pd.Series(b["brent"].values, index=pd.to_datetime(b["d"]).dt.to_period("M")).reindex(idx)
    lb = np.log(brent)
    T["brent"] = brent
    T["brent_r1"] = lb - lb.shift(1)
    T["brent_r3"] = lb - lb.shift(3)
    T["brent_r12"] = lb - lb.shift(12)
    T["brent_vs12"] = brent / brent.rolling(12).mean() - 1
    # geopolitical risk (Caldara-Iacoviello), lagged one month
    g = pd.read_excel(RAW / "gpr_monthly.xls")
    g.index = pd.to_datetime(g["month"]).dt.to_period("M")
    for col, name in (("GPR", "gpr"), ("GPRC_IND", "gpr_ind")):
        s = np.log(g[col].astype(float)).reindex(pd.period_range("1985-01", "2026-11", freq="M"))
        z = (s - s.rolling(120, min_periods=60).mean()) / s.rolling(120, min_periods=60).std()
        T[f"{name}_z"] = z.shift(1).reindex(idx)
        T[f"{name}_chg3"] = (s - s.shift(3)).shift(1).reindex(idx)
    # events and elections
    for kind in ("supply", "risk", "india"):
        col = []
        for p in idx:
            end = p.to_timestamp(how="end")
            col.append(float(any(t == kind and 0 <= (end - pd.Timestamp(d)).days <= SHOCK_DAYS for d, _, t in EVENTS)))
        T[f"shock_{kind}"] = col
    T["election_next3"] = [float(any(0 < (pd.Period(e[:7], "M") - p).n <= 3 for e in ELECTIONS)) for p in idx]
    return T


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    T = build()
    T.index = T.index.astype(str)
    T.to_csv(OUT / "monthly_table.csv", float_format="%.6g")
    cov = ["# Monthly conditions table: coverage", "", f"Rows {len(T)}: {T.index[0]} .. {T.index[-1]}", "",
           "| Column | First month | Non-missing |", "|---|---|---|"]
    for c in T.columns:
        nn = T[c].dropna()
        cov.append(f"| {c} | {nn.index[0] if len(nn) else '-'} | {len(nn)} |")
    yy = T.dropna(subset=["y_up3"])
    cov += ["", f"Base rates (months with targets): up in 3 months {yy['y_up3'].mean():.1%}; "
            f"drawdown >= 8% inside 3 months {yy['y_dd8'].mean():.1%}; NIFTY 500 beats NIFTY {T['y_broad3'].mean():.1%}"]
    (OUT / "coverage.md").write_text("\n".join(cov) + "\n", encoding="utf-8")
    print("\n".join(cov))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
