#!/usr/bin/env python3
"""
F&O stock list per month, 2010-01 .. 2019-02, from NSE's public F&O bhavcopy archive
(first trading day of each month; stock futures = FUTSTK symbols).
Later months come from data_cache/nse_bhavcopy/raw (2019-02 on).

    python scripts/fetch_fo_lists_history.py    # writes data_cache/fo_lists/fo_by_month.json
"""
from __future__ import annotations

import csv
import io
import json
import time
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

OUT = Path("data_cache/fo_lists")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120", "Referer": "https://www.nseindia.com/"}


def trading_days() -> list[pd.Timestamp]:
    d = pd.read_csv("data_cache/l1_store/bars/RELIANCE.csv", usecols=["date"], parse_dates=["date"])["date"]
    return list(d[(d >= "2010-01-01") & (d < "2019-03-01")])


def fetch(day: pd.Timestamp) -> set[str] | None:
    mon = day.strftime("%b").upper()
    url = (f"https://archives.nseindia.com/content/historical/DERIVATIVES/{day:%Y}/{mon}/"
           f"fo{day:%d}{mon}{day:%Y}bhav.csv.zip")
    for k in range(3):
        try:
            raw = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
            z = zipfile.ZipFile(io.BytesIO(raw))
            txt = z.read(z.namelist()[0]).decode("utf8", "replace")
            return {r["SYMBOL"].strip() for r in csv.DictReader(io.StringIO(txt)) if r.get("INSTRUMENT", "").strip() == "FUTSTK"}
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(3 * (k + 1))
        except Exception:
            time.sleep(3 * (k + 1))
    return None


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "fo_by_month.json"
    out = json.loads(p.read_text()) if p.exists() else {}
    days = trading_days()
    by_month: dict[str, list] = {}
    for d in days:
        by_month.setdefault(d.strftime("%Y-%m"), []).append(d)
    for ym, ds in sorted(by_month.items()):
        if ym in out:
            continue
        for d in ds[:4]:                       # first trading day; step forward if the file is missing
            s = fetch(d)
            if s:
                out[ym] = {"date": str(d.date()), "symbols": sorted(s)}
                break
        print(ym, out.get(ym, {}).get("date"), len(out.get(ym, {}).get("symbols", [])), flush=True)
        p.write_text(json.dumps(out))
        time.sleep(0.5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
