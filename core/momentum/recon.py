"""
Live momentum book reconciliation (go-live plan G4), reported in the 20:45 IST daily review.

Three records must agree, and every disagreement is named each evening:
  * the TARGET: this month's basket (core/momentum/basket.py) - its list, and each drafted line's target shares;
  * the BOOK: ~/.quantos/live_momentum/book.json - shares the basket's fills put there;
  * the DEMAT: ICICI holdings (Gateway.cash_holdings), read only for the book's own names. Demat shares
    beyond the book are the account's other holdings and are never reported or touched.

Arithmetic only. A gap is reported, never fixed here: the fix is the next draft (code) released by the user.
"""
from __future__ import annotations

from typing import Optional

from core.momentum.basket import LiveBook


def reconcile(book: Optional[LiveBook], basket: Optional[dict], month: str,
              demat: Optional[dict] = None) -> dict:
    """demat: ICICI code -> shares, or None if it could not be read. Returns
    {"state": "not started" | "ok" | "gaps", "gaps": [str], "names": int, "demat_read": bool}."""
    if book is None:
        return {"state": "not started", "gaps": [], "names": 0, "demat_read": demat is not None}
    held = book.shares()
    gaps: list[str] = []
    if basket is None or basket.get("month") != month:
        gaps.append(f"no basket drafted for {month}")
        targets, want = [], {}
    else:
        targets = list(basket.get("targets") or [])
        want = {x["sym"]: x["target_qty"] for x in basket["lines"] if x.get("target_qty") is not None}
        for x in basket["lines"]:
            o = x.get("order") or {}
            if o.get("ok") and not o.get("final"):
                gaps.append(f"{x['sym']}: {x['action']} order not final: run sync")
            elif not o and x["qty"] > 0 and basket.get("priced") == "live":
                gaps.append(f"{x['sym']}: {x['action']} {x['qty']} drafted, not released")
            elif o and not o.get("ok"):
                gaps.append(f"{x['sym']}: {x['action']} not placed ({o.get('state')})")
    for s in targets:
        h = held.get(s, 0)
        if s in want and h != want[s]:
            gaps.append(f"{s}: book {h} shares, target {want[s]}")
        elif s not in want and h == 0:
            gaps.append(f"{s}: in the list, not held")
    for s in sorted(held):
        if targets and s not in targets:
            gaps.append(f"{s}: left the list, still {held[s]} in the book")
    if demat is not None:
        for s, n in sorted(held.items()):
            code = book.holdings[s]["code"]
            d = int(demat.get(code, 0))
            if d < n:
                gaps.append(f"{s}: demat {d} < book {n} (sold outside the basket, or not settled)")
    return {"state": "gaps" if gaps else "ok", "gaps": gaps, "names": len(held), "demat_read": demat is not None}


def fmt(label: str, r: dict) -> list[str]:
    if r["state"] == "not started":
        return [f"- {label}: not started"]
    src = "book vs target vs demat" if r["demat_read"] else "book vs target (demat NOT read)"
    head = f"- {label}: {r['names']} names, {src}: " + ("all agree" if r["state"] == "ok" else f"{len(r['gaps'])} gap(s)")
    return [head] + [f"    !! {g}" for g in r["gaps"]]
