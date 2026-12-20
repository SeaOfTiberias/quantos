"""Intraday funnel: the Breeze request list for step 3 (real trades + the graded timing placebo).

For every (stock, day, side) with a trigger in data_cache/intraday_funnel/triggers.csv: the monthly expiry >= D+3
from D-1's bhavcopy (the symbol as printed then), and every listed strike of the trade's right that any entry in
09:30-13:30 could need: from the first strike at/beyond the window's low (long) out to 1.5 ATR beyond its high
(mirrored for a short). That covers the real entry and every same-session placebo entry. Unadjusted prices
(the stores' adjusted prices x raw_c/c of D-1).

    QUANTOS_L1_STORE=data_cache/l1_store_vm python -m research.intraday_funnel.request_list
      -> data_cache/intraday_funnel/full_requests.csv (copy to the VM as ~/.quantos/research_cache/if_full_requests.csv)
"""
from __future__ import annotations

import csv
from collections import defaultdict
from datetime import date, datetime

import pandas as pd

from research.intraday_funnel import engine as E
from research.intraday_funnel.worked import FO_RAW, OUT, listed_name


def main() -> int:
    from core.fno import bhavcopy_options as bo
    from core.market_map.l1_store import Store, default_root
    from core.market_map.m5_store import M5Store
    st = Store(default_root())
    m5 = M5Store(st.root)
    tr = pd.read_csv(OUT / "triggers.csv")
    keys = tr.groupby(["sym", "day", "side"]).agg(atr=("atr", "first"), raw_f=("raw_f", "first")).reset_index()
    # the 09:30-13:30 range of each stock-day (bars closing 09:30..13:30 start 09:25..13:25)
    rng = {}
    for sym, g in keys.groupby("sym"):
        a, _ = st.adjusted(sym)
        df = m5.adjusted(sym, a, st.actions().get(sym, []))
        if df is None or not len(df):
            continue
        hm = df["dt"].dt.hour * 100 + df["dt"].dt.minute
        df = df[(hm >= 925) & (hm <= 1325)]
        df = df.assign(d=df["dt"].dt.date.astype(str))
        days = set(g.day)
        sub = df[df["d"].isin(days)].groupby("d").agg(lo=("l", "min"), hi=("h", "max"))
        for d, r in sub.iterrows():
            rng[(sym, d)] = (float(r.lo), float(r.hi))
    zips = sorted(FO_RAW.glob("*.zip"))
    stems = [p.stem for p in zips]
    out, missing, no_exp = set(), 0, 0
    for day, g in keys.groupby("day"):
        D = date.fromisoformat(day)
        prev = [p for p, s in zip(zips, stems) if s < D.strftime("%Y%m%d")]
        if not prev:
            missing += len(g)
            continue
        text = bo.read_zip_text(prev[-1].read_bytes())
        bday = datetime.strptime(prev[-1].stem, "%Y%m%d").date()
        names = {s: listed_name(s, bday, text) for s in set(g.sym)}
        rows = bo.parse_csv(text, bday, set(names.values()))
        by = defaultdict(list)
        for r in rows:
            by[r.symbol].append(r)
        for r in g.itertuples():
            lohi = rng.get((r.sym, day))
            if not lohi:
                missing += 1
                continue
            sr = by.get(names[r.sym], [])
            x = E.monthly_expiry([q.expiry for q in sr], D)
            if not x:
                no_exp += 1
                continue
            right = "CE" if r.side == "long" else "PE"
            lo, hi = lohi[0] * r.raw_f, lohi[1] * r.raw_f
            a = 1.5 * r.atr * r.raw_f
            ks = sorted({q.strike for q in sr if q.expiry == x and q.opt == right})
            if r.side == "long":
                first = next((k for k in ks if k >= lo), None)
                want = [k for k in ks if first is not None and first <= k <= hi + a]
            else:
                first = next((k for k in reversed(ks) if k <= hi), None)
                want = [k for k in ks if first is not None and lo - a <= k <= first]
            for k in want:
                out.add((r.sym, day, x.isoformat(), k, right))
    OUT.mkdir(parents=True, exist_ok=True)
    rows = sorted(out, key=lambda t: (t[1], t[0], t[3]))
    with open(OUT / "full_requests.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["sym", "day", "expiry", "strike", "right"])
        w.writerows(rows)
    print(f"{len(keys)} stock-day-sides, {len(rows)} requests ({len(rows) / len(keys):.1f} each); "
          f"no 5-minute range {missing}, no expiry {no_exp}; ~{len(rows) / 25 / 60:.1f} h at 25/min")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
