#!/usr/bin/env python3
"""
Live momentum basket (go-live plan G3): code drafts, code checks, the user releases.

  momentum_basket.py draft --variant v1|trend_half [--capital RS] [--prices close|live] [--month YYYY-MM]
      close (default): a PREVIEW from the store's last close, any time (e.g. 31 Dec evening).
      live: priced from ICICI quotes in market hours; releasable for 30 minutes.
      --capital only for the first draft (it creates the live book); after that the book's equity is used.
  momentum_basket.py show [--month YYYY-MM]
  momentum_basket.py release [--month YYYY-MM] [--yes]     without --yes: shows the lines, sends nothing
  momentum_basket.py sync [--month YYYY-MM]                books fills into the live book
  momentum_basket.py corp --sym SYM --ex YYYY-MM-DD --factor F [--note TEXT]
      records a corporate action the store could not explain (G7): F = old shares / new shares
      (0.2 for a 1:5 split, 0.5 for a 1:1 bonus, 1 for a demerger: shares unchanged; the new company's
      shares stay in the demat outside the book). Draft and sync apply the store's known splits/bonuses by themselves.

orders.live in agent/config.yaml decides live or paper; --paper forces paper (the rehearsal: its own book and baskets,
~/.quantos/live_momentum/*.paper.json). Cash orders stay refused until orders.max_cash_order and
orders.max_cash_day are set (from the user's capital decision U1). The kill switch stops everything.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from core.momentum import basket as bk  # noqa: E402
from core.momentum import vol_momentum as vm  # noqa: E402
from core.orders.checks import CASH_EXPIRY, Intent  # noqa: E402
from core.orders.gateway import IST, Gateway, limits_from  # noqa: E402

CODES = bk.LIVE_DIR / "icici_codes.json"     # NSE symbol -> ICICI code cache (not household data)


def now_ist() -> datetime:
    return datetime.now(IST)


def gateway(required: bool, paper: bool = False):
    from agent.auth import breeze_auth
    from qorder import ACCOUNT, orders_cfg
    cfg = orders_cfg()
    live = bool(cfg.get("live")) and not paper          # --paper can only make it safer, never live
    try:
        client = breeze_auth.connect()
    except Exception as e:
        if required:
            raise SystemExit(f"no ICICI session: {e}")
        print(f"(no ICICI session: {type(e).__name__}; using cached ICICI codes)")
        return None, live, ACCOUNT
    return Gateway(client, account=ACCOUNT, live=live, limits=limits_from(cfg)), live, ACCOUNT


def signal_month(store, month: str | None) -> tuple[str, date, bool]:
    """(month to trade, signal session, final?). Signal = last session of the month before."""
    raw = store.read_raw("RELIANCE")
    last = raw["date"].iat[-1].date()
    today = now_ist().date()
    if month is None:
        month = (pd.Period(last, "M") + 1).strftime("%Y-%m") if today.strftime("%Y-%m") == last.strftime("%Y-%m") \
            else today.strftime("%Y-%m")
    first = date.fromisoformat(month + "-01")
    prev = raw[raw["date"] < pd.Timestamp(first)]
    asof = prev["date"].iat[-1].date()
    final = last >= first or (asof == last and (pd.Timestamp(last) + pd.offsets.BDay(1)).month != last.month)
    return month, asof, final


def corp_for(store, book: bk.LiveBook, today: str) -> dict:
    """G7: the store's actions and unexplained drops for the book's names -> basket.corp_check."""
    acts = store.actions()
    gaps = {s: store.adjusted(s, acts)[1] for s in book.shares()}
    return bk.corp_check(book, acts, gaps, today)


def apply_corp_or_block(store, book: bk.LiveBook, today: str) -> bool:
    """Apply known splits/bonuses to the book; print and return False if a drop is unexplained."""
    c = corp_for(store, book, today)
    for n in bk.apply_corp(book, c["apply"]) + c["notes"] + c["upcoming"]:
        print("corp:", n)
    for b in c["block"]:
        print("BLOCKED:", b)
    return not c["block"]


def load_codes() -> dict:
    try:
        return json.loads(CODES.read_text())
    except (OSError, ValueError):
        return {}


def basket_path(live: bool, month: str) -> Path:
    return bk.paths(live)["basket"](month)


def cmd_draft(a) -> int:
    from core.market_map.l1_store import Store
    from run_paper_momentum_v1 import STATES
    store = Store()
    month, asof, final = signal_month(store, a.month)
    gw, live, _ = gateway(required=a.prices == "live", paper=a.paper)
    P = bk.paths(live)
    book = bk.LiveBook.load(P["book"])
    if book is None:
        if not a.capital:
            print("No live book yet: the first draft needs --capital (the user's decision U1).")
            return 1
        book = bk.LiveBook(variant=a.variant, capital0=float(a.capital), cash=float(a.capital))
    elif a.capital and a.capital != book.capital0:
        print(f"The book exists (capital0 Rs{book.capital0:,.0f}); --capital is only for the first draft.")
        return 1
    if book.variant != a.variant:
        print(f"The book runs {book.variant}, not {a.variant}.")
        return 1
    today = now_ist().date().isoformat()
    if P["book"].exists():
        ok = apply_corp_or_block(store, book, today)
        book.save(P["book"])
        if not ok:
            print("Not drafted: record the unexplained action(s) above first.")
            return 1
    out = basket_path(live, month)
    if out.exists():
        old = json.loads(out.read_text())
        if any((x.get("order") or {}).get("ok") and not (x.get("order") or {}).get("final") for x in old["lines"]):
            print("The current basket has released orders not yet final: run sync first.")
            return 1
        out.rename(out.with_name(out.stem + f".{now_ist():%H%M%S}.json"))

    targets = [r["sym"] for r in vm.rank(store, asof)[:vm.N_HOLD]]
    exposure = 1.0
    if a.variant == "trend_half":
        from core.market_map.index_bars import IndexBars
        exposure = vm.trend_exposure(IndexBars().load("NIFTY"), asof)
        if exposure is None:
            print(f"No NIFTY month-end for {asof}: trend exposure unknown, not drafted.")
            return 1
    names = sorted(set(targets) | set(book.shares()))
    codes = load_codes()
    if gw is not None:
        for s in names:
            if s not in codes:
                c = gw.icici_code(s)
                if c:
                    codes[s] = c
        bk._write_private(CODES, codes)
    if a.prices == "live":
        prices = {}
        for s in names:
            if codes.get(s):
                q = gw.quote(Intent(account="x", product="cash", code=codes[s], expiry=CASH_EXPIRY, action="buy",
                                    qty=1, price=1.0, purpose="entry"))
                prices[s] = q.get("ltp") or q.get("ask")
    else:
        prices, acts = {}, store.actions()
        for s in names:
            r = store.read_raw(s)
            r = r[r["date"] <= pd.Timestamp(asof)]
            if len(r):                          # the close on today's share basis (a split since asof, G7)
                prices[s] = bk.price_on_today_basis(float(r["c"].iat[-1]), acts.get(s, []), asof.isoformat(), today)
    b = bk.draft(month, a.variant, asof, exposure, targets, prices, a.prices, book, codes, now_ist())
    if not final:
        b["flags"].insert(0, f"signal session {asof} is not the month's last close yet: the list can still change")
    paper = vm.Book.load(STATES[a.variant])
    if paper.last_rebalance == month and paper.trades:
        hs = set(paper.trades[-1]["holdings"])
        b["paper_match"] = hs == set(targets)
        if not b["paper_match"]:
            b["flags"].append(f"differs from the paper book's {month} list: "
                              f"live only {sorted(set(targets) - hs)}, paper only {sorted(hs - set(targets))}")
    if not P["book"].exists() and a.prices == "live":
        book.save(P["book"])                    # a preview never fixes the capital
    bk._write_private(out, b)
    print(("LIVE" if live else "PAPER (rehearsal)") + f" · {out}")
    print(bk.fmt(b))
    return 0


def latest(live: bool, month: str | None) -> tuple[Path, dict]:
    if month is None:
        fs = sorted(bk.LIVE_DIR.glob("basket-????-??" + ("" if live else ".paper") + ".json"))
        if not fs:
            raise SystemExit("no basket drafted")
        p = fs[-1]
    else:
        p = basket_path(live, month)
    return p, json.loads(p.read_text())


def cmd_show(a) -> int:
    from qorder import orders_cfg
    live = bool(orders_cfg().get("live")) and not a.paper
    p, b = latest(live, a.month)
    print(bk.fmt(b))
    book = bk.LiveBook.load(bk.paths(live)["book"])
    if book:
        print(f"book ({'live' if live else 'paper'}): cash Rs{book.cash:,.0f}, {len(book.shares())} names, "
              f"{len(book.fills)} fills")
    return 0


def cmd_release(a) -> int:
    gw, live, account = gateway(required=True, paper=a.paper)
    p, b = latest(live, a.month)
    why = bk.releasable(b, now_ist())
    if why:
        print("NOT RELEASABLE:", why)
        return 1
    if not a.yes:
        print(bk.fmt(b))
        print(f"Not sent. Add --yes to release {sum(1 for x in b['lines'] if x['qty'] > 0)} orders"
              + ("" if live else " (orders.live is false: paper)") + ".")
        return 0
    bk.release(b, gw, account, now_ist())
    bk._write_private(p, b)
    print(bk.fmt(b))
    bad = [x for x in b["lines"] if not (x.get("order") or {}).get("ok")]
    print(f"{len(b['lines']) - len(bad)} placed, {len(bad)} not placed. Run sync to book the fills.")
    return 0 if not bad else 1


def cmd_sync(a) -> int:
    gw, live, _ = gateway(required=True, paper=a.paper)
    p, b = latest(live, a.month)
    P = bk.paths(live)
    book = bk.LiveBook.load(P["book"])
    from core.market_map.l1_store import Store
    today = now_ist().date().isoformat()
    notes = bk.sync(b, gw, book, today)
    apply_corp_or_block(Store(), book, today)
    book.save(P["book"])
    bk._write_private(p, b)
    print("\n".join(notes) or "nothing released")
    print(f"book: cash Rs{book.cash:,.0f}, {len(book.shares())} names")
    return 0


def cmd_corp(a) -> int:
    """Record an action the store could not explain (G7). Bookkeeping only: no order is sent."""
    from qorder import orders_cfg
    live = bool(orders_cfg().get("live")) and not a.paper
    P = bk.paths(live)
    book = bk.LiveBook.load(P["book"])
    if book is None or a.sym not in book.shares():
        print(f"{a.sym} is not in the {'live' if live else 'paper'} book.")
        return 1
    if not 0 < a.factor <= 1:
        print("factor = old shares / new shares, between 0 and 1 (1 = demerger, shares unchanged).")
        return 1
    today = now_ist().date().isoformat()
    held = bk.held_before(book, a.sym, a.ex)
    add, frac = bk._added(held, a.factor)
    rec = {"sym": a.sym, "ex": a.ex, "factor": a.factor, "added": add, "source": "user",
           "purpose": a.note or ("demerger (shares unchanged)" if a.factor == 1 else "split/bonus"), "on": today}
    for n in bk.apply_corp(book, [rec]):
        print("corp:", n)
    if frac:
        print(f"corp: a fraction of a share was rounded down (paid in cash)")
    if a.factor == 1:
        print("The demerged company's shares are in the demat but not in the book: the basket never trades them.")
    book.save(P["book"])
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("draft")
    d.add_argument("--variant", choices=vm.VARIANTS, required=True)
    d.add_argument("--capital", type=float)
    d.add_argument("--prices", choices=("close", "live"), default="close")
    d.add_argument("--month")
    d.add_argument("--paper", action="store_true")
    for name in ("show", "release", "sync"):
        p = sub.add_parser(name)
        p.add_argument("--month")
        p.add_argument("--paper", action="store_true")
        if name == "release":
            p.add_argument("--yes", action="store_true")
    c = sub.add_parser("corp")
    c.add_argument("--sym", required=True)
    c.add_argument("--ex", required=True)
    c.add_argument("--factor", type=float, required=True)
    c.add_argument("--note")
    c.add_argument("--paper", action="store_true")
    a = ap.parse_args(argv)
    return {"draft": cmd_draft, "show": cmd_show, "release": cmd_release, "sync": cmd_sync,
            "corp": cmd_corp}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
