#!/usr/bin/env python3
"""
Daily review of the momentum paper books (core/momentum/review.py), every weekday at 20:45 IST after both books
step (deploy/systemd/quantos-momentum-review.timer). Saves ~/.quantos/momentum_review/<date>.txt and sends it
to Telegram. Exit 1 if a book failed to step tonight, so the job watchdog sees it.

    python scripts/momentum_daily_review.py [--no-telegram]
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.market_map.index_bars import IndexBars  # noqa: E402
from core.market_map.l1_store import Store  # noqa: E402
from core.momentum import review, vol_momentum as vm  # noqa: E402
from run_paper_momentum_v1 import STATES  # noqa: E402

GOLIVE = date(2027, 1, 4)            # user's target 2026-12-03; docs/MOMENTUM_GOLIVE_PLAN_2027-01.md
OUT = Path.home() / ".quantos" / "momentum_review"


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
    r = review.build(store, books, ib.load("NIFTY"), ib.load("NIFTY200MOM30"), d, prev, golive=GOLIVE)
    text = review.fmt(r)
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
