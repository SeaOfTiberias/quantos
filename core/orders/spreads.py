"""
QuantOS — open and close option spreads through the gateway (user, 2026-12-22)
──────────────────────────────────────────────────────────────────────────────
One place for the two-leg sequences that `qorder spread-open/close` and the release page
(#/release, cloud/api/release_routes.py) both run. Nothing here decides a trade: the user
releases every open and every close. Every leg goes through Gateway.work -> Gateway.place, so the
checks in core/orders/checks.py run on a fresh quote and every attempt is journalled.

  open   buy the long leg first, then sell the short (a sell before the long is held is refused by
         the checks as uncovered). The max debit is carried down to each re-priced leg (2026-12-22,
         a long leg filled 0.20 over the cap): the long never pays more than max_debit + the short's
         bid at the start, the short never sells below what the long cost - max_debit.
  close  buy back the short leg first, then sell the long (docs/TRADE_REASONING.md lesson 8).
         Exits are not capped: they are marketable limits at the touch, inside the checks' band.

  group_positions  the broker's open option positions, paired into spreads where one long and one
                   short share code, expiry and right with equal size; anything else is a single leg.
  close_value      what closing gets at the touch, and the P&L against the average prices: rupees,
                   computed here, never by a model.
"""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import date
from typing import Callable, Optional

from core.orders.checks import Intent

ACCOUNT = "icici-spouse"


def option_leg(code: str, expiry: date, right: str, strike: float, action: str, qty: int,
               purpose: str = "entry", price: float = 0.05, account: str = ACCOUNT) -> Intent:
    return Intent(account, "options", code.upper(), expiry, action, int(qty), float(price), purpose,
                  right=right, strike=float(strike))


def _res(r) -> dict:
    return dict(ok=r.ok, sent=r.sent, order_id=r.order_id, price=getattr(r, "price", None), reasons=list(r.reasons))


def open_spread(g, code: str, expiry: date, right: str, long_k: float, short_k: float, qty: int,
                max_debit: float, tries: int = 6, wait_s: float = 10.0,
                sleep: Callable[[float], None] = time.sleep) -> dict:
    """Buy the long leg, then sell the short, both capped by max_debit. Returns
    {ok, stage, debit_quote, legs: [...], open: what is held if it stopped half-way}."""
    lng = option_leg(code, expiry, right, long_k, "buy", qty)
    sht = option_leg(code, expiry, right, short_k, "sell", qty)
    ql, qs = g.quote(lng), g.quote(sht)
    ask, bid = ql.get("ask"), qs.get("bid")
    out = dict(ok=False, stage="quote", debit_quote=None, max_debit=max_debit, legs=[], open=None)
    if not ask or not bid:
        out["reasons"] = ["no quotes for both legs"]
        return out
    out["debit_quote"] = round(ask - bid, 2)
    if ask - bid > max_debit + 1e-9:
        out["reasons"] = [f"debit {ask - bid:.2f} is over the max {max_debit:g}"]
        return out
    r1 = g.work(g.snap(replace(lng, price=ask)), tries=tries, wait_s=wait_s, sleep=sleep,
                cap=round(max_debit + bid, 2))
    out["legs"].append(dict(leg="long", **_res(r1)))
    if not r1.ok:
        out.update(stage="long", reasons=r1.reasons)
        return out
    paid = r1.price if r1.price is not None else ask
    r2 = g.work(g.snap(replace(sht, price=bid)), tries=tries, wait_s=wait_s, sleep=sleep,
                cap=round(max(paid - max_debit, 0.05), 2))
    out["legs"].append(dict(leg="short", **_res(r2)))
    if not r2.ok:
        out.update(stage="short", reasons=r2.reasons,
                   open=f"the long {long_k:g} {right} only (max loss = its premium): close it or sell the short by hand")
        return out
    out.update(ok=True, stage="done")
    return out


def close_spread(g, code: str, expiry: date, right: str, long_k: float, short_k: float, qty: int,
                 tries: int = 6, wait_s: float = 10.0, sleep: Callable[[float], None] = time.sleep) -> dict:
    """Buy back the short leg, then sell the long. The second leg is sent only once the first fills."""
    first = option_leg(code, expiry, right, short_k, "buy", qty, purpose="exit")
    second = option_leg(code, expiry, right, long_k, "sell", qty, purpose="exit")
    return _run_exits(g, [("short", first), ("long", second)], tries, wait_s, sleep,
                      half=f"the long {long_k:g} {right} only (the short was bought back): sell it")


def close_single(g, code: str, expiry: date, right: str, strike: float, qty: int,
                 tries: int = 6, wait_s: float = 10.0, sleep: Callable[[float], None] = time.sleep) -> dict:
    """Close one option leg: sell a long (qty > 0) or buy back a short (qty < 0)."""
    leg = option_leg(code, expiry, right, strike, "sell" if qty > 0 else "buy", abs(qty), purpose="exit")
    return _run_exits(g, [("leg", leg)], tries, wait_s, sleep, half=None)


def _run_exits(g, legs, tries, wait_s, sleep, half: Optional[str]) -> dict:
    out = dict(ok=False, stage=None, legs=[], open=None)
    for n, (name, i) in enumerate(legs):
        q = g.quote(i)
        touch = q.get("ask") if i.action == "buy" else q.get("bid")
        r = g.work(g.snap(replace(i, price=touch or 0.05)), tries=tries, wait_s=wait_s, sleep=sleep)
        out["legs"].append(dict(leg=name, **_res(r)))
        if not r.ok:
            out.update(stage=name, reasons=r.reasons, open=half if n > 0 else None)
            return out
    out.update(ok=True, stage="done")
    return out


# ─── reading the book ────────────────────────────────────────────────────────

def group_positions(rows: list[dict]) -> list[dict]:
    """rows: Gateway.position_rows() ({key: (code, expiry, right, strike), qty, avg}). Options only;
    a group of one long and one short with the same code, expiry, right and size is a spread."""
    by: dict = {}
    for r in rows:
        code, exp, right, strike = r["key"]
        if right not in ("call", "put"):
            continue
        by.setdefault((code, exp, right), []).append(r)
    out = []
    for (code, exp, right), rs in sorted(by.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])):
        longs = [r for r in rs if r["qty"] > 0]
        shorts = [r for r in rs if r["qty"] < 0]
        if len(longs) == 1 and len(shorts) == 1 and longs[0]["qty"] == -shorts[0]["qty"]:
            lo, sh = longs[0], shorts[0]
            out.append(dict(kind="spread", code=code, expiry=exp.isoformat(), right=right,
                            long_k=lo["key"][3], short_k=sh["key"][3], qty=lo["qty"],
                            long_avg=lo["avg"], short_avg=sh["avg"]))
            continue
        for r in sorted(rs, key=lambda r: r["key"][3]):
            out.append(dict(kind="single", code=code, expiry=exp.isoformat(), right=right,
                            strike=r["key"][3], qty=r["qty"], avg=r["avg"]))
    for o in out:
        o["id"] = group_id(o)
    return out


def group_id(o: dict) -> str:
    if o["kind"] == "spread":
        return f"{o['code']}|{o['expiry']}|{o['right']}|{o['long_k']:g}|{o['short_k']:g}|{o['qty']}"
    return f"{o['code']}|{o['expiry']}|{o['right']}|{o['strike']:g}|{o['qty']}"


def close_value(o: dict, quotes: dict) -> dict:
    """quotes: strike -> {bid, ask}. What closing gets at the touch, per share and in rupees, and the
    P&L against the average prices (None when a price is missing). Before charges."""
    def q(k, side):
        v = (quotes.get(float(k)) or {}).get(side)
        return float(v) if v else None
    if o["kind"] == "spread":
        lb, sa = q(o["long_k"], "bid"), q(o["short_k"], "ask")
        per = None if lb is None or sa is None else round(lb - sa, 2)
        cost = None if o["long_avg"] is None or o["short_avg"] is None else round(o["long_avg"] - o["short_avg"], 4)
        n = o["qty"]
    else:
        if o["qty"] > 0:
            per, cost = q(o["strike"], "bid"), o["avg"]
        else:
            a = q(o["strike"], "ask")
            per = None if a is None else -a
            cost = None if o["avg"] is None else -o["avg"]
        n = abs(o["qty"])
    value = None if per is None else round(per * n, 2)
    pnl = None if per is None or cost is None else round((per - cost) * n, 2)
    return dict(per_share=per, cost_per_share=cost, value=value, pnl=pnl)
