"""ST-RSI forward paper job: every 3 minutes, 09:18-15:21 IST. Two books, each isolated from the other's failures:
  - round C pick, NIFTY (core/ops/st_rsi_paper.py has the rule; journal trades.jsonl);
  - round F, the user's Quantman 4-condition rule, NIFTY and BANKNIFTY, buy CE + sell PE legs
    (core/ops/st_rsi_f_paper.py; journal f_trades.jsonl, state f_state_<INDEX>_<date>.json).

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
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.ops import st_rsi_paper as P  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
DIR = Path.home() / ".quantos" / "st_rsi_paper"
LATEST = Path.home() / ".quantos" / "st_rsi_paper_latest.json"
SYM = "NSE:NIFTY50-INDEX"


def chain(client, expiry_epoch: str = "", sym: str = SYM) -> tuple[list, list[dict]]:
    from core.marketdata.option_chain_recorder import flatten, parse_expiries
    r = client.optionchain(data={"symbol": sym, "strikecount": 10, "timestamp": expiry_epoch})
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
    from agent.main import load_config
    from core.brokers import get_broker
    broker = get_broker(load_config("agent/config.yaml"))
    try:
        ok = broker.connect()
    except Exception as e:                                                 # noqa: BLE001
        note_down(DIR, now, f"broker connect raised {type(e).__name__}: {str(e)[:120]}")
        raise
    if not ok:
        note_down(DIR, now, "broker connect failed (Fyers token)")
        print("broker connect() failed: refresh the Fyers token", file=sys.stderr)
        return 1
    msgs, rc = {}, 0
    for name, fn in (("C NIFTY", lambda: run_c(broker, now, d)),
                     ("F NIFTY", lambda: run_f(broker, now, d, "NIFTY")),
                     ("F BANKNIFTY", lambda: run_f(broker, now, d, "BANKNIFTY"))):
        try:
            msgs[name] = fn()
        except Exception as e:                                             # noqa: BLE001
            msgs[name] = f"ERROR {type(e).__name__}: {str(e)[:160]}"
            rc = 1
    w = close_down(DIR, now, msgs)
    LATEST.write_text(json.dumps(dict(run=now.isoformat(), messages=msgs, ok=rc == 0), default=str), encoding="utf-8")
    if w:
        print(f"{now:%H:%M} down window closed: {w['from']}-{w['to']} ({w['minutes']} min), caught up on the missed bars")
    for k, v in msgs.items():
        print(f"{now:%H:%M} [{k}] {v}")
    return rc


# ─── down windows (user, 2026-12-24) ──────────────────────────────────────────
# A run that cannot reach the broker opens a window (down_open.json); the next run that gets through closes it into
# down_windows.jsonl with what the catch-up found. Each book's decide() walks every bar after its state's last_bar,
# so a signal that formed while the job was down is logged as missed on that run (missed.jsonl / f_missed.jsonl).
# A window still open from an earlier day is closed at that day's 15:30 with caught_up false.

def note_down(dirp: Path, now: datetime, reason: str) -> None:
    p = dirp / "down_open.json"
    if p.exists():
        w = json.loads(p.read_text(encoding="utf-8"))
        if w["date"] == now.date().isoformat():
            w["last_fail"], w["fails"] = now.strftime("%H:%M:%S"), w.get("fails", 1) + 1
            p.write_text(json.dumps(w), encoding="utf-8")
            return
        _append_window(dirp, w, "15:30:00", None)
    p.write_text(json.dumps(dict(date=now.date().isoformat(), **{"from": now.strftime("%H:%M:%S")},
                                 last_fail=now.strftime("%H:%M:%S"), fails=1, reason=reason)), encoding="utf-8")


def close_down(dirp: Path, now: datetime, msgs: dict) -> Optional[dict]:
    p = dirp / "down_open.json"
    if not p.exists():
        return None
    w = json.loads(p.read_text(encoding="utf-8"))
    if w["date"] != now.date().isoformat():
        rec = _append_window(dirp, w, "15:30:00", None)
    else:
        rec = _append_window(dirp, w, now.strftime("%H:%M:%S"), msgs)
    p.unlink()
    return rec


def _append_window(dirp: Path, w: dict, to: str, msgs: Optional[dict]) -> dict:
    t = lambda s: datetime.strptime(s, "%H:%M:%S")                          # noqa: E731
    rec = dict(date=w["date"], **{"from": w["from"], "to": to}, minutes=round((t(to) - t(w["from"])).total_seconds() / 60, 1),
               fails=w.get("fails", 1), reason=w.get("reason"), caught_up=msgs is not None,
               after=msgs or {})
    with open(dirp / "down_windows.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, default=str) + "\n")
    return rec


def log_missed(name: str, rec: dict) -> None:
    with open(DIR / name, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, default=str) + "\n")


def run_c(broker, now: datetime, d: date) -> str:
    sp = DIR / f"state_{d.isoformat()}.json"
    state = json.loads(sp.read_text()) if sp.exists() else P.new_state(d)
    t0 = datetime(d.year, d.month, d.day, 9, 0, tzinfo=IST)
    raw = broker.get_historical_data("NIFTY 50", "3m", t0 - timedelta(days=8), t0 + timedelta(hours=7))
    bars = sorted((P.Bar(c.timestamp.astimezone(IST).replace(tzinfo=None), c.open, c.high, c.low, c.close) for c in raw),
                  key=lambda b: b.start)
    daily = broker.get_historical_data("NIFTY 50", "1d", t0 - timedelta(days=60), t0 - timedelta(hours=1))
    prior = [(c.high, c.low, c.close) for c in sorted(daily, key=lambda c: c.timestamp) if c.timestamp.astimezone(IST).date() < d]
    if len(prior) < 15:
        raise RuntimeError("not enough daily bars for ATR(14)")
    prev_high, atr = prior[-1][0], P.wilder_atr(prior)

    act = P.decide(state, bars, prev_high, atr, now)
    msg = "no action"
    if act and act["action"] == "missed":
        state["traded"] = True                     # the backtest would have taken this as the day's one trade
        log_missed("missed.jsonl", dict(date=d.isoformat(), book="C NIFTY", seen_at=now.strftime("%H:%M:%S"), **act))
        msg = f"MISSED signal on the {act['bar']} bar ({act['late_min']} min late): not traded"
    elif act and act["action"] == "enter":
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
    return msg


def run_f(broker, now: datetime, d: date, index: str) -> str:
    """Round F book for one index: up to 5 decisions a run (catches up after a missed run)."""
    from core.marketdata.option_chain_recorder import flatten
    from core.ops import st_rsi_f_paper as F
    cfg = F.INDEX[index]
    sp = DIR / f"f_state_{index}_{d.isoformat()}.json"
    state = json.loads(sp.read_text()) if sp.exists() else F.new_state(d)
    t0 = datetime(d.year, d.month, d.day, 9, 0, tzinfo=IST)
    raw = broker.get_historical_data(cfg["hist"], "3m", t0 - timedelta(days=8), t0 + timedelta(hours=7))
    bars = sorted((F.Bar(c.timestamp.astimezone(IST).replace(tzinfo=None), c.open, c.high, c.low, c.close) for c in raw),
                  key=lambda b: b.start)
    daily = broker.get_historical_data(cfg["hist"], "1d", t0 - timedelta(days=15), t0 - timedelta(hours=1))
    prior = [(c.high, c.low, c.close) for c in sorted(daily, key=lambda c: c.timestamp) if c.timestamp.astimezone(IST).date() < d]
    if not prior:
        raise RuntimeError("no previous daily bar for R1")
    r1 = F.pivot_r1(*prior[-1])
    out = []
    for _ in range(5):
        act = F.decide(state, bars, r1, cfg["step"], now)
        if not act:
            break
        if act["action"] == "missed":
            # Too late to be the backtest's trade. Hold a ghost (no fills) until its exit, as the backtest would
            # have held it, so re-entries and the A/B numbering stay the same as in the test.
            state["n_trades"] += 1
            state["position"] = dict(ghost=True, date=d.isoformat(), n_in_day=state["n_trades"], signal_bar=act["bar"],
                                     late_min=act["late_min"], index=act["close"])
            log_missed("f_missed.jsonl", dict(date=d.isoformat(), index_name=index, n_in_day=state["n_trades"],
                                              seen_at=now.strftime("%H:%M:%S"), **{k: v for k, v in act.items() if k != "action"}))
            out.append(f"MISSED #{state['n_trades']} signal on the {act['bar']} bar ({act['late_min']} min late): not traded")
            continue
        if act["action"] == "exit" and state["position"].get("ghost"):
            out.append(f"missed signal #{state['position']['n_in_day']} would have exited ({act['reason']}) on the {act['bar']} bar")
            state["position"] = None
            state.pop("pending_exit", None)
            continue
        if act["action"] == "enter":
            exps, data = chain(broker._client, sym=cfg["chain"])
            x = P.current_week([e[0] for e in exps], d)
            epoch = next(e[1] for e in exps if e[0] == x)
            if x != exps[0][0]:
                exps, data = chain(broker._client, epoch, cfg["chain"])
            rows = flatten(data, index, x, "", datetime.now(timezone.utc))
            state["n_trades"] += 1
            legs = {}
            for right in F.LEGS:
                row = P.pick_row(rows, act["strike"], right)
                px, how = F.leg_fill(row or {}, right, opening=True)
                if px is not None:
                    legs[right] = dict(strike=int(float(row["strike"])), symbol=row.get("symbol"), entry_px=px, entry_how=how,
                                       entry_bid=row.get("bid"), entry_ask=row.get("ask"), entry_time=now.strftime("%H:%M:%S"))
            if not legs:
                out.append(f"signal {act['bar']} but no {act['strike']} quotes: no paper entry")
                continue
            state["position"] = dict(date=d.isoformat(), n_in_day=state["n_trades"], signal_bar=act["bar"], late_min=act["late_min"],
                                     index=act["close"], rsi=act["rsi"], bb_upper=act["bb_upper"], r1=act["r1"], strike=act["strike"],
                                     expiry=x.isoformat(), expiry_epoch=epoch, legs=legs)
            out.append(f"ENTER #{state['n_trades']} {x} " + ", ".join(f"{r} {l['strike']} {F.LEGS[r]} {l['entry_px']} ({l['entry_how']})"
                                                                      for r, l in legs.items()) + f"; index {act['close']}")
        else:
            pos = state["position"]
            exps, data = chain(broker._client, pos["expiry_epoch"], cfg["chain"])
            rows = flatten(data, index, date.fromisoformat(pos["expiry"]), "", datetime.now(timezone.utc))
            for right in list(pos["legs"]):
                row = P.pick_row(rows, pos["legs"][right]["strike"], right)
                px, how = F.leg_fill(row or {}, right, opening=False)
                if px is None:
                    continue
                tr = F.close_leg(index, pos, right, px, how, act, now)
                with open(DIR / "f_trades.jsonl", "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(tr) + "\n")
                del pos["legs"][right]
                out.append(f"EXIT {right} ({act['reason']}) at {px} ({how}); net {tr['net_pts']:+.2f} pts = Rs {tr['net_rs_lot']:+,.0f}/lot")
            if pos["legs"]:
                state["pending_exit"] = act
                out.append(f"exit ({act['reason']}) due, no quote for {list(pos['legs'])}: retry next run")
                break
            state["position"] = None
            state.pop("pending_exit", None)
    sp.write_text(json.dumps(state, default=str), encoding="utf-8")
    return "; ".join(out) or "no action"


if __name__ == "__main__":
    sys.exit(main())
