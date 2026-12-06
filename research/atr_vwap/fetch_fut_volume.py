"""Fetch continuous front-month futures 5m bars (cont_flag=1) for NIFTY and BANKNIFTY,
2019-01-01 .. 2026-12-01, in 90-day chunks, throttled; retries on Fyers rate limit (-360).
Writes data_cache/futvol_5m/<NAME>.csv (ts_ist,open,high,low,close,volume). No P&L.
Run where a live Fyers token exists (the VM): .venv/bin/python research/atr_vwap/fetch_fut_volume.py"""
import csv, sys, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]) if "__file__" in globals() else ".")
import logging; logging.disable(logging.INFO)
from agent.main import load_config
from core.brokers import get_broker

FUTS = {"NIFTY": "NSE:NIFTY26DECFUT", "BANKNIFTY": "NSE:BANKNIFTY26DECFUT"}
IST = timezone(timedelta(hours=5, minutes=30))
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "data_cache/futvol_5m")
OUT.mkdir(parents=True, exist_ok=True)
b = get_broker(load_config("agent/config.yaml"))
if not b.connect():
    raise SystemExit("broker connect() failed")
for name, sym in FUTS.items():
    rows = {}
    s = datetime(2019, 1, 1, tzinfo=timezone.utc); end = datetime(2026, 12, 1, tzinfo=timezone.utc)
    while s < end:
        e = min(s + timedelta(days=90), end)
        for attempt in range(8):
            try:
                for c in b.get_historical_data(sym, "5m", s, e):
                    rows[c.timestamp] = c
                break
            except Exception as ex:
                wait = 70 if "-360" in str(ex) else 5
                print(name, s.date(), "retry", attempt, str(ex)[:60], file=sys.stderr); time.sleep(wait)
        else:
            raise SystemExit(f"{name} {s.date()} failed")
        time.sleep(2.0)
        s = e
    with (OUT / f"{name}.csv").open("w", newline="") as f:
        w = csv.writer(f); w.writerow(["ts_ist", "open", "high", "low", "close", "volume"])
        for t in sorted(rows):
            c = rows[t]
            w.writerow([t.astimezone(IST).strftime("%Y-%m-%d %H:%M"), c.open, c.high, c.low, c.close, c.volume])
    print(name, len(rows), "bars", file=sys.stderr)
