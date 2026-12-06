"""Probe how far back Fyers serves continuous front-month futures 5m bars (cont_flag=1).
No P&L. One week per year, NIFTY and BANKNIFTY."""
import sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from agent.main import load_config
from core.brokers import get_broker

FUTS = {"NIFTY": "NSE:NIFTY26DECFUT", "BANKNIFTY": "NSE:BANKNIFTY26DECFUT"}
b = get_broker(load_config("agent/config.yaml"))
if not b.connect():
    raise SystemExit("broker connect() failed -- refresh the Fyers token")
for name, sym in FUTS.items():
    for y in range(2019, 2027):
        frm = datetime(y, 6, 3, tzinfo=timezone.utc); to = datetime(y, 6, 10, tzinfo=timezone.utc)
        try:
            c = b.get_historical_data(sym, "5m", frm, to)
            nz = sum(1 for x in c if x.volume > 0)
            print(name, y, "bars", len(c), "vol>0", nz, "first", c[0].timestamp if c else None)
        except Exception as e:
            print(name, y, "ERR", str(e)[:150])
