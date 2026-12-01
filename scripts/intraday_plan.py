#!/usr/bin/env python3
"""
Daily intraday level plan for NIFTY and BANKNIFTY, PAPER (user 2026-12-01; rules
docs/INTRADAY_LEVEL_PLAN_PREREG_2026-12-01.md, engine core/intraday/level_plan.py). UNTESTED until
the backtest reports. Records only: no order, no model.

  plan      09:46 IST: levels, clusters, the map's daily trend, the with-trend setup per index ->
            ~/.quantos/intraday_plan/<day>.json and Telegram
  monitor   every 5 minutes to 15:25 IST: re-runs the rule on today's completed 5-minute bars and
            Telegrams each change (trigger, entry, exit); closed paper trades -> trades.jsonl

    .venv/bin/python scripts/intraday_plan.py plan|monitor [--no-telegram]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.intraday import level_plan as lp  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
SYMS = {"NIFTY": "NSE:NIFTY50-INDEX", "BANKNIFTY": "NSE:NIFTYBANK-INDEX"}
HISTORY_DAYS = 60


def home() -> Path:
    return Path(os.getenv("QUANTOS_HOME_DIR") or Path.home() / ".quantos") / "intraday_plan"


def now_ist() -> datetime:
    return datetime.now(IST).replace(tzinfo=None)


# ---------------------------------------------------------------- data

def fyers():
    import yaml
    from core.brokers import FyersBroker
    b = FyersBroker(yaml.safe_load(Path("agent/config.yaml").read_text()))
    b.connect()
    return b._client


def bars_5m(client, sym: str, start: date, end: date) -> list:
    r = client.history(data={"symbol": SYMS[sym], "resolution": "5", "date_format": "1",
                             "range_from": start.isoformat(), "range_to": end.isoformat(), "cont_flag": "1"})
    out = []
    for c in r.get("candles", []):
        ts = datetime.fromtimestamp(c[0], tz=IST).replace(tzinfo=None)
        out.append(lp.Bar(ts, float(c[1]), float(c[2]), float(c[3]), float(c[4])))
    return out


def completed(bars: list, at: datetime) -> list:
    """Bars whose 5 minutes have finished by `at`."""
    return [b for b in bars if b.ts + timedelta(minutes=5) <= at]


def trend_of(sym: str, d: date) -> tuple:
    from core.market_map.read import map_read
    r = map_read(sym, as_of=d)
    if "error" in r:
        return None, r["error"][:80]
    tf = (r.get("l1") or {}).get("tf", {}).get("D", {})
    return tf.get("state"), tf.get("last_bar")


# ---------------------------------------------------------------- the plan

def make_plan(sym: str, d: date, hist: list, today: list, trend: Optional[str]) -> dict:
    daily = lp.daily_bars(hist)
    lv = lp.levels_for(d, daily)
    a = lp.atr(daily, d)
    bands = lp.clusters(lv)
    op = [b for b in today if b.ts.time() < lp.OR_END]
    p = dict(sym=sym, day=d.isoformat(), trend=trend, atr=round(a, 2) if a else None,
             levels=[[n, round(x, 2)] for n, x in lv], bands=bands, made_at=now_ist().isoformat(timespec="seconds"))
    if len(op) < 6:
        p["status"] = "no plan: opening range incomplete"
        return p
    px = op[-1].c
    p.update(or_lo=min(b.l for b in op), or_hi=max(b.h for b in op), px=px)
    if trend not in ("up", "down"):
        p["status"] = f"no trade today: the daily trend is {trend or 'unknown'}, not up or down"
        return p
    if not a:
        p["status"] = "no plan: not enough daily history for ATR(14)"
        return p
    if p["or_hi"] - p["or_lo"] > lp.OR_MAX_ATR * a:
        p["status"] = f"no trade today: the first 30 minutes moved {p['or_hi'] - p['or_lo']:.0f} pts, more than 1 ATR ({a:.0f})"
        return p
    long = trend == "up"
    cands = sorted([b for b in bands if (b["hi"] < px if long else b["lo"] > px)],
                   key=lambda b: -b["hi"] if long else b["lo"])
    opp = [b for b in bands if (b["lo"] > px if long else b["hi"] < px)]
    setups = []
    for b in cands[:3]:
        edge = b["hi"] if long else b["lo"]
        stop = lp.stop_for(b, edge, long, a)                       # estimate: entry near the band edge
        tg = sorted([o["lo"] for o in opp if o["lo"] > edge]) if long else sorted([o["hi"] for o in opp if o["hi"] < edge], reverse=True)
        tgt = tg[0] if tg and abs(tg[0] - edge) <= lp.TARGET_MAX_ATR * a else None
        rr = abs(tgt - edge) / abs(edge - stop) if tgt else None
        setups.append(dict(band=b, stop=round(stop, 2), target=tgt, rr_at_edge=round(rr, 2) if rr else None,
                           ok=bool(rr and rr >= lp.MIN_RR)))
    p["side"] = "long" if long else "short"
    p["setups"] = setups
    p["status"] = "plan" if any(s["ok"] for s in setups) else "no trade today: no with-trend cluster with a target 1.5R away"
    return p


def plan_text(p: dict) -> list:
    sym = p["sym"]
    head = f"📐 {sym} intraday plan · {p['day']} 09:46 IST · UNTESTED rule, paper only"
    out = [head]
    if "px" in p:
        out.append(f"   09:45 price {p['px']:,.1f} · first 30 min {p['or_lo']:,.1f}-{p['or_hi']:,.1f} "
                   f"({p['or_hi'] - p['or_lo']:,.0f} pts) · ATR {p['atr'] or 0:,.0f} · daily trend {p['trend']}")
    if "setups" not in p:
        return out + [f"   {p['status'].upper()[:1] + p['status'][1:]}."]
    if p["status"] != "plan":
        out.append(f"   {p['status'].upper()[:1] + p['status'][1:]}. The clusters checked:")
    long = p["side"] == "long"
    if not p["setups"]:
        return out + [f"   (no {'support' if long else 'resistance'} cluster {'below' if long else 'above'} the 09:45 price)"]
    if p["status"] == "plan":
        out.append(f"   With the trend: {'BUY dips (ATM call)' if long else 'SELL rallies (ATM put)'} only.")
    for i, s in enumerate(p["setups"], 1):
        b = s["band"]
        edge = b["hi"] if long else b["lo"]
        out.append(f"   {i}. {'Support' if long else 'Resistance'} {b['lo']:,.1f}-{b['hi']:,.1f} ({' + '.join(b['members'])}), "
                   f"{abs(p['px'] - edge):,.0f} pts away")
        if not s["ok"]:
            why = "no target cluster within 3 ATR" if not s["target"] else f"R:R only {s['rr_at_edge']:.1f} (needs {lp.MIN_RR})"
            out.append(f"      skip: {why}")
            continue
        out.append(f"      Trigger: trades {'into' if long else 'up into'} the band, then a 15-min candle closes "
                   f"{'above' if long else 'below'} {edge:,.1f}")
        out.append(f"      Entry next 5-min open · stop {s['stop']:,.1f} · target {s['target']:,.1f} · "
                   f"R:R about {s['rr_at_edge']:.1f} if filled near {edge:,.1f}")
    if p["status"] == "plan":
        out.append("   One trade per index; no entry after 14:00; flat by 15:15. Stop and target on the index, not the option.")
    else:
        out.append("   The monitor still watches: a trigger that finds a target 1.5R away later in the day is taken (paper).")
    return out


# ---------------------------------------------------------------- jobs

def send(lines: list, no_tg: bool) -> None:
    text = "\n".join(lines)
    print(text)
    if no_tg or not text.strip():
        return
    from cloud.api.notifier import send_telegram
    asyncio.run(send_telegram(text))


def cmd_plan(no_tg: bool) -> int:
    t = now_ist()
    d = t.date()
    client = fyers()
    h = home()
    h.mkdir(parents=True, exist_ok=True)
    msgs = []
    for sym in SYMS:
        allb = bars_5m(client, sym, d - timedelta(days=HISTORY_DAYS), d)
        today = completed([b for b in allb if b.ts.date() == d], t)
        if not today:
            print(f"{sym}: no bars today (holiday?)")
            continue
        hist = [b for b in allb if b.ts.date() < d]
        trend, _ = trend_of(sym, d)
        p = make_plan(sym, d, hist, today, trend)
        (h / f"{d.isoformat()}_{sym}.json").write_text(json.dumps(p, indent=1, default=str))
        msgs += plan_text(p) + [""]
    if msgs:
        send(msgs, no_tg)
    return 0


def describe(r: lp.Result, sym: str) -> str:
    if r.status == "pending entry":
        return f"🔔 {sym}: TRIGGER at {r.trigger_ts:%H:%M} on {r.band['lo']:,.1f}-{r.band['hi']:,.1f}; paper entry at the next 5-min open."
    if r.status in ("open", "trade"):
        line = (f"🟢 {sym}: ENTERED {r.side} {r.entry:,.1f} at {r.entry_ts:%H:%M} · stop {r.stop:,.1f} · target {r.target:,.1f} "
                f"(R:R {abs(r.target - r.entry) / abs(r.entry - r.stop):.1f})")
        if r.status == "trade":
            line = (f"🏁 {sym}: EXIT {r.reason} at {r.exit:,.1f} ({r.exit_ts:%H:%M}) · {r.side} from {r.entry:,.1f} · "
                    f"{r.gross_r:+.2f}R gross, {r.net_r:+.2f}R after option costs")
        return line
    return ""


def cmd_monitor(no_tg: bool) -> int:
    t = now_ist()
    d = t.date()
    if t.time() < lp.OR_END or t.time() > lp.EXIT_BAR.replace(minute=25):
        return 0
    h = home()
    client = None
    for sym in SYMS:
        pf = h / f"{d.isoformat()}_{sym}.json"
        if not pf.exists():
            continue
        p = json.loads(pf.read_text())
        if p.get("status") != "plan" or p.get("done"):
            continue
        client = client or fyers()
        today = completed([b for b in bars_5m(client, sym, d, d) if b.ts.date() == d], t)
        r = lp.session(today, p["bands"], p["trend"], p["atr"], upto=t)
        state = r.status if r.status in ("pending entry", "open", "trade") else ""
        if r.skipped and len(r.skipped) > len(p.get("skipped", [])):
            for ts, why in r.skipped[len(p.get("skipped", [])):]:
                send([f"⏭ {sym}: trigger at {ts:%H:%M} turned down ({why})."], no_tg)
            p["skipped"] = [[str(a), b] for a, b in r.skipped]
        if state and state != p.get("state"):
            send([describe(r, sym)], no_tg)
            p["state"] = state
        if r.status == "trade":
            p["done"] = True
            with (h / "trades.jsonl").open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(dict(day=d.isoformat(), sym=sym, side=r.side, band=r.band, trigger=str(r.trigger_ts),
                                         entry_ts=str(r.entry_ts), entry=r.entry, stop=r.stop, target=r.target,
                                         exit_ts=str(r.exit_ts), exit=r.exit, reason=r.reason, gross_r=round(r.gross_r, 3),
                                         net_r=round(r.net_r, 3))) + "\n")
        elif t.time() >= lp.EXIT_BAR and not state:
            p["done"] = True
            send([f"⚪ {sym}: no trade today ({r.status.replace('no trade: ', '')})."], no_tg)
        pf.write_text(json.dumps(p, indent=1, default=str))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["plan", "monitor"])
    ap.add_argument("--no-telegram", action="store_true")
    a = ap.parse_args(argv)
    return cmd_plan(a.no_telegram) if a.cmd == "plan" else cmd_monitor(a.no_telegram)


if __name__ == "__main__":
    raise SystemExit(main())
