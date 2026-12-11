#!/usr/bin/env python3
"""
QuantOS — level alerts for ONE bought option at ICICI Direct (alerts only, never an order)
──────────────────────────────────────────────────────────────────────────────────────────
Fills the gap the spread watcher leaves: it manages two-leg spreads, the position manager
futures; a single bought option had nothing watching it (2026-12-08).

Levels are on the UNDERLYING (cash price), set by the user:
  emergency   touch at or below -> "exit now" alert (once)
  target      touch at or above -> "take the profit" alert (once)
  close stop  15:20 IST check, once a day: below -> "exit before 15:30", else a HOLD line
  time stop   first pass on or after the date -> "time's up" alert (once)
The option's bid/ask/LTP rides along in every message. When the option leaves the account
it says so and stops. Sent alerts persist in ~/.quantos/option_alerts_<CODE>.json, so a
restart repeats nothing. Market hours only (09:15-15:31 IST, Mon-Fri); sleeps otherwise.

    python scripts/option_level_alerts.py --code XYZ --strike 100 --right call \\
        --expiry 2026-12-29 --close-stop 98 --emergency 95 --target 110 --time-stop 2026-12-22
    ... --once     # one pass, print, no Telegram, no state written
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

CLOSE_CHECK_AT = (15, 20)
PRICES_EVERY_S, POSITIONS_EVERY_S = 60, 120   # ICICI caps calls per day: this runs beside the spread watcher
ALERT_AFTER_FAIL_S = 180          # one dropped ICICI call is routine: warn only when it lasts
LOG_EVERY_S = 300


@dataclass(frozen=True)
class Levels:
    close_stop: float
    emergency:  float
    target:     float
    time_stop:  Optional[date] = None


def check(lv: Levels, spot: float, now: datetime, sent: set) -> list[tuple[str, str]]:
    """Pure: (key, text) alerts due at this spot price and IST time, each key once.
    The caller adds the keys to `sent`."""
    out = []
    today = now.date().isoformat()
    if spot <= lv.emergency and "emergency" not in sent:
        out.append(("emergency", f"🚨 EMERGENCY: stock {spot:g} touched {lv.emergency:g} -- exit now, don't wait for the close"))
    if spot >= lv.target and "target" not in sent:
        out.append(("target", f"🎯 TARGET: stock {spot:g} reached {lv.target:g} -- take the profit"))
    if lv.time_stop and now.date() >= lv.time_stop and "time" not in sent:
        out.append(("time", f"⏰ TIME: {lv.time_stop.isoformat()} reached -- time decay speeds up from here, plan the exit"))
    if (now.hour, now.minute) >= CLOSE_CHECK_AT and f"close-{today}" not in sent:
        if spot < lv.close_stop:
            out.append((f"close-{today}", f"🔴 CLOSE: stock {spot:g} is below the daily-close stop {lv.close_stop:g} "
                                          "near the close -- exit before 15:30"))
        else:
            out.append((f"close-{today}", f"🟢 HOLD: stock {spot:g} above the daily-close stop {lv.close_stop:g}; "
                                          f"emergency {lv.emergency:g}, target {lv.target:g}"))
    return out


def in_session(now: datetime) -> bool:
    return now.weekday() < 5 and (9, 15) <= (now.hour, now.minute) <= (15, 31)


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--code", required=True, help="ICICI stock code, e.g. TECMAH")
    ap.add_argument("--strike", type=float, required=True)
    ap.add_argument("--right", choices=["call", "put"], required=True)
    ap.add_argument("--expiry", type=date.fromisoformat, required=True)
    ap.add_argument("--close-stop", type=float, required=True)
    ap.add_argument("--emergency", type=float, required=True)
    ap.add_argument("--target", type=float, required=True)
    ap.add_argument("--time-stop", type=date.fromisoformat)
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args(argv)

    from agent.auth import breeze_auth
    from scripts.run_spread_watcher import Notifier, now_ist, option_quote, read_legs, stock_price

    lv = Levels(a.close_stop, a.emergency, a.target, a.time_stop)
    notify = Notifier(enabled=not a.once)
    state_path = Path.home() / ".quantos" / f"option_alerts_{a.code}.json"
    try:
        sent = set(json.loads(state_path.read_text()))
    except (OSError, ValueError):
        sent = set()

    def mine(legs):
        return next((l for l in legs if l.stock_code == a.code and l.expiry == a.expiry and l.right == a.right
                     and abs(l.strike - a.strike) < 1e-6 and l.qty > 0), None)

    name = f"{a.code} {a.strike:g} {'CE' if a.right == 'call' else 'PE'} {a.expiry:%d-%b}"
    client, last_pos, leg, session_alert_at = None, -1e9, None, -1e9
    failing_since, last_log = None, -1e9
    while True:
        now = now_ist()
        if not a.once and not in_session(now):
            time.sleep(60)
            continue
        try:
            if client is None:
                client = breeze_auth.connect()
            if time.monotonic() - last_pos >= POSITIONS_EVERY_S:
                last_pos = time.monotonic()
                leg = mine(read_legs(client))
                if leg is None:
                    notify.send(f"✅ {name} is no longer open -- level alerts stop.")
                    time.sleep(3)
                    return 0
                if "start" not in sent:
                    sent.add("start")
                    notify.send(f"👀 Watching {name} ×{leg.qty} @ {leg.avg_price:g} (alerts only, no orders): "
                                f"stock daily-close stop {lv.close_stop:g}, emergency {lv.emergency:g}, "
                                f"target {lv.target:g}" + (f", time stop {lv.time_stop:%d %b}" if lv.time_stop else ""))
            spot = stock_price(client, a.code)
            bid, ask, ltp = option_quote(client, leg)
            for key, text in check(lv, spot, now, sent):
                sent.add(key)
                notify.send(f"{text} · {name} bid {bid:g} / ask {ask:g} (LTP {ltp:g}).")
            failing_since = None
            if a.once or time.monotonic() - last_log >= LOG_EVERY_S:
                last_log = time.monotonic()
                print(f"[{now:%H:%M:%S}] {name} ×{leg.qty} @ {leg.avg_price:g} · stock {spot:g} · "
                      f"option bid {bid:g} ask {ask:g} LTP {ltp:g} · sent {sorted(sent)}", flush=True)
            if a.once:
                return 0
            state_path.write_text(json.dumps(sorted(sent)))
        except Exception as e:
            client = None
            print(f"[{now:%H:%M:%S}] Breeze call failed ({e}); reconnecting next pass.", flush=True)
            failing_since = failing_since or time.monotonic()
            if (time.monotonic() - failing_since >= ALERT_AFTER_FAIL_S
                    and time.monotonic() - session_alert_at >= 3600):
                session_alert_at = time.monotonic()
                notify.send(f"⚠️ {name} level alerts can't reach ICICI Direct ({str(e)[:120]}). "
                            "Log in from the cockpit; I'll pick the session up by myself.")
            if a.once:
                return 1
        time.sleep(PRICES_EVERY_S)


if __name__ == "__main__":
    sys.exit(main())
