"""ATR-VWAP forward log job, every trading day at 15:50 IST (docs/ORB_ATRVWAP_AGREEMENT_PREREG_2026-12-07.md).

Fetches the day's 5-minute NIFTY 50 / NIFTY BANK index bars and the continuous front-month future's 5-minute
volume from Fyers, plus ~6 months of daily index bars for ATR(14), computes the B0 signal and its entry ->
15:15 move (core/ops/atr_vwap_forward.py), and appends one record per index to
~/.quantos/atr_vwap_forward.jsonl. Writes ~/.quantos/atr_vwap_forward_latest.json for the watchdog.
A read, never an order. Idempotent: an index-day already logged is not written again.

    .venv/bin/python scripts/atr_vwap_forward.py [--date YYYY-MM-DD]
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.ops import atr_vwap_forward as F  # noqa: E402
from research.atr_vwap.engine import Bar  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
LOG = Path.home() / ".quantos" / "atr_vwap_forward.jsonl"
LATEST = Path.home() / ".quantos" / "atr_vwap_forward_latest.json"
INDEX = {"NIFTY": "NIFTY 50", "BANKNIFTY": "NIFTY BANK"}
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def fut_symbols(name: str, d: date) -> list[str]:
    """This month's and next month's futures; with cont_flag=1 either returns the continuous series."""
    out = []
    for k in (0, 1):
        y, m = d.year + (d.month - 1 + k) // 12, (d.month - 1 + k) % 12 + 1
        out.append(f"NSE:{name}{y % 100:02d}{MONTHS[m - 1]}FUT")
    return out


def fetch(broker, name: str, d: date) -> tuple[list[Bar], list[tuple[float, float, float]]]:
    day0 = datetime(d.year, d.month, d.day, 9, 0, tzinfo=IST)
    day1 = datetime(d.year, d.month, d.day, 15, 35, tzinfo=IST)
    idx = broker.get_historical_data(INDEX[name], "5m", day0, day1)
    vol = {}
    for sym in fut_symbols(name, d):
        try:
            fut = broker.get_historical_data(sym, "5m", day0, day1)
        except Exception:                                                  # noqa: BLE001
            continue
        if fut:
            vol = {c.timestamp.astimezone(IST).strftime("%H:%M"): float(c.volume) for c in fut}
            break
    bars = []
    for c in idx:
        t = c.timestamp.astimezone(IST)
        m = t.hour * 60 + t.minute - (9 * 60 + 15)
        if t.date() == d and 0 <= m <= 370:
            bars.append(Bar(m, c.open, c.high, c.low, c.close, vol.get(t.strftime("%H:%M"), 0.0)))
    bars.sort(key=lambda b: b.start)
    daily = broker.get_historical_data(INDEX[name], "1d", day0 - timedelta(days=200), day0 - timedelta(hours=1))
    prior = [(c.high, c.low, c.close) for c in sorted(daily, key=lambda c: c.timestamp)
             if c.timestamp.astimezone(IST).date() < d]
    return bars, prior


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", type=date.fromisoformat, default=None)
    a = ap.parse_args(argv)
    d = a.date or datetime.now(IST).date()
    from core.reference import is_trading_day
    if not is_trading_day(d):
        print(f"{d} is not a trading day: nothing logged")
        return 0
    from agent.main import load_config
    from core.brokers import get_broker
    broker = get_broker(load_config("agent/config.yaml"))
    if not broker.connect():
        print("broker connect() failed: refresh the Fyers token", file=sys.stderr)
        return 1
    recs = []
    for name in INDEX:
        bars, prior = fetch(broker, name, d)
        recs.append(F.record(name, d, bars, prior))
    new = F.append(LOG, recs)
    s = F.summary(F.read_log(LOG))
    LATEST.write_text(json.dumps(dict(session=d.isoformat(), records=recs, summary=s), default=str), encoding="utf-8")
    for r in recs:
        print(json.dumps(r))
    print(f"written {len(new)}; log: {s['signals']} signals over {s['days']} days")
    return 0


if __name__ == "__main__":
    sys.exit(main())
