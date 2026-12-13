"""Nightly refresh of the Strategy Builder data store (data_cache/builder/), pure parts.

The script scripts/builder_refresh.py does the I/O: NSE F&O bhavcopy (listed expiries, front future per day),
Fyers index 3m/5m bars and front-month futures 5m bars, then (best effort) Breeze option prices for the presets.
Everything here is deterministic and unit-tested; nothing computes P&L."""
from __future__ import annotations

import csv
import json
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable

IST = timezone(timedelta(hours=5, minutes=30))
MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
HIST = {"NIFTY": "NIFTY 50", "BANKNIFTY": "NIFTY BANK"}       # Fyers index names (core/brokers/fyers.py map)


def fut_symbol(name: str, expiry: date) -> str:
    """Fyers monthly futures symbol, e.g. NSE:NIFTY26DECFUT."""
    return f"NSE:{name}{expiry:%y}{MON[expiry.month - 1]}FUT"


def last_ts(path: Path) -> datetime | None:
    """The last bar time in a ts_ist CSV (naive IST), or None for a missing/empty file."""
    if not Path(path).exists():
        return None
    last = None
    with open(path, encoding="utf-8") as f:
        for r in csv.reader(f):
            if r and r[0] != "ts_ist":
                last = r[0]
    return datetime.strptime(last, "%Y-%m-%d %H:%M") if last else None


def candle_rows(candles: Iterable, volume: bool) -> list[list]:
    """OHLCV objects -> CSV rows [ts_ist, o, h, l, c(, v)]; timestamps are converted to IST minutes."""
    out = []
    for c in candles:
        t = c.timestamp if c.timestamp.tzinfo else c.timestamp.replace(tzinfo=timezone.utc)
        row = [t.astimezone(IST).strftime("%Y-%m-%d %H:%M"), c.open, c.high, c.low, c.close]
        out.append(row + [c.volume] if volume else row)
    return out


def merge_bars(path: Path, rows: list[list], header: list[str]) -> int:
    """Upsert rows by timestamp into the CSV, sorted; atomic replace so a running job never reads half a file.
    Returns the number of new timestamps."""
    path = Path(path)
    have: dict[str, list] = {}
    if path.exists():
        with open(path, encoding="utf-8", newline="") as f:
            for r in csv.reader(f):
                if r and r[0] != "ts_ist":
                    have[r[0]] = r
    before = len(have)
    for r in rows:
        have[r[0]] = [str(x) for x in r]
    tmp = path.with_suffix(".tmp")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        for k in sorted(have):
            w.writerow(have[k])
    os.replace(tmp, path)
    return len(have) - before


def days_between(first: date, last: date) -> list[date]:
    """Weekdays first..last inclusive (holidays drop out where NSE has no bhavcopy)."""
    out, d = [], first
    while d <= last:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def futures_plan(front: dict[date, dict[str, date]], name: str) -> list[tuple[date, date, date]]:
    """{day: {index: front future expiry}} -> [(expiry, first day, last day)] for one index, in date order."""
    spans: dict[date, list[date]] = {}
    for d in sorted(front):
        x = front[d].get(name)
        if x:
            spans.setdefault(x, []).append(d)
    return [(x, ds[0], ds[-1]) for x, ds in sorted(spans.items(), key=lambda kv: kv[1][0])]


def merge_expiries(path: Path, new: dict[date, dict[str, Iterable[date]]]) -> int:
    """Add {day: {index: listed option expiries}} to expiries.json (atomic). Returns days added."""
    path = Path(path)
    raw = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    before = len(raw)
    for d, v in new.items():
        raw[d.isoformat()] = {n: sorted(x.isoformat() for x in xs) for n, xs in v.items()}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(sorted(raw.items())), separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, path)
    return len(raw) - before


def last_expiry_day(path: Path) -> date | None:
    path = Path(path)
    if not path.exists():
        return None
    raw = json.loads(path.read_text(encoding="utf-8"))
    return date.fromisoformat(max(raw)) if raw else None
