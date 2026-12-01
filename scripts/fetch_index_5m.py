#!/usr/bin/env python3
"""
QuantOS: 5-minute NIFTY 50 and NIFTY BANK index bars from Fyers, for the intraday level-plan
test (2026-12-01). Read-only. 99-day chunks (the API's intraday limit is 100 days), 0.6 s apart.
Writes data_cache/index_5m/{NIFTY,BANKNIFTY}.csv (ts_ist, open, high, low, close). Public data.

    .venv/bin/python scripts/fetch_index_5m.py --from 2019-01-01 --to 2026-11-30
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

INDICES = {"NIFTY": "NSE:NIFTY50-INDEX", "BANKNIFTY": "NSE:NIFTYBANK-INDEX"}
OUT = Path("data_cache/index_5m")
IST = timezone(timedelta(hours=5, minutes=30))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", default="2019-01-01")
    ap.add_argument("--to", dest="end", default=date.today().isoformat())
    a = ap.parse_args(argv)
    import yaml
    from core.brokers import FyersBroker
    b = FyersBroker(yaml.safe_load(Path("agent/config.yaml").read_text()))
    b.connect()
    OUT.mkdir(parents=True, exist_ok=True)
    start, end = date.fromisoformat(a.start), date.fromisoformat(a.end)
    for name, sym in INDICES.items():
        rows, d = {}, start
        while d <= end:
            e = min(end, d + timedelta(days=98))
            r = b._client.history(data={"symbol": sym, "resolution": "5", "date_format": "1",
                                        "range_from": d.isoformat(), "range_to": e.isoformat(), "cont_flag": "1"})
            if r.get("code") != 200 and r.get("s") != "no_data":
                raise SystemExit(f"{name} {d}..{e}: code {r.get('code')} {r.get('message')}")
            for c in r.get("candles", []):
                rows[c[0]] = (datetime.fromtimestamp(c[0], tz=IST).strftime("%Y-%m-%d %H:%M"), c[1], c[2], c[3], c[4])
            d = e + timedelta(days=1)
            time.sleep(0.6)
        path = OUT / f"{name}.csv"
        with path.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["ts_ist", "open", "high", "low", "close"])
            for k in sorted(rows):
                w.writerow(rows[k])
        print(f"{name}: {len(rows)} bars, {rows[min(rows)][0] if rows else '-'} .. {rows[max(rows)][0] if rows else '-'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
