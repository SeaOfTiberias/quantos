#!/usr/bin/env python3
"""
Paper books for the frozen momentum_v1 rule (core/momentum/vol_momentum.py; docs/MOMENTUM_TUNING_2026-12-02.md).
Runs every weekday after the L1 refresh (deploy/systemd/quantos-paper-momentum-v1.timer and
quantos-paper-momentum-trend.timer, 20:30 IST). Paper only: no broker, no orders.
  --variant v1          state ~/.quantos/paper_momentum_v1/state.json
  --variant trend_half  state ~/.quantos/paper_momentum_trend_half/state.json (50% cash when NIFTY < 10-month SMA)

    python scripts/run_paper_momentum_v1.py [--variant trend_half]           # step the book to the store's last session
    python scripts/run_paper_momentum_v1.py [--variant trend_half] --show    # print holdings and equity
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.market_map.index_bars import IndexBars  # noqa: E402
from core.market_map.l1_store import Store  # noqa: E402
from core.momentum import vol_momentum as vm  # noqa: E402

STATES = {"v1": Path.home() / ".quantos" / "paper_momentum_v1" / "state.json",
          "trend_half": Path.home() / ".quantos" / "paper_momentum_trend_half" / "state.json"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--variant", choices=vm.VARIANTS, default="v1")
    a = ap.parse_args(argv)
    state = STATES[a.variant]
    book = vm.Book.load(state)
    if a.show:
        print(json.dumps({"variant": a.variant, "equity": book.history[-1:] if book.history else None,
                          "exposure": book.exposure, "positions": book.positions,
                          "last_rebalance": book.last_rebalance}, indent=1))
        return 0
    store = Store()
    raw = store.read_raw("RELIANCE")
    if len(raw) < 2:
        print("store empty", file=sys.stderr)
        return 1
    d, prev = raw["date"].iat[-1].date(), raw["date"].iat[-2].date()
    if book.history and book.history[-1]["date"] == d.isoformat() and book.last_rebalance == d.strftime("%Y-%m"):
        print(f"{d}: already stepped, equity {book.history[-1]['equity']:.0f}")
        return 0
    exposure_fn = None
    if a.variant == "trend_half":
        nifty = IndexBars().load("NIFTY")
        exposure_fn = lambda asof: vm.trend_exposure(nifty, asof)  # noqa: E731
    res = vm.run_day(store, book, d, prev, exposure_fn=exposure_fn)
    if res.get("skipped"):
        print(f"{d}: {res['skipped']}")
        return 0
    if res.get("error"):
        print(f"{d} [{a.variant}]: {res['error']}", file=sys.stderr)
        return 1
    book.save(state)
    if res["rebalanced"]:
        r = res["rebalance"]
        print(f"{d} [{a.variant}]: REBALANCED ({'late, ' if res.get('late') else ''}signal {r['signal_asof']}): "
              f"{len(r['entering'])} in, {len(r['leaving'])} out, exposure {r['exposure']:.0%}, cost Rs{r['cost']:.0f}")
        print("holdings: " + ", ".join(r["holdings"]))
    print(f"{d} [{a.variant}]: equity Rs{res['equity']:.0f} ({res['equity'] / book.capital0 - 1:+.2%} since start)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
