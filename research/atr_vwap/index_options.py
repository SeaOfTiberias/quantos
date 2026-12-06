"""NIFTY / BANKNIFTY index options and futures from the NSE F&O bhavcopy zips (data_cache/nse_bhavcopy/raw),
for round B2 part 2 and the expiry-day skip (docs/ATR_30M_VWAP_PREREG_2026-12-06.md, revision 4).

Cache: data_cache/atr_vwap/idx_fo.pkl = {date: {index: Day}}. Keeps every listed expiry date, futures
settlements per expiry, and option settlements for monthly expiries within 70 days and strikes within 6% of
the near future."""
from __future__ import annotations

import csv
import io
import pickle
import sys
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data_cache/nse_bhavcopy/raw"
CACHE = ROOT / "data_cache/atr_vwap/idx_fo.pkl"
INDEX = {"NIFTY": "NIFTY", "BANKNIFTY": "BANKNIFTY"}


@dataclass
class Day:
    expiries: set = field(default_factory=set)              # every option expiry listed that day
    futs: dict = field(default_factory=dict)                # expiry -> settlement
    opts: dict = field(default_factory=dict)                # (expiry, strike, "CE"/"PE") -> settlement
    strikes: dict = field(default_factory=dict)             # expiry -> sorted strikes kept


def monthly_of(expiries) -> set:
    last = {}
    for x in expiries:
        k = (x.year, x.month)
        last[k] = max(last.get(k, x), x)
    return set(last.values())


def parse_day(text: str, d: date) -> dict[str, Day]:
    rd = csv.DictReader(io.StringIO(text))
    new = "TradDt" in (rd.fieldnames or [])
    rows = []
    for r in rd:
        if new:
            tp = r.get("FinInstrmTp")
            if tp not in ("IDO", "IDF"):
                continue
            sym = r["TckrSymb"].strip()
            if sym not in INDEX:
                continue
            x = date.fromisoformat(r["XpryDt"].strip())
            rows.append((sym, "F" if tp == "IDF" else "O", x, float(r["StrkPric"] or 0), (r["OptnTp"] or "").strip(),
                         float(r["SttlmPric"] or 0)))
        else:
            ins = (r.get("INSTRUMENT") or "").strip()
            if ins not in ("OPTIDX", "FUTIDX"):
                continue
            sym = r["SYMBOL"].strip()
            if sym not in INDEX:
                continue
            x = datetime.strptime(r["EXPIRY_DT"].strip(), "%d-%b-%Y").date()
            rows.append((sym, "F" if ins == "FUTIDX" else "O", x, float(r["STRIKE_PR"] or 0), r["OPTION_TYP"].strip(),
                         float(r["SETTLE_PR"] or 0)))
    out: dict[str, Day] = {}
    for sym in INDEX:
        mine = [r for r in rows if r[0] == sym]
        if not mine:
            continue
        day = Day()
        for _, kind, x, k, opt, st in mine:
            if kind == "F":
                day.futs[x] = st
            else:
                day.expiries.add(x)
        if not day.futs:
            continue
        near = day.futs[min(day.futs)]
        months = {x for x in monthly_of(day.expiries) if (x - d).days <= 70}
        for _, kind, x, k, opt, st in mine:
            if kind == "O" and x in months and abs(k / near - 1) < 0.06 and st > 0:
                day.opts[(x, k, opt)] = st
                day.strikes.setdefault(x, set()).add(k)
        day.strikes = {x: sorted(v) for x, v in day.strikes.items()}
        out[sym] = day
    return out


def build() -> dict:
    import zipfile
    data = {}
    files = sorted(RAW.glob("*.zip"))
    for i, p in enumerate(files):
        d = datetime.strptime(p.stem, "%Y%m%d").date()
        with zipfile.ZipFile(p) as zf:
            names = zf.namelist()
            text = zf.read(names[0]).decode("utf-8", errors="replace")
        data[d] = parse_day(text, d)
        if i % 200 == 0:
            print(i, d, {k: len(v.opts) for k, v in data[d].items()}, file=sys.stderr)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE, "wb") as f:
        pickle.dump(data, f)
    return data


def load() -> dict:
    if not CACHE.exists():
        return build()
    class _U(pickle.Unpickler):            # the cache may have been pickled with this module as __main__
        def find_class(self, module, name):
            if name == "Day":
                return Day
            return super().find_class(module, name)

    with open(CACHE, "rb") as f:
        return _U(f).load()


if __name__ == "__main__":
    build()
