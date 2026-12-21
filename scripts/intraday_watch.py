#!/usr/bin/env python3
"""Intraday watcher (user, 2026-12-18): the evening pool, timed on 5-minute bars, Telegram alerts.
Rules: core/ops/intraday_watch.py. ALERTS ONLY: no order, no broker order call, no model. The user releases
every order with scripts/qorder.py. Untested as a rule: every event is logged as a forward record.

  pool    20:25 IST weekdays: F&O breakouts/breakdowns from the L1 store + the manual adds -> the next session's
          frozen pool ~/.quantos/intraday_watch/pool_<day>.json (with pivots, ATR, the RVOL baseline) + Telegram
  run     every 5 minutes, 09:30-13:30 IST: steps each pool stock through today's 5-minute Fyers bars, Telegrams
          ARMED / TRIGGERED (with a debit spread inside the Rs 5,000 cap and the qorder line) / INVALIDATED; every
          MOVER_EVERY minutes, the mover scan over all F&O stocks ("new candidate", once a day, never armed)
  add     SYM long|short --why "..." [--days N]: keep SYM in the pool (Claude's or the user's call); default 5 days
  remove  SYM
  show    today's pool and states

    .venv/bin/python scripts/intraday_watch.py pool|run|show [--no-telegram] [--now "YYYY-MM-DD HH:MM"]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
import traceback
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.ops import intraday_watch as W  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
CHAIN_STRIKES = 12
PACE_S, RETRY_S = 0.3, 3.0      # Fyers data calls: shared quota with the other jobs
MOVERS_SHOWN = 5
SPREAD_SLOTS = {(10, 0), (11, 30), (13, 0)}   # chain snapshots for the backtest's spread calibration


def home() -> Path:
    return Path(os.getenv("INTRADAY_WATCH_DIR") or Path.home() / ".quantos" / "intraday_watch")


def now_ist() -> datetime:
    return datetime.now(IST).replace(tzinfo=None)


def send(text: str, no_tg: bool) -> None:
    print(text)
    if no_tg or not text.strip():
        return
    try:
        from cloud.api.notifier import send_telegram
        for k in range(0, len(text), 3800):
            asyncio.run(send_telegram(text[k:k + 3800]))
    except Exception:                                                      # noqa: BLE001
        traceback.print_exc()


def fsym(sym: str) -> str:
    return f"NSE:{sym}-EQ"


# ─── adds ────────────────────────────────────────────────────────────────────

def load_adds(today: date) -> list[dict]:
    p = home() / "adds.json"
    adds = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    return [a for a in adds if a.get("until", "9999") >= today.isoformat()]


def cmd_add(sym: str, side: str, why: str, days: int) -> int:
    from core.reference import trading_days
    t = now_ist().date()
    end = trading_days(t, t + timedelta(days=days * 2 + 7))
    until = end[min(days, len(end)) - 1] if end else t
    adds = [a for a in load_adds(t) if a["sym"] != sym.upper()]
    adds.append(dict(sym=sym.upper(), side=side, why=why, until=until.isoformat(), src="add"))
    home().mkdir(parents=True, exist_ok=True)
    (home() / "adds.json").write_text(json.dumps(adds, indent=1), encoding="utf-8")
    print(f"added {sym.upper()} {side} until {until}; takes effect from the next pool build")
    return 0


def cmd_remove(sym: str) -> int:
    t = now_ist().date()
    adds = [a for a in load_adds(t) if a["sym"] != sym.upper()]
    home().mkdir(parents=True, exist_ok=True)
    (home() / "adds.json").write_text(json.dumps(adds, indent=1), encoding="utf-8")
    print(f"removed {sym.upper()} from the adds")
    return 0


# ─── pool (evening) ──────────────────────────────────────────────────────────

def fno_lots(bhav_dir: Path) -> dict[str, int]:
    from core.fno_screener.bhavcopy import parse_fno_day
    z = sorted(bhav_dir.glob("*.zip"))
    if not z:
        raise RuntimeError(f"no F&O bhavcopy in {bhav_dir}")
    f = z[-1]
    day = parse_fno_day(f.read_bytes(), datetime.strptime(f.stem, "%Y%m%d").date())
    lots = {}
    for s in day.symbols:
        opts = day.options.get(s) or []
        lots[s] = opts[0].lot_size if opts else 0
    return lots


def daily_rows(df) -> list[dict]:
    return [dict(o=float(r.o), h=float(r.h), l=float(r.l), c=float(r.c), vol=float(r.vol))
            for r in df.itertuples() if r.c == r.c]


def m5_days(m5, sym: str, before: date, n: int) -> list[list[W.Bar]]:
    df = m5.read_raw(sym, since=datetime.combine(before - timedelta(days=n * 2 + 10), datetime.min.time()))
    if df is None or not len(df):
        return []
    by: dict[date, list[W.Bar]] = {}
    for r in df.itertuples():
        st = r.dt.to_pydatetime() if hasattr(r.dt, "to_pydatetime") else r.dt
        if st.date() >= before:
            continue
        by.setdefault(st.date(), []).append(W.Bar(st, float(r.o), float(r.h), float(r.l), float(r.c), float(r.vol)))
    return [by[d] for d in sorted(by)[-n:]]


def cmd_pool(no_tg: bool, now: datetime) -> int:
    from core.market_map.l1_store import Store, default_root
    from core.market_map.m5_store import M5Store
    from core.reference import next_trading_day
    st = Store(default_root())
    last = st.last_session()
    day = next_trading_day(last)
    lots = fno_lots(Path.home() / ".quantos" / "nse_fo_bhavcopy")
    rows, movers, errors = [], {}, []
    daily = {}
    for sym in sorted(lots):
        try:
            a, _ = st.adjusted(sym)
            dr = daily_rows(a)
            if len(dr) < 21:
                continue
            daily[sym] = dr
            movers[sym] = dict(prev_c=dr[-1]["c"], avg_vol=sum(r["vol"] for r in dr[-21:-1]) / 20)
            dates = [str(x)[:10] for x in a["date"]][-len(dr):]
            r = W.pool_row(sym, dr, dates)
            if r:
                rows.append(r)
        except Exception as e:                                             # noqa: BLE001
            errors.append(f"{sym}: {type(e).__name__}")
    adds = [a for a in load_adds(day) if a["sym"] in lots]
    pool = W.build_pool(rows, adds)
    m5 = M5Store(st.root)
    out = []
    for p in pool:
        sym = p["sym"]
        try:
            dr = daily.get(sym) or daily_rows(st.adjusted(sym)[0])
            prev = dr[-1]
            base = W.rvol_baseline(m5_days(m5, sym, day, W.RVOL_DAYS))
            if not base:
                raise RuntimeError("no 5-minute history for the RVOL baseline")
            out.append(dict(p, **W.pivots(prev["h"], prev["l"], prev["c"]), atr=round(W.wilder_atr(dr[-40:]), 2),
                            prev_c=prev["c"], lot=lots.get(sym, 0), baseline=base, day=day.isoformat()))
        except Exception as e:                                             # noqa: BLE001
            errors.append(f"{sym}: no context ({type(e).__name__}: {str(e)[:60]})")
    home().mkdir(parents=True, exist_ok=True)
    doc = dict(day=day.isoformat(), built_at=now.isoformat(timespec="seconds"), session=last.isoformat(),
               pool=out, movers=movers, n_breakouts=len(rows), errors=errors[:30])
    for name in (f"pool_{day.isoformat()}.json", "pool_latest.json"):
        (home() / name).write_text(json.dumps(doc, default=str), encoding="utf-8")
    lines = [f"INTRADAY POOL for {day:%a %d %b} (frozen; alerts 09:30-13:30 IST, untested rule, you release orders)",
             f"{len(rows)} F&O breakouts/breakdowns on {last:%d %b}; pool {len(out)} (adds first, then by volume):"]
    for p in out:
        lines.append(f"  {p['sym']} {p['side']}: {p['why']} [{p['src']}]  P {p['P']:g}, "
                     f"{'R1 ' + format(p['R1'], 'g') if p['side'] == 'long' else 'S1 ' + format(p['S1'], 'g')}, ATR {p['atr']:g}")
    if errors:
        lines.append(f"{len(errors)} errors (first: {errors[0]})")
    send("\n".join(lines), no_tg)
    return 0


# ─── run (intraday) ──────────────────────────────────────────────────────────

def fyers_client():
    import yaml
    from core.brokers import FyersBroker
    b = FyersBroker(yaml.safe_load(Path("agent/config.yaml").read_text()))
    if not b.connect():
        raise RuntimeError("Fyers connect failed: refresh the token")
    return b._client


def _limited(fn, **kw):
    """One Fyers data call, paced; one retry after a pause when the API's request limit answers."""
    time.sleep(PACE_S)
    r = fn(**kw)
    if "request limit" in str(r.get("message", "")).lower():
        time.sleep(RETRY_S)
        r = fn(**kw)
    return r


def bars_5m(client, sym: str, d: date) -> list[W.Bar]:
    r = _limited(client.history, data={"symbol": fsym(sym), "resolution": "5", "date_format": "1",
                                       "range_from": (d - timedelta(days=8)).isoformat(), "range_to": d.isoformat(),
                                       "cont_flag": "1"})
    if r.get("s") not in ("ok", None) and not r.get("candles"):
        raise RuntimeError(f"history: {r.get('message')}")
    return [W.Bar(datetime.fromtimestamp(c[0], tz=IST).replace(tzinfo=None), float(c[1]), float(c[2]), float(c[3]),
                  float(c[4]), float(c[5])) for c in r.get("candles", [])]


_BREEZE = {}


def icici_code(sym: str) -> Optional[str]:
    """NSE symbol -> ICICI code via Breeze get_names (read-only), kept only on an exact NSE match."""
    if "c" not in _BREEZE:
        from agent.auth import breeze_auth
        _BREEZE["c"] = breeze_auth.connect()
    n = _BREEZE["c"].get_names(exchange_code="NSE", stock_code=sym) or {}
    if str(n.get("exchange_stock_code") or "").strip().upper() != sym:
        return None
    return str(n.get("isec_stock_code") or "").strip().upper() or None


def chain_rows(client, sym: str, d: date) -> tuple[list[dict], Optional[date], Optional[float]]:
    """The stock's nearest monthly chain at least 3 days out: (rows {strike, right, bid, ask, ltp}, expiry, spot)."""
    from core.marketdata.option_chain_recorder import flatten, parse_expiries
    r = _limited(client.optionchain, data={"symbol": fsym(sym), "strikecount": CHAIN_STRIKES, "timestamp": ""})
    if r.get("code") != 200:
        raise RuntimeError(f"optionchain: {r.get('message')}")
    exps = parse_expiries(r.get("data", {}))
    if not exps:
        return [], None, None
    x, epoch, flag = next((e for e in exps if (e[0] - d).days >= 3), exps[0])
    if x != exps[0][0]:
        r = _limited(client.optionchain, data={"symbol": fsym(sym), "strikecount": CHAIN_STRIKES, "timestamp": epoch})
    flat = flatten(r.get("data", {}), sym, x, flag, datetime.now(timezone.utc))
    rows = [dict(strike=float(x_["strike"]), right=x_["option_type"], bid=x_["bid"], ask=x_["ask"], ltp=x_.get("ltp"))
            for x_ in flat if x_.get("strike")]
    return rows, x, (flat[0].get("spot") if flat else None)


def trigger_structure(client, sym: str, ctx: dict, spot: float, d: date, errors: list):
    """(spread, ICICI code, expiry ISO) for a trigger; any part may be None."""
    rows, x, _ = chain_rows(client, sym, d)
    if not rows:
        return None, None, None
    spread = W.pick_spread(rows, ctx["side"], spot, ctx["atr"], int(ctx.get("lot") or 0))
    code = None
    try:
        code = icici_code(sym)
    except Exception as e:                                                 # noqa: BLE001
        errors.append(f"{sym} ICICI code: {type(e).__name__}: {str(e)[:80]}")
    return spread, code, x.isoformat()


def sample_spreads(client, doc: dict, now: datetime, errors: list) -> int:
    """Bid-ask snapshot of every pool stock's chain, for the backtest's spread calibration
    (docs/INTRADAY_FUNNEL_PREREG_2026-12-18.md, answer 3). Appends to spread_samples.jsonl; returns the rows written."""
    n = 0
    with open(home() / "spread_samples.jsonl", "a", encoding="utf-8") as fh:
        for ctx in doc["pool"]:
            try:
                rows, x, spot = chain_rows(client, ctx["sym"], now.date())
            except Exception as e:                                         # noqa: BLE001
                errors.append(f"{ctx['sym']} spread sample: {type(e).__name__}: {str(e)[:60]}")
                continue
            for r in rows:
                fh.write(json.dumps(dict(at=now.isoformat(timespec="seconds"), sym=ctx["sym"], expiry=str(x), spot=spot,
                                         atr=ctx["atr"], lot=ctx.get("lot"), **r)) + "\n")
                n += 1
    return n


def scan_movers(client, doc: dict, seen: set, now: datetime) -> list[str]:
    pool_syms = {p["sym"] for p in doc["pool"]}
    syms = [s for s in doc["movers"] if s not in pool_syms and s not in seen]
    found = []
    for i in range(0, len(syms), 50):
        chunk = syms[i:i + 50]
        r = _limited(client.quotes, data={"symbols": ",".join(fsym(s) for s in chunk)})
        for q in r.get("d", []) or []:
            v = q.get("v") or {}
            sym = str(q.get("n", "")).replace("NSE:", "").replace("-EQ", "")
            m = doc["movers"].get(sym)
            if not m or not v.get("lp"):
                continue
            chg = 100 * (v["lp"] - m["prev_c"]) / m["prev_c"]
            vx = W.mover(chg, float(v.get("volume") or 0), m["avg_vol"], now)
            if vx:
                found.append((vx, sym, chg, v["lp"]))
    found.sort(reverse=True)
    out = []
    for vx, sym, chg, lp in found[:MOVERS_SHOWN]:
        seen.add(sym)
        out.append(f"NEW CANDIDATE {sym} {chg:+.1f}% at {lp:g}, volume {vx}x the time-adjusted average. "
                   f"Not in the pool, not armed: read its daily chart first (intraday_watch.py add).")
    return out


def cmd_run(no_tg: bool, now: datetime) -> int:
    from core.reference import is_trading_day
    d = now.date()
    if not is_trading_day(d):
        print(f"{d} is not a trading day")
        return 0
    h = home()
    pf = h / f"pool_{d.isoformat()}.json"
    latest = h / "latest.json"
    if not pf.exists():
        latest.write_text(json.dumps(dict(run=now.isoformat(), ok=False, error="no pool for today")), encoding="utf-8")
        print(f"no pool for {d}: the 20:25 IST pool job did not run")
        return 1
    doc = json.loads(pf.read_text(encoding="utf-8"))
    sp = h / f"state_{d.isoformat()}.json"
    state = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {}
    client = fyers_client()
    msgs, errors = [], []
    for ctx in doc["pool"]:
        sym = ctx["sym"]
        s = state.setdefault(sym, W.new_state())
        try:
            evs = W.step(s, bars_5m(client, sym, d), ctx, now)
        except Exception as e:                                             # noqa: BLE001
            errors.append(f"{sym}: {type(e).__name__}: {str(e)[:80]}")
            continue
        for ev in evs:
            spread = code = expiry = None
            if ev["event"] == "triggered":
                try:
                    spread, code, expiry = trigger_structure(client, sym, ctx, ev["close"], d, errors)
                except Exception as e:                                     # noqa: BLE001
                    errors.append(f"{sym} chain: {type(e).__name__}: {str(e)[:80]}")
                ev["spread"], ev["code"], ev["expiry"] = spread, code, expiry
            with open(h / "events.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps(dict(day=d.isoformat(), sym=sym, side=ctx["side"], seen_at=now.isoformat(timespec="seconds"),
                                         **ev), default=str) + "\n")
            paper = None
            if ev["event"] == "triggered":
                paper = W.paper_entry(d.isoformat(), sym, ctx, ev, now.isoformat(timespec="seconds"))
                with open(h / "paper_book.jsonl", "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(paper, default=str) + "\n")
            if ev["event"] == "disarmed":
                continue
            if ev["event"] == "armed":                 # re-arms are sent too (user 2026-12-18), numbered,
                s["n_armed"] = s.get("n_armed", 0) + 1     # at most one every REARM_ALERT_MIN minutes a stock
                ev["n_armed"] = s["n_armed"]
                if not W.send_arm_alert(s.get("last_arm_alert"), ev["bar"]):
                    continue
                s["last_arm_alert"] = ev["bar"]
            text = W.event_text(sym, ctx, ev, spread, code, expiry)
            msgs.append(f"{text}\n{W.paper_line(paper)}" if paper else text)
    if (now.hour, now.minute - now.minute % 5) in SPREAD_SLOTS:
        se: list = []
        print(f"spread samples: {sample_spreads(client, doc, now, se)} rows; {len(se)} errors {se[:2]}")
        flag = home() / "spread_samples_ready"
        if not flag.exists():
            with open(home() / "spread_samples.jsonl", encoding="utf-8") as fh:
                ats = [json.loads(l)["at"] for l in fh]
            if W.spread_ready(ats, SPREAD_SLOTS):
                full, any_ = W.spread_sessions(ats, SPREAD_SLOTS)
                flag.write_text(now.isoformat(timespec="seconds"))
                msgs.append(f"SPREAD SAMPLES READY: {any_} sessions ({full} with all of 10:00/11:30/13:00) "
                            f"in spread_samples.jsonl. "
                            f"The intraday-funnel full run (step 3) can start.")
    if now.minute % W.MOVER_EVERY < 5:
        seen = set(state.get("_movers_seen", []))
        try:
            msgs += scan_movers(client, doc, seen, now)
        except Exception as e:                                             # noqa: BLE001
            errors.append(f"movers: {type(e).__name__}: {str(e)[:80]}")
        state["_movers_seen"] = sorted(seen)
    sp.write_text(json.dumps(state, default=str), encoding="utf-8")
    latest.write_text(json.dumps(dict(run=now.isoformat(), ok=not errors, errors=errors, n_pool=len(doc["pool"]),
                                      states={k: v["status"] for k, v in state.items() if not k.startswith("_")})),
                      encoding="utf-8")
    if msgs:
        send("\n\n".join(msgs), no_tg)
    for e in errors:
        print("ERROR", e, file=sys.stderr)
    print(f"{now:%H:%M} pool {len(doc['pool'])}, {len(msgs)} alerts, {len(errors)} errors")
    return 1 if errors and len(errors) >= len(doc["pool"]) else 0


def cmd_show(now: datetime) -> int:
    d = now.date()
    for name in (f"pool_{d.isoformat()}.json", f"state_{d.isoformat()}.json"):
        p = home() / name
        print(f"== {name}")
        if not p.exists():
            print("  (none)")
            continue
        doc = json.loads(p.read_text(encoding="utf-8"))
        if "pool" in doc:
            for x in doc["pool"]:
                print(f"  {x['sym']} {x['side']} [{x['src']}] {x['why']}")
        else:
            for k, v in doc.items():
                print(f"  {k}: {v}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("pool", "run", "show"):
        p = sub.add_parser(c)
        p.add_argument("--no-telegram", action="store_true")
        p.add_argument("--now", default=None)
    p = sub.add_parser("add")
    p.add_argument("sym"); p.add_argument("side", choices=("long", "short"))
    p.add_argument("--why", required=True); p.add_argument("--days", type=int, default=5)
    p = sub.add_parser("remove")
    p.add_argument("sym")
    a = ap.parse_args(argv)
    if a.cmd == "add":
        return cmd_add(a.sym, a.side, a.why, a.days)
    if a.cmd == "remove":
        return cmd_remove(a.sym)
    now = datetime.strptime(a.now, "%Y-%m-%d %H:%M") if a.now else now_ist()
    if a.cmd == "pool":
        return cmd_pool(a.no_telegram, now)
    if a.cmd == "run":
        return cmd_run(a.no_telegram, now)
    return cmd_show(now)


if __name__ == "__main__":
    sys.exit(main())
