"""ATR-VWAP forward log (docs/ORB_ATRVWAP_AGREEMENT_PREREG_2026-12-07.md, "Forward log").

Pure functions: turn one session's 5-minute index bars (with front-month futures volume) and its prior daily
bars into one log record per index, summarise the log, and render the evening-brief lines. A read, never an
order. Until FIRST_LOOK signals are logged the brief shows counts only, no means (pre-registered)."""
from __future__ import annotations

import json
import math
import statistics
from datetime import date
from pathlib import Path
from typing import Optional

from research.atr_vwap import engine as E

FIRST_LOOK = 60
B0 = E.Config()


def wilder_atr(daily: list[tuple[float, float, float]], n: int = 14) -> Optional[float]:
    """Wilder ATR(n) of (high, low, close) daily bars, oldest first, through the last bar given."""
    if len(daily) < n + 1:
        return None
    trs = []
    for i, (h, l, c) in enumerate(daily):
        pc = daily[i - 1][2] if i else None
        trs.append(h - l if pc is None else max(h - l, abs(h - pc), abs(l - pc)))
    atr = sum(trs[:n]) / n
    for tr in trs[n:]:
        atr = (atr * (n - 1) + tr) / n
    return atr


def record(index: str, d: date, bars5: list[E.Bar], prior_daily: list[tuple[float, float, float]]) -> dict:
    """One index-day of the log. bars5: the session's 5-minute bars (start = minutes after 09:15, v = futures
    volume). prior_daily: (high, low, close) daily bars up to D-1, oldest first."""
    rec = dict(date=d.isoformat(), index=index, signal=None)
    if len(bars5) < E.MIN_SESSION_BARS or bars5[0].start != 0:
        rec["skip"] = f"short session ({len(bars5)} bars)"
        return rec
    atr = wilder_atr(prior_daily)
    if atr is None:
        rec["skip"] = "not enough daily bars for ATR(14)"
        return rec
    s = E.Session(d, bars5, bars5[0].o, max(b.h for b in bars5), min(b.l for b in bars5), bars5[-1].c)
    s.atr, s.prev_close = atr, prior_daily[-1][2]
    rec.update(atr=round(atr, 2), open=s.open, prev_close=s.prev_close,
               gap_atr=round(abs(s.open - s.prev_close) / atr, 3),
               vol_bars=sum(1 for b in bars5 if b.v > 0))
    r = E.run_session(s, B0, index)
    if r is None:
        return rec
    t = r[0]
    eod = E.price_at(bars5, E.EOD_MIN)
    rec.update(signal="long" if t.side > 0 else "short", signal_time=E.hhmm(t.signal_min), entry=t.entry,
               price_1515=eod, signed_bps=round(t.side * (eod - t.entry) / t.entry * 1e4, 2),
               rule_exit=t.reason, rule_gross_bps=round(t.gross_bps, 2))
    return rec


def read_log(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def append(path: Path, recs: list[dict]) -> list[dict]:
    """Append records whose (date, index) is not logged yet; returns those written."""
    have = {(r["date"], r["index"]) for r in read_log(path)}
    new = [r for r in recs if (r["date"], r["index"]) not in have]
    if new:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            for r in new:
                f.write(json.dumps(r) + "\n")
    return new


def summary(log: list[dict]) -> dict:
    sig = [r for r in log if r.get("signal")]
    out = dict(days=len({r["date"] for r in log}), signals=len(sig), first=log[0]["date"] if log else None,
               first_look=FIRST_LOOK, last=log[-1]["date"] if log else None)
    if len(sig) >= FIRST_LOOK:
        xs = [r["signed_bps"] for r in sig]
        sd = statistics.stdev(xs) if len(xs) > 1 else 0.0
        out.update(mean_bps=round(statistics.mean(xs), 2),
                   t=round(statistics.mean(xs) / (sd / math.sqrt(len(xs))), 2) if sd else None)
    return out


def brief_lines(log: list[dict], session: str) -> list[str]:
    today = [r for r in log if r["date"] == session]
    s = summary(log)
    L = ["", f"ATR-VWAP forward log (a read, never an order; first look at {FIRST_LOOK} signals):"]
    if not log:
        return L + ["  no records yet"]
    if not today:
        L.append(f"  no record for {session} (the 15:50 IST job may not have run)")
    for r in today:
        if r.get("signal"):
            L.append(f"  {r['index']}: {r['signal'].upper()} at the {r['signal_time']} close, entry {r['entry']:.1f}; "
                     f"to 15:15 {r['signed_bps']:+.1f} bps (rule exit {r['rule_exit']})")
        else:
            L.append(f"  {r['index']}: no signal" + (f" ({r['skip']})" if r.get("skip") else ""))
    if "mean_bps" in s:
        L.append(f"  {s['signals']} signals since {s['first']}: mean {s['mean_bps']:+.1f} bps to 15:15, t {s['t']}")
    else:
        L.append(f"  {s['signals']} of {FIRST_LOOK} signals logged since {s['first']} (no means until then)")
    return L
