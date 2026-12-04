"""
Live momentum basket (go-live plan G3, docs/MOMENTUM_GOLIVE_PLAN_2027-01.md).

The month's target list (the frozen rule, core/momentum/vol_momentum.rank) plus the live book's capital
-> one cash (delivery) order per name, whole shares, limit price. Code drafts, the user releases
(scripts/momentum_basket.py release --yes), every order goes through core/orders/gateway.Gateway.place.

Rules (deterministic, unit-tested; no model decides any of it):
  * The basket trades only its OWN book (~/.quantos/live_momentum/book.json): shares the basket bought.
    The account's other demat holdings are never sold. A sell is capped at the book's shares here and
    at the demat holding by the gateway's checks.
  * Per-name amount = exposure x book equity / names. Shares = floor(amount / price), so the basket
    never spends more than the book has.
  * A name staying in the list is resized only when it is off its target by more than TOL of the
    per-name amount (the paper book re-weights exactly; live skips small trades to save brokerage).
  * Sells before buys.
  * A draft priced from the store's close is a preview and cannot be released. A draft priced from
    live quotes can be released for FRESH_MIN minutes, and each line only while its touch is within
    MAX_MOVE of the draft price.
  * Each line is ONE day limit a little through the touch (inside the checks' 1% band): never
    cancelled and re-sent, so a partial fill can't turn into an over-buy. `sync` reads the fills into
    the book; whatever didn't fill is picked up by the next draft.

The book and baskets hold household amounts (P2): files are 0600 under ~/.quantos, never committed.
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import asdict, dataclass, field, replace
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from core.orders.checks import CASH_EXPIRY, Intent

LIVE_DIR = Path.home() / ".quantos" / "live_momentum"
TOL = 0.10            # resize a staying name only when off target by > 10% of the per-name amount
SLIP = 0.0025         # buy limit = ask + 0.25%, sell limit = bid - 0.25% (the checks allow 1%)
MAX_MOVE = 0.015      # a line is released only while its touch is within 1.5% of the draft price
FRESH_MIN = 30        # a live draft can be released for 30 minutes


def _write_private(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=1, default=str))
    os.chmod(tmp, 0o600)
    tmp.replace(path)


def paths(live: bool, root: Path = LIVE_DIR) -> dict:
    """Live and paper (rehearsal) keep separate books and baskets."""
    sfx = "" if live else ".paper"
    return {"book": root / f"book{sfx}.json", "basket": lambda month: root / f"basket-{month}{sfx}.json"}


# ── the live book ────────────────────────────────────────────────────────────

@dataclass
class LiveBook:
    variant: str
    capital0: float
    cash: float
    holdings: dict = field(default_factory=dict)    # sym -> {"code": ICICI code, "shares": int}
    fills: list = field(default_factory=list)       # [{"date", "sym", "action", "qty", "price", "order_id"}]
    corp: list = field(default_factory=list)        # [{"sym", "ex", "factor", "added", "source", "purpose", "on"}] (G7)

    @classmethod
    def load(cls, path: Path) -> Optional["LiveBook"]:
        return cls(**json.loads(path.read_text())) if path.exists() else None

    def save(self, path: Path) -> None:
        _write_private(path, asdict(self))

    def shares(self) -> dict:
        return {s: int(h["shares"]) for s, h in self.holdings.items() if int(h["shares"]) > 0}

    def equity(self, prices: dict) -> float:
        """Cash + shares at `prices`. Raises if a held name has no price (never guessed)."""
        missing = [s for s in self.shares() if not prices.get(s)]
        if missing:
            raise ValueError(f"no price for held {', '.join(missing)}")
        return self.cash + sum(n * prices[s] for s, n in self.shares().items())

    def apply_fill(self, sym: str, code: str, action: str, qty: int, price: float, when: str, order_id) -> None:
        if qty <= 0:
            return
        h = self.holdings.setdefault(sym, {"code": code, "shares": 0})
        h["shares"] = int(h["shares"]) + (qty if action == "buy" else -qty)
        self.cash += (-1 if action == "buy" else 1) * qty * price
        self.fills.append({"date": when, "sym": sym, "action": action, "qty": qty, "price": price,
                           "order_id": order_id})
        if h["shares"] <= 0:
            self.holdings.pop(sym)


# ── corporate actions on the book (go-live G7) ──────────────────────────────
#
# A split or bonus changes how many shares the book holds; the book only knows the shares its fills put
# there, so without this a split held name reads as 1/5 or 1/10 of its target and the next draft buys
# 4-9x too much. Known actions (the L1 store's actions.json, from NSE's daily corporate-action file,
# factor = old shares / new shares, e.g. 0.2 for a 1:5 split, 0.5 for a 1:1 bonus) are applied to
# the shares held before the ex-date, rounded down (NSE pays bonus fractions in cash). A drop the store
# can't explain (a demerger, or an action missing from the file) blocks drafting until the user records
# it with `momentum_basket.py corp`. Arithmetic only; dates are ISO strings.

def position_start(book: LiveBook, sym: str) -> Optional[str]:
    """Date the current holding run of `sym` began (the fill that took it from 0 shares), or None."""
    n, start = 0, None
    events = sorted([(f["date"], 0, f["qty"] if f["action"] == "buy" else -f["qty"]) for f in book.fills
                     if f["sym"] == sym] + [(c["ex"], 1, c["added"]) for c in book.corp if c["sym"] == sym])
    for d, _, q in events:
        if n <= 0 and q > 0:
            start = d
        n += q
    return start if n > 0 else None


def held_before(book: LiveBook, sym: str, ex: str) -> int:
    """Shares of `sym` the book held at the close before `ex`: fills dated before ex, plus earlier adjustments."""
    n = sum((f["qty"] if f["action"] == "buy" else -f["qty"]) for f in book.fills if f["sym"] == sym and f["date"] < ex)
    return n + sum(c["added"] for c in book.corp if c["sym"] == sym and c["ex"] < ex)


def _added(held: int, factor: float) -> tuple[int, bool]:
    """(shares to add, a fraction was dropped?) when `held` shares go through an action with `factor`."""
    new = held / factor
    whole = math.floor(new + 1e-9)
    return whole - held, new - whole > 1e-6


def corp_check(book: LiveBook, actions: dict, gaps: dict, today: str) -> dict:
    """What corporate actions mean for the book today, without changing it.
    actions: sym -> [{"ex", "factor", "purpose", ...}] (Store.actions()).
    gaps: sym -> [{"date", "move", ...}] (Store.adjusted(sym)[1]: drops the store can't explain).
    Returns {"apply": [record], "block": [str], "upcoming": [str], "notes": [str]}; records in ex order."""
    out = {"apply": [], "block": [], "upcoming": [], "notes": []}
    for sym in sorted(book.shares()):
        start = position_start(book, sym)
        done = {(c["ex"], round(float(c["factor"]), 6)) for c in book.corp if c["sym"] == sym}
        known_ex = {c["ex"] for c in book.corp if c["sym"] == sym}
        pending = 0                                  # adjustments found in this call, for later actions
        for a in sorted(actions.get(sym, []), key=lambda a: a["ex"]):
            ex, f = a["ex"], float(a["factor"])
            if start is None or ex <= start or (ex, round(f, 6)) in done or not 0 < f < 1e6:
                continue
            if ex > today:
                out["upcoming"].append(f"{sym}: {a.get('purpose', 'action')} x{f:g} ex {ex}: the book adjusts on the ex-date")
                continue
            held = held_before(book, sym, ex) + pending
            if held <= 0:
                continue
            add, frac = _added(held, f)
            pending += add
            known_ex.add(ex)
            out["apply"].append({"sym": sym, "ex": ex, "factor": f, "added": add, "source": a.get("source", "store"),
                                 "purpose": a.get("purpose", ""), "on": today})
            if frac:
                out["notes"].append(f"{sym}: {held} shares x{1 / f:g} leaves a fraction: rounded down (paid in cash)")
        for g in gaps.get(sym, []):
            gd = str(g["date"])[:10]
            if start is not None and gd > start and gd not in known_ex:
                out["block"].append(f"{sym}: unexplained {float(g['move']):+.0%} open on {gd} (demerger, or a split NSE's "
                                    f"file missed): record it with `momentum_basket.py corp --sym {sym} --ex {gd} --factor F`")
    return out


def apply_corp(book: LiveBook, records: list[dict]) -> list[str]:
    """Apply corp_check's records to the book (idempotent by sym, ex, factor). Returns one note per change."""
    notes = []
    for r in records:
        key = (r["sym"], r["ex"], round(float(r["factor"]), 6))
        if any((c["sym"], c["ex"], round(float(c["factor"]), 6)) == key for c in book.corp):
            continue
        book.corp.append(dict(r))
        if r["added"] and r["sym"] in book.holdings:
            h = book.holdings[r["sym"]]
            before = int(h["shares"])
            h["shares"] = before + int(r["added"])
            notes.append(f"{r['sym']}: {before} -> {h['shares']} shares (x{1 / r['factor']:g}, ex {r['ex']}, {r['source']})")
        else:
            notes.append(f"{r['sym']}: ex {r['ex']} x{1 / r['factor']:g} recorded, shares unchanged")
    return notes


def price_on_today_basis(raw_close: float, actions: list[dict], asof: str, today: str) -> float:
    """A close from `asof` on the share basis of `today`: scaled by every action with asof < ex <= today."""
    p = raw_close
    for a in actions:
        if asof < a["ex"] <= today:
            p *= float(a["factor"])
    return p


# ── sizing ───────────────────────────────────────────────────────────────────

def size(targets: list[str], prices: dict, equity: float, exposure: float, held: dict,
         tol: float = TOL) -> dict:
    """Orders that take `held` (sym -> shares) to equal weight across `targets` at `prices`.
    Returns {"per_name", "lines": [...], "flags": [...], "buy_value", "sell_value", "cash_after"}."""
    per = exposure * equity / len(targets) if targets else 0.0
    sells, buys, flags = [], [], []

    def line(sym, action, qty, why, want=None):
        p = prices[sym]
        return {"sym": sym, "action": action, "qty": int(qty), "ref": p, "value": round(qty * p, 2),
                "held": int(held.get(sym, 0)), "target_qty": want, "why": why,
                "purpose": "entry" if action == "buy" else "exit"}

    for sym in sorted(held):
        if sym not in targets and held[sym] > 0:
            if not prices.get(sym):
                flags.append(f"{sym}: leaving the list but no price: not sold, re-draft")
                continue
            sells.append(line(sym, "sell", held[sym], "leaving", 0))
    for sym in targets:
        p = prices.get(sym)
        if not p:
            flags.append(f"{sym}: no price: not bought, re-draft")
            continue
        want = math.floor(per / p)
        have = int(held.get(sym, 0))
        if want == 0:
            flags.append(f"{sym}: one share (Rs{p:,.0f}) costs more than the per-name Rs{per:,.0f}: not bought")
        d = want - have
        if have > 0 and abs(d) * p <= tol * per:
            continue
        if d < 0:
            sells.append(line(sym, "sell", -d, "trim", want))
        elif d > 0:
            buys.append(line(sym, "buy", d, "top up" if have else "enter", want))
    bv = sum(x["value"] for x in buys)
    sv = sum(x["value"] for x in sells)
    stock_after = sum(int(held.get(s, 0)) * prices[s] for s in held if prices.get(s)) + bv - sv
    return {"per_name": round(per, 2), "lines": sells + buys, "flags": flags, "buy_value": round(bv, 2),
            "sell_value": round(sv, 2), "cash_after": round(equity - stock_after, 2)}


def draft(month: str, variant: str, asof: date, exposure: float, targets: list[str], prices: dict,
          priced: str, book: LiveBook, codes: dict, now: datetime) -> dict:
    """The basket for `month`. `priced` is "close" (preview) or "live" (releasable).
    `codes` maps NSE symbol -> ICICI code; a name with no code is flagged and left out."""
    eq = book.equity(prices)
    s = size(targets, prices, eq, exposure, book.shares())
    lines = []
    for x in s["lines"]:
        code = codes.get(x["sym"]) or (book.holdings.get(x["sym"]) or {}).get("code")
        if not code:
            s["flags"].append(f"{x['sym']}: no ICICI code: line dropped")
            continue
        lines.append({**x, "code": code})
    return {"month": month, "variant": variant, "asof": asof.isoformat(), "exposure": exposure,
            "equity": round(eq, 2), "priced": priced, "drafted_at": now.isoformat(timespec="seconds"),
            "targets": targets, **{k: s[k] for k in ("per_name", "buy_value", "sell_value", "cash_after", "flags")},
            "lines": lines}


def fmt(b: dict) -> str:
    out = [f"MOMENTUM BASKET {b['month']} ({b['variant']}, signal {b['asof']}, priced from {b['priced']}"
           f"{'' if b['priced'] == 'live' else ': PREVIEW, not releasable'})",
           f"book equity Rs{b['equity']:,.0f} x exposure {b['exposure']:.0%} / {len(b['targets'])} names = "
           f"Rs{b['per_name']:,.0f} per name"]
    for n, x in enumerate(b["lines"], 1):
        st = x.get("order") or {}
        tail = f"  -> {st.get('state')}" if st else ""
        out.append(f"{n:>3}. {x['action'].upper():4} {x['qty']:>6} {x['sym']:<12} ({x['code']:<7}) @~{x['ref']:>9,.2f}"
                   f"  Rs{x['value']:>10,.0f}  [{x['why']}; held {x['held']}]{tail}")
    out.append(f"sells Rs{b['sell_value']:,.0f} · buys Rs{b['buy_value']:,.0f} · cash after Rs{b['cash_after']:,.0f}")
    out += [f"!! {f}" for f in b["flags"]]
    return "\n".join(out)


# ── release and fills ────────────────────────────────────────────────────────

def intent(x: dict, account: str, price: float) -> Intent:
    return Intent(account=account, product="cash", code=x["code"], expiry=CASH_EXPIRY, action=x["action"],
                  qty=int(x["qty"]), price=price, purpose=x["purpose"])


def releasable(b: dict, now: datetime) -> Optional[str]:
    """Why the basket can't be released, or None."""
    if b["priced"] != "live":
        return "this draft is a preview priced from the close: re-draft with --prices live in market hours"
    age = (now - datetime.fromisoformat(b["drafted_at"])).total_seconds() / 60
    if age > FRESH_MIN or age < 0:
        return f"the draft is {age:.0f} min old (limit {FRESH_MIN}): re-draft"
    return None


def release(b: dict, gw, account: str, now: datetime) -> dict:
    """Send every unsent line, sells first (the list is already in that order). Mutates and returns b."""
    for x in b["lines"]:
        if (x.get("order") or {}).get("ok") or x["qty"] <= 0:
            continue
        base = intent(x, account, x["ref"])
        q = gw.quote(base)
        touch = q.get("ask") if x["action"] == "buy" else q.get("bid")
        if not touch:
            x["order"] = {"ok": False, "state": "no quote: not sent", "at": now.isoformat(timespec="seconds")}
            continue
        move = touch / x["ref"] - 1
        if abs(move) > MAX_MOVE:
            x["order"] = {"ok": False, "state": f"moved {move:+.1%} since the draft: not sent, re-draft",
                          "at": now.isoformat(timespec="seconds")}
            continue
        px = touch * (1 + SLIP) if x["action"] == "buy" else touch * (1 - SLIP)
        r = gw.place(replace(base, price=px), quote=q)
        x["order"] = {"ok": r.ok, "sent": r.sent, "order_id": r.order_id, "reasons": r.reasons,
                      "price": round(px, 2), "filled": 0, "at": now.isoformat(timespec="seconds"),
                      "state": ("sent" if r.sent else "paper") if r.ok else "REFUSED: " + "; ".join(r.reasons)}
    return b


def filled_qty(detail: dict, qty: int) -> tuple[int, Optional[float], bool]:
    """(shares filled, average price, final?) from Breeze's order detail.
    Fields checked on the live account 2026-12-03 (G5; NFO and NSE cash orders, list and detail alike):
    status "Executed"/"Cancelled", quantity, pending_quantity, cancelled_quantity, average_price.
    Executed: pending 0, average set. Cancelled with no fill: pending = cancelled = quantity. Filled is
    quantity - max(pending, cancelled), so a partly filled cancelled order is never over-booked whichever
    field ICICI reduces. An unknown shape reads as 0 filled, not final: nothing is booked on a guess."""
    st = str(detail.get("status") or "").lower()
    avg = float(detail.get("average_price") or 0) or None
    if st == "executed":
        return qty, avg, True
    try:
        pend = int(float(detail.get("pending_quantity")))
        q = int(float(detail.get("quantity") or qty))
        canc = int(float(detail.get("cancelled_quantity") or 0))
    except (TypeError, ValueError):
        return 0, None, st in ("rejected",)
    done = max(q - max(pend, canc), 0) if st not in ("rejected",) else 0
    return min(done, qty), avg, st in ("rejected", "cancelled", "canceled", "expired")


def sync(b: dict, gw, book: LiveBook, today: str) -> list[str]:
    """Book the fills of released lines (idempotent: only new shares are booked). Paper orders fill in
    full at their limit (rehearsal). Returns one note per line that changed or is still open."""
    notes = []
    for x in b["lines"]:
        o = x.get("order") or {}
        if not o.get("ok") or o.get("final"):
            continue
        if o.get("order_id") == "paper":
            got, avg, final = x["qty"], o["price"], True
        else:
            got, avg, final = filled_qty(gw.status(o["order_id"], "NSE"), x["qty"])
        new = got - int(o.get("filled") or 0)
        if new > 0:
            # a day order fills on the day it was placed: book it on that date, not the day sync ran, so a
            # split's ex-date the next morning can't put a pre-split fill on the post-split side (G7)
            when = str(o.get("at") or today)[:10]
            book.apply_fill(x["sym"], x["code"], x["action"], new, avg or o["price"], when, o.get("order_id"))
            o["filled"] = got
        o["final"] = final
        o["state"] = (f"filled {got}/{x['qty']}" if got else ("closed unfilled" if final else "open")) \
            + ("" if final or got == x["qty"] else " (still open)")
        notes.append(f"{x['action']} {x['sym']}: {o['state']}")
    return notes
