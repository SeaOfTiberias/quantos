#!/usr/bin/env python3
"""
Daily review of the momentum paper books (core/momentum/review.py) plus the live book check (core/momentum/recon.py, G4), every weekday at 20:45 IST after both books
step (deploy/systemd/quantos-momentum-review.timer). Saves ~/.quantos/momentum_review/<date>.txt and sends it
to Telegram. Exit 1 if a book failed to step tonight, so the job watchdog sees it.

    python scripts/momentum_daily_review.py [--no-telegram]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.market_map.index_bars import IndexBars  # noqa: E402
from core.market_map.l1_store import Store  # noqa: E402
from core.momentum import basket as bk, recon, review, vol_momentum as vm  # noqa: E402
from run_paper_momentum_v1 import STATES  # noqa: E402

GOLIVE = date(2027, 1, 1)            # user's go-live day (U4, 2026-12-03); docs/MOMENTUM_GOLIVE_PLAN_2027-01.md
OUT = Path.home() / ".quantos" / "momentum_review"


def demat_holdings():
    """ICICI demat holdings, ICICI code -> shares, or None (no session / read failed): never guessed."""
    try:
        from agent.auth import breeze_auth
        from core.orders.gateway import Gateway
        held = Gateway(breeze_auth.connect(), live=False).cash_holdings()
        return {k[0]: v for k, v in held.items()}
    except Exception as e:
        print(f"demat not read: {type(e).__name__}", file=sys.stderr)
        return None


def recon_lines(d, store=None) -> list[str]:
    """G4: the live book and the paper rehearsal book against this month's basket (live: and the demat)."""
    month = d.strftime("%Y-%m")
    out = ["LIVE BOOK CHECK"]
    for live, label in ((True, "live book"), (False, "rehearsal book (paper)")):
        P = bk.paths(live)
        book = bk.LiveBook.load(P["book"])
        if book is None and not live:
            continue
        p = P["basket"](month)
        basket = json.loads(p.read_text()) if p.exists() else None
        demat = demat_holdings() if (live and book is not None) else None
        corp = None
        if book is not None and store is not None:          # G7: reported here, applied by draft/sync
            acts = store.actions()
            corp = bk.corp_check(book, acts, {s: store.adjusted(s, acts)[1] for s in book.shares()}, d.isoformat())
        out += recon.fmt(label, recon.reconcile(book, basket, month, demat, corp))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-telegram", action="store_true")
    a = ap.parse_args(argv)
    store = Store()
    raw = store.read_raw("RELIANCE")
    d, prev = raw["date"].iat[-1].date(), raw["date"].iat[-2].date()
    if d < vm.START:
        print(f"{d}: before the books' start {vm.START}")
        return 0
    books = {"v1": vm.Book.load(STATES["v1"]), "trend half": vm.Book.load(STATES["trend_half"])}
    ib = IndexBars()
    # The index bars are otherwise refreshed by quantos-book at 21:30 IST, after this review (20:45 IST),
    # so the day's NIFTY / Momentum 30 lines read n/a (seen 2026-12-03). Fetch any missing days up to d
    # first; idempotent (stored days are skipped), and a failure leaves the lines n/a, never guessed.
    try:
        il = ib.last_session()
        if il is None or il < d:
            ib.refresh((il + timedelta(days=1)) if il else d - timedelta(days=30), d, pause=0.2,
                       log=lambda m: print(m, file=sys.stderr))
    except Exception as e:
        print(f"index bars not refreshed: {type(e).__name__}: {e}", file=sys.stderr)
    r = review.build(store, books, ib.load("NIFTY"), ib.load("NIFTY200MOM30"), d, prev, golive=GOLIVE)
    text = review.fmt(r)
    try:
        text += "\n" + "\n".join(recon_lines(d, store))
    except Exception as e:                           # the paper review still goes out
        text += f"\nLIVE BOOK CHECK failed: {type(e).__name__}: {e}"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{d}.txt").write_text(text + "\n", encoding="utf-8")
    sys.stdout.buffer.write((text + "\n").encode("utf-8"))
    if not a.no_telegram:
        try:
            from cloud.api.notifier import send_telegram
            asyncio.run(send_telegram(text[:3800]))
        except Exception as e:                       # the saved file is the record; say the send failed
            print(f"telegram send failed: {e}", file=sys.stderr)
    return 0 if all(b.get("stepped") for b in r["books"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
