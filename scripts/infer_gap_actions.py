#!/usr/bin/env python3
"""
Corporate actions the L1 store never adjusted, inferred from its own gap log (research use only).

Store.adjusted() logs every overnight drop to 65% or less of the previous close that actions.json
does not explain, and starts a new segment there. Most stocks on NSE trade inside a daily price band of
20% or less, so a drop like that between consecutive sessions is a corporate action
(split, bonus, demerger) almost every time. Found 2026-12-04 reading the momentum_v1 trade list
(JSWSTEEL 2016 split, GFLLIMITED 2019 demerger, PHILIPCARB 2018 split filed under its new name PCBL).

Rule per gap (classify_gap):
  - previous close below Re 1: tick noise (0.10 -> 0.05), left alone;
  - more than MAX_CAL_DAYS calendar days since the previous bar: possibly a real loss after a suspension, left alone;
  - ratio = open / previous close within SNAP_TOL of a split/bonus ratio NSE issues (SPLIT_BONUS): factor = that ratio;
  - otherwise: demerger or other, factor = the ratio itself (the holder's value is carried over; the
    spun-off shares are taken to be worth the drop).

Writes an overlay {sym: [action]} = the snapshot's actions.json plus the inferred actions (source "gap_inferred"),
and a CSV of every gap with its decision. actions.json itself is not changed.

    python scripts/infer_gap_actions.py
"""
from __future__ import annotations

import json
import sys
from datetime import date
from fractions import Fraction
from pathlib import Path
from typing import Optional

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

MIN_PRICE = 1.0
MAX_CAL_DAYS = 7
SNAP_TOL = 0.02
# factor = old shares / new shares: splits 10->5/2/1, 2->1, 5->1, 10->2 then 2->1 ...; bonus a:b -> b/(a+b)
SPLIT_BONUS = [Fraction(1, 2), Fraction(1, 3), Fraction(1, 4), Fraction(1, 5), Fraction(1, 6), Fraction(1, 8),
               Fraction(1, 10), Fraction(1, 20), Fraction(2, 5), Fraction(3, 5), Fraction(2, 7), Fraction(3, 8)]
OUT_JSON = ROOT / "research" / "momentum" / "inferred_actions_l1_snap_20261113.json"
OUT_CSV = ROOT / "research" / "momentum" / "inferred_actions_l1_snap_20261113.csv"


def clean_fraction(ratio: float) -> Optional[Fraction]:
    """The SPLIT_BONUS ratio within SNAP_TOL of ratio (the closest one), or None."""
    fits = [f for f in SPLIT_BONUS if abs(ratio / float(f) - 1) < SNAP_TOL]
    return min(fits, key=lambda f: abs(ratio / float(f) - 1)) if fits else None


def classify_gap(prev_date: date, gap_date: date, prev_close: float, open_px: float) -> dict:
    """Decision for one logged gap: {"kind", "factor" (None = leave alone), "ratio"}."""
    ratio = open_px / prev_close
    if prev_close < MIN_PRICE:
        return dict(kind="tick noise (under Re 1), left", factor=None, ratio=ratio)
    if (gap_date - prev_date).days > MAX_CAL_DAYS:
        return dict(kind="after a trading gap (suspension?), left", factor=None, ratio=ratio)
    f = clean_fraction(ratio)
    if f is not None:
        return dict(kind=f"split/bonus {f.numerator}/{f.denominator}", factor=float(f), ratio=ratio)
    return dict(kind="demerger/other (value carried over)", factor=ratio, ratio=ratio)


def main() -> int:
    import conditions_grid_long as g
    import momentum_tuning as mt
    import pickle

    _, _, _, ranks = pickle.loads(mt.PANEL.read_bytes())
    uni = sorted({s for m, lst in ranks.items() for s in lst})
    st = g.Store(g.SNAP)
    acts = st.actions()
    overlay = {k: list(v) for k, v in acts.items()}
    rows = []
    for sym in uni:
        df, gaps = st.adjusted(sym)
        for x in gaps:
            i = int(df.index[df["date"] == pd.Timestamp(x["date"])][0])
            prev_c = float(df["raw_c"].iat[i - 1])
            open_px = float(df["o"].iat[i] / df["mult"].iat[i])
            d = classify_gap(df["date"].iat[i - 1].date(), x["date"], prev_c, open_px)
            rows.append(dict(sym=sym, ex=x["date"].isoformat(), prev_date=df["date"].iat[i - 1].date().isoformat(),
                             prev_close=prev_c, open=open_px, ratio=round(d["ratio"], 4), decision=d["kind"],
                             factor=None if d["factor"] is None else round(d["factor"], 6)))
            if d["factor"] is not None:
                overlay.setdefault(sym, []).append(dict(ex=x["date"].isoformat(), factor=d["factor"],
                                                        purpose=d["kind"], source="gap_inferred"))
    out = pd.DataFrame(rows)
    out.to_csv(OUT_CSV, index=False)
    inferred = {k: [a for a in v if a["source"] == "gap_inferred"] for k, v in overlay.items()}
    OUT_JSON.write_text(json.dumps({k: v for k, v in inferred.items() if v}, indent=0, sort_keys=True), encoding="utf-8")
    print(out.decision.str.split(" ").str[0].value_counts().to_string())
    print(f"{len(out)} gaps in {len(uni)} symbols; wrote {OUT_JSON.relative_to(ROOT)} and {OUT_CSV.relative_to(ROOT)}")
    return 0


def load_overlay() -> dict:
    """The snapshot's actions.json plus the inferred actions, for Store.adjusted(sym, actions)."""
    import conditions_grid_long as g
    acts = {k: list(v) for k, v in g.Store(g.SNAP).actions().items()}
    for k, v in json.loads(OUT_JSON.read_text(encoding="utf-8")).items():
        acts.setdefault(k, []).extend(v)
    return acts


if __name__ == "__main__":
    raise SystemExit(main())
