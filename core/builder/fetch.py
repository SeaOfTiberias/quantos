"""Fetch missing option contract-days from ICICI Breeze into the builder store (read-only history; never an order).

Runs on the VM (Breeze answers only the registered static IP) with that day's ICICI Direct session.
About 1 contract a second; a strike with no rows is retried one step up and down; stops on a rate/cap error."""
from __future__ import annotations

import time
from typing import Callable, Optional

from core.builder.store import OptionStore

CODE = {"NIFTY": "NIFTY", "BANKNIFTY": "CNXBAN"}
STEP = {"NIFTY": 50, "BANKNIFTY": 100}


class RateLimited(RuntimeError):
    pass


def _get(b, n, day, exp, k, right):
    for _ in range(3):
        try:
            r = b.get_historical_data_v2(interval="1minute", from_date=f"{day}T09:15:00.000Z", to_date=f"{day}T15:30:00.000Z",
                                         stock_code=CODE[n], exchange_code="NFO", product_type="options",
                                         expiry_date=f"{exp}T07:00:00.000Z", right="call" if right == "CE" else "put",
                                         strike_price=str(k))
        except Exception as e:                                             # noqa: BLE001
            r = {"Status": None, "Error": f"{type(e).__name__}: {e}"}
        time.sleep(0.65)
        err = str(r.get("Error") or "")
        if r.get("Status") == 200:
            return r.get("Success") or []
        if "limit" in err.lower() or "exceed" in err.lower():
            raise RateLimited(err[:200])
        time.sleep(3)
    return None


def fetch(keys: list, store: OptionStore, progress: Optional[Callable[[int, int], None]] = None, breeze=None) -> int:
    """Fetch every key not already stored; returns how many were written (empty results are stored too)."""
    if breeze is None:
        from agent.auth import breeze_auth as BA
        BA.silence_breeze_logs()
        breeze = BA.connect()
    todo = [k for k in keys if k not in store]
    done = 0
    for j, (n, day, exp, k0, right) in enumerate(todo):
        got, used = None, None
        for k in (k0, k0 + STEP[n], k0 - STEP[n]):
            rows = _get(breeze, n, day, exp, k, right)
            if rows:
                got, used = rows, k
                break
        bars = [[x["datetime"][11:16], x["open"], x["high"], x["low"], x["close"], x.get("volume")] for x in (got or [])]
        store.put((n, day, exp, k0, right), used, bars)
        done += 1
        if done % 20 == 0:
            store.commit()
        if progress:
            progress(j + 1, len(todo))
    store.commit()
    return done
