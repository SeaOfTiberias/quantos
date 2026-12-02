#!/usr/bin/env python3
"""
Market conditions model, step 2: purged yearly walk-forward (rules in
docs/MARKET_CONDITIONS_MODEL_PLAN_2026-12-02.md, committed b1ac284 before this code).

    python scripts/conditions_model.py     # writes research/conditions/model_results_<date>.md
"""
from __future__ import annotations

import sys
import warnings
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.inspection import permutation_importance

warnings.filterwarnings("ignore")
OUT = Path("research/conditions")
MAIN = ["nifty_r1", "nifty_r3", "nifty_r6", "nifty_r12", "nifty_dd12", "nifty_vs_sma10", "rv1", "rv3",
        "in10y", "in10y_chg3", "in10y_chg12", "fii1", "fii3", "fii12", "fii_returning",
        "spx_r3", "spx_r12", "dxy_r3", "usdinr_r3", "gold_r3", "us10y_chg3",
        "brent_r1", "brent_r3", "brent_r12", "brent_vs12", "gpr_z", "gpr_chg3", "gpr_ind_z", "gpr_ind_chg3",
        "shock_supply", "shock_risk", "shock_india", "election_next3"]
EXTENDED = MAIN + ["vix", "vix_chg1", "repo_last_dir", "repo_months_since"]
TARGETS = {"dd8": "y_dd8", "up3": "y_up3", "broad3": "y_broad3"}
TRAIN_FROM = pd.Period("1999-12", "M")
CRISES = {"2008-09 GFC": ("2008-01", "2009-06"), "2011": ("2011-01", "2011-12"), "2015-16": ("2015-08", "2016-02"),
          "2020 Covid": ("2020-01", "2020-12"), "2022 hikes/war": ("2022-01", "2022-12"), "2026 Hormuz": ("2026-02", "2026-08")}
SWITCH_P, SWITCH_COST = 0.35, 0.001
N_BOOT, BLOCK, SEED = 2000, 12, 20261202


class Prep:
    """Train-median imputation + missing flags + standardisation (fit on train only)."""

    def fit(self, X: pd.DataFrame):
        self.med = X.median()
        self.flags = [c for c in X.columns if X[c].isna().any()]
        Z = self._raw(X)
        self.mu, self.sd = Z.mean(), Z.std().replace(0, 1)
        return self

    def _raw(self, X):
        Z = X.fillna(self.med).fillna(0)
        for c in self.flags:
            Z[c + "_na"] = X[c].isna().astype(float)
        return Z

    def transform(self, X):
        Z = self._raw(X)
        for c in self.mu.index:
            if c not in Z:
                Z[c] = 0.0
        return ((Z[self.mu.index] - self.mu) / self.sd).values


def fit_predict(Xtr, ytr, Xte):
    p = Prep().fit(Xtr)
    lr = LogisticRegression(C=0.1, max_iter=2000).fit(p.transform(Xtr), ytr)
    gb = HistGradientBoostingClassifier(max_depth=2, learning_rate=0.05, max_iter=150, min_samples_leaf=20,
                                        random_state=0).fit(Xtr.values, ytr)
    pl, pg = lr.predict_proba(p.transform(Xte))[:, 1], gb.predict_proba(Xte.values)[:, 1]
    return (pl + pg) / 2, pl, pg, (p, lr, gb)


def walk(T: pd.DataFrame, feats: list, ycol: str):
    rows = []
    last = T[ycol].dropna().index.max()
    for Y in range(2008, last.year + 1):
        start = pd.Period(f"{Y}-01", "M")
        tr = T[(T.index >= TRAIN_FROM) & (T.index + 3 < start)].dropna(subset=[ycol])
        te = T[(T.index >= start) & (T.index <= min(pd.Period(f"{Y}-12", "M"), last))].dropna(subset=[ycol])
        if tr[ycol].nunique() < 2 or te.empty:
            continue
        p, pl, pg, _ = fit_predict(tr[feats], tr[ycol].values, te[feats])
        base = tr[ycol].mean()
        for k, m in enumerate(te.index):
            rows.append(dict(m=m, y=te[ycol].iloc[k], p=p[k], pl=pl[k], pg=pg[k], base=base))
    return pd.DataFrame(rows).set_index("m")


def bss(df, col="p"):
    b_m = ((df[col] - df.y) ** 2).mean()
    b_b = ((df.base - df.y) ** 2).mean()
    return 1 - b_m / b_b


def boot_ci(df):
    rng = np.random.default_rng(SEED)
    n = len(df)
    nb = int(np.ceil(n / BLOCK))
    vals = []
    for _ in range(N_BOOT):
        starts = rng.integers(0, n - BLOCK + 1, nb)
        ix = np.concatenate([np.arange(s, s + BLOCK) for s in starts])[:n]
        vals.append(bss(df.iloc[ix]))
    return np.percentile(vals, 2.5), np.percentile(vals, 97.5)


def switch_test(T, pred):
    """Hold NIFTY next month if P(dd8) < SWITCH_P else cash at IN10Y/12; 0.1% per switch."""
    r_n = np.exp(T["nifty_r1"].shift(-1)) - 1
    cash = T["in10y"] / 1200
    eq_s, eq_b, inpos, sw = [1.0], [1.0], None, 0
    for m in pred.index:
        if pd.isna(r_n.get(m)):
            continue
        want = pred.at[m, "p"] < SWITCH_P
        r = r_n[m] if want else cash[m]
        if inpos is not None and want != inpos:
            r -= SWITCH_COST
            sw += 1
        inpos = want
        eq_s.append(eq_s[-1] * (1 + r))
        eq_b.append(eq_b[-1] * (1 + r_n[m]))

    def stats(eq):
        eq = np.array(eq)
        yrs = (len(eq) - 1) / 12
        cagr = eq[-1] ** (1 / yrs) - 1
        mdd = (eq / np.maximum.accumulate(eq) - 1).min()
        return cagr, mdd
    return stats(eq_s), stats(eq_b), sw, sum(pred.p < SWITCH_P) / len(pred)


def report(T) -> list:
    out = [f"# Market conditions model: walk-forward results ({date.today()})", "",
           "Rules committed b1ac284 before this code. Test years 2008-2026, purged yearly retrain, "
           "score = average of logistic and shallow boosted trees, baseline = training base rate.", ""]
    final_models = {}
    for name, ycol in TARGETS.items():
        for fset, feats in (("main", MAIN), ("extended", EXTENDED)):
            df = walk(T, feats, ycol)
            if df.empty:
                continue
            s = bss(df)
            lo, hi = boot_ci(df)
            auc = roc_auc_score(df.y, df.p)
            loo = {k: bss(df[~((df.index >= pd.Period(a, "M")) & (df.index <= pd.Period(b, "M")))]) for k, (a, b) in CRISES.items()}
            ok = s > 0 and lo > 0 and all(v > 0 for v in loo.values())
            out += [f"## {name} ({fset} features)", "",
                    f"{len(df)} test months {df.index.min()}..{df.index.max()}; event rate {df.y.mean():.1%}",
                    f"- Brier skill vs base rate: **{s:+.3f}** (95% block bootstrap {lo:+.3f} .. {hi:+.3f}); "
                    f"logistic alone {bss(df, 'pl'):+.3f}, trees alone {bss(df, 'pg'):+.3f}",
                    f"- AUC {auc:.3f} (logistic {roc_auc_score(df.y, df.pl):.3f}, trees {roc_auc_score(df.y, df.pg):.3f})",
                    "- Crisis left out: " + ", ".join(f"{k} {v:+.3f}" for k, v in loo.items()),
                    f"- **{'HAS SKILL' if ok else 'NO SKILL (fails the committed bar)'}**", ""]
            yrs = df.groupby(df.index.year).apply(lambda g: pd.Series(dict(n=len(g), rate=g.y.mean(), p=g.p.mean(), bss=bss(g) if g.y.nunique() or True else np.nan)))
            out += ["| Year | Months | Event rate | Mean P | Brier skill |", "|---|---|---|---|---|"]
            out += [f"| {y} | {int(r.n)} | {r.rate:.0%} | {r.p:.0%} | {r.bss:+.2f} |" for y, r in yrs.iterrows()]
            out.append("")
            if name == "dd8" and fset == "main":
                (cs, ms), (cb, mb_), sw, frac = switch_test(T, df)
                out += [f"### dd8 switch test (in NIFTY when P < {SWITCH_P}, else cash at IN10Y; 0.1% per switch)", "",
                        f"- Switch: CAGR {cs:.1%}, max drawdown {ms:.1%}, CAGR/|DD| {cs / abs(ms):.2f}; {sw} switches; invested {frac:.0%} of months",
                        f"- Buy and hold: CAGR {cb:.1%}, max drawdown {mb_:.1%}, CAGR/|DD| {cb / abs(mb_):.2f}",
                        f"- **{'PASS' if cs / abs(ms) > cb / abs(mb_) else 'FAIL'}** (switch must beat buy-and-hold on CAGR/|DD|)", ""]
            if fset == "main":
                final_models[name] = (feats, ycol)
    # final fits on all data -> coefficients, importance, current reading
    out += ["## What the models lean on (final fit on all labelled months)", ""]
    now = T.index.max()
    for name, (feats, ycol) in final_models.items():
        tr = T[(T.index >= TRAIN_FROM)].dropna(subset=[ycol])
        p, pl, pg, (prep, lr, gb) = fit_predict(tr[feats], tr[ycol].values, T.loc[[now], feats])
        coef = pd.Series(lr.coef_[0], index=prep.mu.index)
        coef = coef[[c for c in coef.index if not c.endswith("_na")]].sort_values()
        pi = permutation_importance(gb, tr[feats].values, tr[ycol].values, n_repeats=20, random_state=0, scoring="neg_brier_score")
        imp = pd.Series(pi.importances_mean, index=feats).sort_values(ascending=False)
        out += [f"### {name}", "",
                "Logistic, strongest pushes towards the event: " + ", ".join(f"{c} {v:+.2f}" for c, v in coef[::-1][:6].items()),
                "Logistic, strongest pushes against: " + ", ".join(f"{c} {v:+.2f}" for c, v in coef[:6].items()),
                "Trees, permutation importance (Brier): " + ", ".join(f"{c} {v:.4f}" for c, v in imp[:8].items()),
                f"**Reading at {now}: P = {p[0]:.0%}** (logistic {pl[0]:.0%}, trees {pg[0]:.0%}; base rate {tr[ycol].mean():.0%})", ""]
    return out


def main() -> int:
    T = pd.read_csv(OUT / "monthly_table.csv", index_col=0)
    T.index = pd.PeriodIndex(T.index, freq="M")
    out = report(T)
    p = OUT / f"model_results_{date.today()}.md"
    p.write_text("\n".join(out) + "\n", encoding="utf-8")
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
