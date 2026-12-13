"""Nightly refresh of the Strategy Builder data store on the VM (user, 2026-12-13). Read-only data; never an order.

    .venv/bin/python scripts/builder_refresh.py            # timer quantos-builder-refresh, weekdays 19:45 IST

1. NSE F&O bhavcopy for each weekday since the store's end: listed option expiries (expiries.json) and the
   front-month future per day. A day without a bhavcopy (holiday, or not published yet) is skipped and picked
   up the next night.
2. Fyers bars up to the last bhavcopy day: index 3m and 5m ("NIFTY 50", "NIFTY BANK") and futures 5m with
   volume, fetched as the original file was built: the nearest live contract (NSE:<INDEX><YY><MON>FUT, expiry
   after today) with Fyers' continuous flag, which returns the then-front contract for past days (checked
   2026-12-13: Nov-20 bars identical to the stored ones; an expired symbol is refused by Fyers). Bars are
   written before expiries.json, because the expiries define where a run ends.
3. Best effort: Breeze 1-minute option prices for the presets' missing contract-days (at most PREFETCH_CAP),
   only if today's ICICI Direct session exists. Without it the presets still run; a new contract waits for
   "Fetch and run".
Writes ~/.quantos/builder_refresh_latest.json; exits 1 on a failure, so the job watchdog flags it."""
from __future__ import annotations

import io
import json
import os
import sys
import time
import traceback
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.builder import refresh as R  # noqa: E402
from core.builder.store import BDIR  # noqa: E402

NAMES = ("NIFTY", "BANKNIFTY")
PREFETCH_CAP = 300
CHUNK_DAYS = 60                     # Fyers intraday history: at most 100 days a request


def home() -> Path:
    return Path(os.environ.get("QUANTOS_HOME_DIR") or Path.home() / ".quantos")


def bhavcopy(days: list[date], log: list) -> tuple[dict, dict]:
    """-> ({day: {index: option expiries}}, {day: {index: listed future expiries, sorted}})."""
    from core.options.vrp.bhavcopy import BhavcopyNotAvailable, fetch_raw
    from research.atr_vwap.index_options import parse_day
    exps, front = {}, {}
    for d in days:
        try:
            raw = fetch_raw(d, ROOT / "data_cache/nse_bhavcopy/raw")
        except BhavcopyNotAvailable:
            continue
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            text = zf.read(zf.namelist()[0]).decode("utf-8", errors="replace")
        parsed = parse_day(text, d)
        if not all(n in parsed for n in NAMES):
            log.append(f"{d}: bhavcopy lacks an index, skipped")
            continue
        exps[d] = {n: parsed[n].expiries for n in NAMES}
        front[d] = {n: sorted(parsed[n].futs) for n in NAMES}
        time.sleep(0.5)
    return exps, front


def history(broker, sym: str, tf: str, first: date, last: date) -> list:
    out, s = [], first
    while s <= last:
        e = min(s + timedelta(days=CHUNK_DAYS - 1), last)
        for attempt in range(5):
            try:
                out += broker.get_historical_data(sym, tf, datetime(s.year, s.month, s.day, tzinfo=R.IST),
                                                  datetime(e.year, e.month, e.day, 23, 59, tzinfo=R.IST))
                break
            except Exception as ex:                                      # noqa: BLE001
                if attempt == 4:
                    raise
                time.sleep(70 if "-360" in str(ex) else 5)
        time.sleep(1.0)
        s = e + timedelta(days=1)
    return out


def refresh_bars(broker, front: dict, last_day: date, today: date) -> dict:
    added = {}
    for n in NAMES:
        for kind, tf in (("index_3m", "3m"), ("index_5m", "5m")):
            p = BDIR / kind / f"{n}.csv"
            lt = R.last_ts(p)
            first = lt.date() + timedelta(days=1)
            if first > last_day:
                continue
            rows = [r for r in R.candle_rows(history(broker, R.HIST[n], tf, first, last_day), volume=False)
                    if first.isoformat() <= r[0][:10] <= last_day.isoformat()]
            added[f"{kind}/{n}"] = R.merge_bars(p, rows, ["ts_ist", "open", "high", "low", "close"])
        p = BDIR / "futvol_5m" / f"{n}.csv"
        lt = R.last_ts(p)
        first = lt.date() + timedelta(days=1)
        if first > last_day:
            continue
        live = R.live_future(front[last_day][n], today)
        rows = [r for r in R.candle_rows(history(broker, R.fut_symbol(n, live), "5m", first, last_day), volume=True)
                if first.isoformat() <= r[0][:10] <= last_day.isoformat()]
        if rows:
            added[f"futvol_5m/{n}"] = R.merge_bars(p, rows, ["ts_ist", "open", "high", "low", "close", "volume"])
    return added


def prefetch(log: list) -> dict:
    from core.builder import engine as B
    from core.builder.job import START
    from core.builder.presets import PRESETS
    from core.builder.spec import parse
    from core.builder.store import OptionStore, load_expiries
    fo = load_expiries()
    end = max(fo)
    store = OptionStore()
    keys = set()
    for p in PRESETS:
        spec = parse(p["spec"])
        m = B.load_market(spec.underlying, spec.timeframe, fo, START, end, spec.square_off)
        sigs = B.signals(m, spec, B.operands(m, spec))
        keys |= {k for s in sigs for leg in spec.legs if leg.kind == "option" for k in [B.leg_key(m, s, leg)] if k}
    missing = sorted(k for k in keys if k not in store)
    if not missing:
        return {"missing": 0, "fetched": 0}
    try:
        from agent.auth import breeze_auth as BA
        BA.silence_breeze_logs()
        breeze = BA.connect()
    except Exception as e:                                               # noqa: BLE001
        log.append(f"presets: {len(missing)} contract-days missing, not fetched ({str(e)[:80]})")
        return {"missing": len(missing), "fetched": 0}
    from core.builder.fetch import RateLimited, fetch
    todo = sorted(missing, key=lambda k: k[1], reverse=True)[:PREFETCH_CAP]      # newest days first
    try:
        n = fetch(todo, store, breeze=breeze)
    except RateLimited as e:
        log.append(f"presets: Breeze rate limit ({e}); the rest waits for tomorrow")
        n = sum(1 for k in todo if k in store)
    return {"missing": len(missing), "fetched": n}


def main() -> int:
    log: list[str] = []
    out = {"run": datetime.now(R.IST).isoformat(timespec="seconds"), "ok": False}
    try:
        today = datetime.now(R.IST).date()
        exp_last = R.last_expiry_day(BDIR / "expiries.json")
        bar_last = min(R.last_ts(BDIR / k / f"{n}.csv").date() for k in ("index_3m", "index_5m", "futvol_5m") for n in NAMES)
        first = min(exp_last, bar_last) + timedelta(days=1)
        exps, front = bhavcopy(R.days_between(first, today), log)
        out["store_end_before"] = exp_last.isoformat()
        if front:
            last_day = max(front)
            from agent.main import load_config
            from core.brokers import get_broker
            broker = get_broker(load_config(str(ROOT / "agent/config.yaml")))
            if not broker.connect():
                raise RuntimeError("Fyers connect() failed: refresh the token from the cockpit")
            out["bars_added"] = refresh_bars(broker, front, last_day, today)
            out["days_added"] = R.merge_expiries(BDIR / "expiries.json", {d: v for d, v in exps.items() if d > exp_last})
        out["store_end"] = R.last_expiry_day(BDIR / "expiries.json").isoformat()
        out["prefetch"] = prefetch(log)
        out["ok"] = True
    except Exception as e:                                               # noqa: BLE001
        log.append(f"FAILED: {type(e).__name__}: {e}")
        traceback.print_exc()
    out["messages"] = log
    p = home() / "builder_refresh_latest.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    print(json.dumps(out, default=str))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
