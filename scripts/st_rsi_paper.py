"""ST-RSI NIFTY forward paper job: every 3 minutes, 09:18-15:18 IST (core/ops/st_rsi_paper.py has the rule).

Each run: today's state from ~/.quantos/st_rsi_paper/state_<date>.json; 3-minute NIFTY 50 bars for the last
~8 days (warm indicators) and daily bars for D-1 high and ATR(14), from Fyers; one decision; on an entry or
exit, the current-week option chain from Fyers for a live bid/ask paper fill. Closed trades are appended to
~/.quantos/st_rsi_paper/trades.jsonl; ~/.quantos/st_rsi_paper_latest.json is written every run (watchdog).
A paper record only: no order, no broker order call, no model.

    .venv/bin/python scripts/st_rsi_paper.py [--now "YYYY-MM-DD HH:MM"]   # --now only for a dry replay
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.ops import st_rsi_paper as P  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
DIR = Path.home() / ".quantos" / "st_rsi_paper"
LATEST = Path.home() / ".quantos" / "st_rsi_paper_latest.json"
SYM = "NSE:NIFTY50-INDEX"


def chain(client, expiry_epoch: str = "") -> tuple[list, list[dict]]:
    from core.marketdata.option_chain_recorder import flatten, parse_expiries
    r = client.optionchain(data={"symbol": SYM, "strikecount": 10, "timestamp": expiry_epoch})
    if r.get("code") != 200:
        raise RuntimeError(f"optionchain failed: {r.get('message')}")
    data = r.get("data", {})
    return parse_expiries(data), data


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--now", default=None)
    a = ap.parse_args(argv)
    now = datetime.strptime(a.now, "%Y-%m-%d %H:%M") if a.now else datetime.now(IST).replace(tzinfo=None)
    d = now.date()
    from core.reference import is_trading_day
    if not is_trading_day(d):
        print(f"{d} is not a trading day")
        return 0
    DIR.mkdir(parents=True, exist_ok=True)
    sp = DIR / f"state_{d.isoformat()}.json"
    state = json.loads(sp.read_text()) if sp.exists() else P.new_state(d)

    from agent.main import load_config
    from core.brokers import get_broker
    broker = get_broker(load_config("agent/config.yaml"))
    if not broker.connect():
        print("broker connect() failed: refresh the Fyers token", file=sys.stderr)
        return 1
    t0 = datetime(d.year, d.month, d.day, 9, 0, tzinfo=IST)
    raw = broker.get_historical_data("NIFTY 50", "3m", t0 - timedelta(days=8), t0 + timedelta(hours=7))
    bars = sorted((P.Bar(c.timestamp.astimezone(IST).replace(tzinfo=None), c.open, c.high, c.low, c.close) for c in raw),
                  key=lambda b: b.start)
    daily = broker.get_historical_data("NIFTY 50", "1d", t0 - timedelta(days=60), t0 - timedelta(hours=1))
    prior = [(c.high, c.low, c.close) for c in sorted(daily, key=lambda c: c.timestamp) if c.timestamp.astimezone(IST).date() < d]
    if len(prior) < 15:
        print("not enough daily bars for ATR(14)", file=sys.stderr)
        return 1
    prev_high, atr = prior[-1][0], P.wilder_atr(prior)

    act = P.decide(state, bars, prev_high, atr, now)
    msg = "no action"
    if act and act["action"] == "enter":
        exps, data = chain(broker._client)
        x = P.current_week([e[0] for e in exps], d)
        epoch = next(e[1] for e in exps if e[0] == x)
        if x != exps[0][0]:
            exps, data = chain(broker._client, epoch)
        from core.marketdata.option_chain_recorder import flatten
        row = P.pick_row(flatten(data, "NIFTY", x, "", datetime.now(timezone.utc)), act["strike"])
        px, how = P.fill(row or {}, "buy")
        if px is None:
            msg = f"signal at {act['bar']} but no CE {act['strike']} quote: no paper entry"
            state["traded"] = True
        else:
            state["position"] = dict(date=d.isoformat(), signal_bar=act["bar"], late_min=act["late_min"], index=act["close"],
                                     rsi=act["rsi"], stop=act["stop"], prev_high=prev_high, atr=round(atr, 2),
                                     strike=int(float(row["strike"])), symbol=row.get("symbol"), expiry=x.isoformat(),
                                     expiry_epoch=epoch, entry_time=now.strftime("%H:%M:%S"), entry_px=px, entry_how=how,
                                     entry_bid=row.get("bid"), entry_ask=row.get("ask"))
            state["traded"] = True
            msg = f"ENTER CE {state['position']['strike']} {x} at {px} ({how}); index {act['close']}, stop {act['stop']}"
    elif act and act["action"] == "exit":
        pos = state["position"]
        exps, data = chain(broker._client, pos["expiry_epoch"])
        from core.marketdata.option_chain_recorder import flatten
        row = P.pick_row(flatten(data, "NIFTY", date.fromisoformat(pos["expiry"]), "", datetime.now(timezone.utc)), pos["strike"])
        px, how = P.fill(row or {}, "sell")
        if px is None:
            state["pending_exit"] = act
            msg = f"exit ({act['reason']}) due but no quote: retry next run"
        else:
            tr = P.close_trade(pos, px, how, act, now)
            with open(DIR / "trades.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps(tr) + "\n")
            state["position"] = None
            state.pop("pending_exit", None)
            msg = f"EXIT ({act['reason']}) at {px} ({how}); net {tr['net_pts']:+.2f} pts = Rs {tr['net_rs_lot']:+,.0f}/lot"
    sp.write_text(json.dumps(state, default=str), encoding="utf-8")
    LATEST.write_text(json.dumps(dict(run=now.isoformat(), state=state, message=msg), default=str), encoding="utf-8")
    print(f"{now:%H:%M} {msg}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
