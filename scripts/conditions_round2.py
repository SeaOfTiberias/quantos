#!/usr/bin/env python3
"""
Market conditions model, round 2 (TUNING round; rules committed a41d510 in
docs/MARKET_CONDITIONS_MODEL_PLAN_2026-12-02.md before this code).

  2a  small logistic model on 7 stationary inputs, same walk-forward / bar / switch test as step 2
  2b  strategy x conditions grid over the Lab trade files

    python scripts/conditions_round2.py   # writes research/conditions/round2_results_<date>.md
"""
from __future__ import annotations

import re
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
import conditions_model as cm  # noqa: E402  (same Prep, bss, boot_ci, switch_test, CRISES, TARGETS)

OUT = Path("research/conditions")
TRADES = Path("research/lab/trades")
V2 = ["fii3", "in10y_chg3", "brent_r12", "nifty_vs_sma10", "nifty_r12", "rv3_z", "gpr_ind_chg3"]
# expected sign of each input's push towards the event ("why" column in the rules)
EXPECT = {
    "dd8": {"fii3": -1, "in10y_chg3": +1, "brent_r12": +1, "nifty_vs_sma10": -1, "nifty_r12": None, "rv3_z": +1, "gpr_ind_chg3": +1},
    "up3": {"fii3": +1, "in10y_chg3": -1, "brent_r12": -1, "nifty_vs_sma10": +1, "nifty_r12": None, "rv3_z": -1, "gpr_ind_chg3": -1},
    "broad3": {k: None for k in V2},
}
LABELS = {"trend": "nifty_vs_sma10", "high vol": "rv3_z", "FII buying": "fii3",
          "rates rising": "in10y_chg3", "geopolitics rising": "gpr_ind_chg3"}
STRATS = ["e3_overnight", "orb_18", "breakout_1010", "darvas_box_width", "darvas_trailing", "s7_3_darvas", "ml_factor"]
MIN_MONTHS = 24


def load_table() -> pd.DataFrame:
    T = pd.read_csv(OUT / "monthly_table.csv", index_col=0)
    T.index = pd.PeriodIndex(T.index, freq="M")
    r = T["rv3"]
    T["rv3_z"] = (r - r.rolling(60, min_periods=36).mean()) / r.rolling(60, min_periods=36).std()
    return T


# ---------- 2a ----------
def fit_lr(Xtr, ytr, Xte):
    p = cm.Prep().fit(Xtr)
    lr = LogisticRegression(C=0.1, max_iter=2000).fit(p.transform(Xtr), ytr)
    return lr.predict_proba(p.transform(Xte))[:, 1], p, lr


def walk(T, ycol):
    rows, last = [], T[ycol].dropna().index.max()
    for Y in range(2008, last.year + 1):
        start = pd.Period(f"{Y}-01", "M")
        tr = T[(T.index >= cm.TRAIN_FROM) & (T.index + 3 < start)].dropna(subset=[ycol])
        te = T[(T.index >= start) & (T.index <= min(pd.Period(f"{Y}-12", "M"), last))].dropna(subset=[ycol])
        if tr[ycol].nunique() < 2 or te.empty:
            continue
        p, _, _ = fit_lr(tr[V2], tr[ycol].values, te[V2])
        base = tr[ycol].mean()
        rows += [dict(m=m, y=te[ycol].iloc[k], p=p[k], base=base) for k, m in enumerate(te.index)]
    return pd.DataFrame(rows).set_index("m")


def part_a(T) -> list:
    out = ["## 2a. Small model (7 stationary inputs, logistic) - TUNED", ""]
    now = T.index.max()
    for name, ycol in cm.TARGETS.items():
        df = walk(T, ycol)
        s = cm.bss(df)
        lo, hi = cm.boot_ci(df)
        auc = roc_auc_score(df.y, df.p)
        loo = {k: cm.bss(df[~((df.index >= pd.Period(a, "M")) & (df.index <= pd.Period(b, "M")))])
               for k, (a, b) in cm.CRISES.items()}
        ok = s > 0 and lo > 0 and all(v > 0 for v in loo.values())
        tr = T[T.index >= cm.TRAIN_FROM].dropna(subset=[ycol])
        pnow, prep, lr = fit_lr(tr[V2], tr[ycol].values, T.loc[[now], V2])
        coef = pd.Series(lr.coef_[0], index=prep.mu.index)
        signs = []
        for f in V2:
            e = EXPECT[name][f]
            mark = "" if e is None else (" ok" if np.sign(coef[f]) == e else " BACKWARDS")
            signs.append(f"{f} {coef[f]:+.2f}{mark}")
        out += [f"### {name}", "",
                f"{len(df)} test months {df.index.min()}..{df.index.max()}; event rate {df.y.mean():.1%}",
                f"- Brier skill vs base rate: **{s:+.3f}** (95% block bootstrap {lo:+.3f} .. {hi:+.3f})",
                f"- AUC {auc:.3f}",
                "- Crisis left out: " + ", ".join(f"{k} {v:+.3f}" for k, v in loo.items()),
                f"- **{'HAS SKILL (tuned)' if ok else 'NO SKILL (fails the committed bar)'}**",
                "- Final-fit coefficients (standardised; sign vs the committed why): " + ", ".join(signs),
                f"- Reading at {now}: P = {pnow[0]:.0%} (base rate {tr[ycol].mean():.0%})", ""]
        yrs = df.groupby(df.index.year).apply(lambda g: pd.Series(dict(n=len(g), rate=g.y.mean(), p=g.p.mean(), b=cm.bss(g))))
        out += ["| Year | Months | Event rate | Mean P | Brier skill |", "|---|---|---|---|---|"]
        out += [f"| {y} | {int(r.n)} | {r.rate:.0%} | {r.p:.0%} | {r.b:+.2f} |" for y, r in yrs.iterrows()]
        out.append("")
        if name == "dd8":
            (cs, ms), (cb, mb), sw, frac = cm.switch_test(T, df)
            out += [f"**dd8 switch test** (in NIFTY when P < {cm.SWITCH_P}, else cash at IN10Y; 0.1% per switch): "
                    f"switch CAGR {cs:.1%}, max DD {ms:.1%} (ratio {cs / abs(ms):.2f}), {sw} switches, invested {frac:.0%}; "
                    f"buy-and-hold CAGR {cb:.1%}, max DD {mb:.1%} (ratio {cb / abs(mb):.2f}) -> "
                    f"**{'PASS (tuned)' if cs / abs(ms) > cb / abs(mb) else 'FAIL'}**", ""]
    return out


# ---------- 2b ----------
def trade_returns(name: str) -> pd.DataFrame:
    d = pd.read_csv(TRADES / f"{name}.csv")
    d["entry"] = pd.to_datetime(d.entry_time.astype(str).str[:10])
    if name == "e3_overnight":
        r, unit = d.net.astype(float), "bps"
    elif name == "s7_3_darvas":
        r, unit = d.net.astype(float), "% of notional"
    elif name == "orb_18":
        qty = pd.to_numeric(d.qty, errors="coerce")
        r, unit = 100 * d.net.astype(float) / (d.entry_price.astype(float) * qty), "% of premium"
    elif name == "breakout_1010":
        r, unit = d.note.astype(str).str.extract(r"net (-?[\d.]+)%")[0].astype(float), "% of premium"
    else:
        qty = pd.to_numeric(d.qty, errors="coerce")
        r, unit = 100 * d.net.astype(float) / (d.entry_price.astype(float) * qty), "% of notional"
    return pd.DataFrame({"m": d.entry.dt.to_period("M"), "r": r}).dropna(), unit


def part_b(T) -> list:
    out = ["## 2b. Strategy x conditions grid - TUNED", "",
           "Labels read at the month-end before each trade's entry month. Monthly mean net per strategy; "
           "cell vs the rest by Welch t on months; split-half = the cell's mean > 0 before and after the strategy's median month.", ""]
    n_cells = n_t2 = 0
    edges = []
    for name in STRATS:
        tr, unit = trade_returns(name)
        mon = tr.groupby("m").r.mean()
        lab = T.reindex(mon.index - 1)
        lab.index = mon.index
        months = len(mon)
        out += [f"### {name} ({len(tr)} trades, {months} months {mon.index.min()}..{mon.index.max()}, unit {unit}; "
                f"all-months mean {mon.mean():+.3f})", ""]
        if months < MIN_MONTHS:
            out += [f"Fewer than {MIN_MONTHS} months: reported, not judged.", ""]
        out += ["| Cell | Months | Cell mean | Rest mean | t | First half | Second half | Edge? |", "|---|---|---|---|---|---|---|---|"]
        mid = mon.index[len(mon) // 2]
        for lname, col in LABELS.items():
            x = lab[col]
            for on in (True, False):
                mask = (x > 0) if on else (x <= 0)
                mask = mask & x.notna()
                rest = x.notna() & ~mask
                a, b = mon[mask], mon[rest]
                if len(a) < 3 or len(b) < 3:
                    out.append(f"| {lname} {'on' if on else 'off'} | {len(a)} | - | - | - | - | - | too few |")
                    continue
                t = stats.ttest_ind(a, b, equal_var=False).statistic
                h1, h2 = a[a.index < mid].mean(), a[a.index >= mid].mean()
                judged = months >= MIN_MONTHS
                edge = judged and a.mean() > 0 and t >= 2.0 and h1 > 0 and h2 > 0
                if judged:
                    n_cells += 1
                    n_t2 += t >= 2.0
                if edge:
                    edges.append(f"{name}: {lname} {'on' if on else 'off'}")
                out.append(f"| {lname} {'on' if on else 'off'} | {len(a)} | {a.mean():+.3f} | {b.mean():+.3f} | {t:+.2f} | "
                           f"{h1:+.3f} | {h2:+.3f} | {'**EDGE (tuned)**' if edge else ('-' if judged else 'not judged')} |")
        out.append("")
    out = out[:4] + [f"**Summary:** {n_cells} judged cells; {n_t2} reached t >= 2 (about {0.025 * n_cells:.1f} expected by chance); "
                     f"condition edges passing all three rules: {', '.join(edges) if edges else 'none'}.", ""] + out[4:]
    return out


def main() -> int:
    T = load_table()
    out = [f"# Market conditions model, round 2 (TUNED): results ({date.today()})", "",
           "Rules committed a41d510 before this code (tuning round: 2008-2026 already read, so every number here is "
           "labelled tuned; the holdout is forward paper).", ""]
    out += part_a(T) + part_b(T)
    p = OUT / f"round2_results_{date.today()}.md"
    p.write_text("\n".join(out) + "\n", encoding="utf-8")
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
