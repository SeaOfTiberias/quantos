"""Live momentum basket drafter (go-live G3). Synthetic symbols and amounts; fake broker only."""

from datetime import timedelta

import pytest

from core.momentum import basket as bk
from core.orders.checks import Limits
from tests.unit.test_order_cash import THU, CashBreeze, cgw


def book(cash=300_000.0, holdings=None):
    return bk.LiveBook(variant="v1", capital0=300_000.0, cash=cash, holdings=holdings or {})


# ── sizing ──────────────────────────────────────────────────────────────────

def test_first_month_buys_whole_shares_and_never_overspends():
    s = bk.size(["AAA", "BBB", "CCC"], {"AAA": 333.0, "BBB": 1500.0, "CCC": 150_000.0}, 300_000, 1.0, {})
    assert s["per_name"] == 100_000
    q = {x["sym"]: x["qty"] for x in s["lines"]}
    assert q == {"AAA": 300, "BBB": 66}                       # floor(100000/333), floor(100000/1500)
    assert all(x["action"] == "buy" and x["purpose"] == "entry" for x in s["lines"])
    assert s["buy_value"] <= 300_000 and s["cash_after"] == round(300_000 - s["buy_value"], 2)
    assert any("CCC" in f and "costs more" in f for f in s["flags"])


def test_half_exposure_halves_the_per_name_amount():
    s = bk.size(["AAA", "BBB"], {"AAA": 100.0, "BBB": 100.0}, 200_000, 0.5, {})
    assert s["per_name"] == 50_000 and [x["qty"] for x in s["lines"]] == [500, 500]


def test_rebalance_sells_first_skips_small_resizes_and_trims_big_ones():
    held = {"OLD": 40, "KEEP": 98, "TRIM": 200}
    prices = {"OLD": 500.0, "KEEP": 1000.0, "TRIM": 1000.0, "NEW": 250.0}
    s = bk.size(["KEEP", "TRIM", "NEW"], prices, 300_000, 1.0, held)
    lines = [(x["action"], x["sym"], x["qty"], x["why"]) for x in s["lines"]]
    assert lines == [("sell", "OLD", 40, "leaving"),            # leaving: all the book's shares
                     ("sell", "TRIM", 100, "trim"),             # 200 held, 100 wanted
                     ("buy", "NEW", 400, "enter")]              # KEEP: 98 vs 100 is inside the 10% band


def test_a_name_with_no_price_is_flagged_not_guessed():
    s = bk.size(["AAA", "BBB"], {"AAA": 100.0}, 200_000, 1.0, {"GONE": 10})
    assert [x["sym"] for x in s["lines"]] == ["AAA"]
    assert any("BBB" in f for f in s["flags"]) and any("GONE" in f for f in s["flags"])


def test_book_equity_needs_a_price_for_every_held_name():
    b = book(cash=1000.0, holdings={"AAA": {"code": "AAACO", "shares": 10}})
    assert b.equity({"AAA": 50.0}) == 1500.0
    with pytest.raises(ValueError):
        b.equity({})


def test_draft_trades_only_the_books_own_shares_and_drops_names_without_a_code():
    b = book(cash=200_000.0, holdings={"OLD": {"code": "OLDCO", "shares": 100}})
    d = bk.draft("2027-01", "v1", THU.date(), 1.0, ["AAA", "NOC"], {"OLD": 1000.0, "AAA": 500.0, "NOC": 100.0},
                 "close", b, {"AAA": "AAACO"}, THU)
    assert d["equity"] == 300_000 and d["per_name"] == 150_000
    assert [(x["action"], x["sym"], x["code"], x["qty"]) for x in d["lines"]] == \
        [("sell", "OLD", "OLDCO", 100), ("buy", "AAA", "AAACO", 300)]
    assert any("NOC" in f and "no ICICI code" in f for f in d["flags"])
    assert "PREVIEW" in bk.fmt(d)


# ── release ─────────────────────────────────────────────────────────────────

def live_basket(lines, drafted=THU):
    return {"month": "2027-01", "variant": "v1", "asof": "2026-12-31", "exposure": 1.0, "equity": 300_000,
            "priced": "live", "drafted_at": drafted.isoformat(), "targets": [], "per_name": 100_000,
            "buy_value": 0, "sell_value": 0, "cash_after": 0, "flags": [], "lines": lines}


def bline(qty=20, ref=1500.0, action="buy", code="INFTEC"):
    return {"sym": "INFY", "code": code, "action": action, "qty": qty, "ref": ref, "value": qty * ref, "held": 0,
            "target_qty": qty, "why": "enter", "purpose": "entry" if action == "buy" else "exit"}


def test_a_preview_or_stale_draft_cannot_be_released():
    assert "preview" in bk.releasable({**live_basket([]), "priced": "close"}, THU)
    assert "min old" in bk.releasable(live_basket([]), THU + timedelta(minutes=31))
    assert bk.releasable(live_basket([]), THU + timedelta(minutes=5)) is None


def test_release_prices_one_limit_through_the_touch_inside_the_band(tmp_path):
    b = CashBreeze()
    g = cgw(b, tmp_path)
    out = bk.release(live_basket([bline()]), g, "icici-spouse", THU)
    o = out["lines"][0]["order"]
    assert o["ok"] and o["sent"] and o["state"] == "sent"
    kw = b.calls[0][1]
    assert kw["product"] == "cash" and kw["quantity"] == "20" and float(kw["price"]) <= 1500.0 * 1.01
    assert float(kw["price"]) == pytest.approx(1503.8, abs=0.1)      # ask 1500 + 0.25%, on the 0.10 step
    bk.release(out, g, "icici-spouse", THU)                          # released lines are never sent twice
    assert len(b.calls) == 1


def test_release_skips_a_line_whose_price_moved_since_the_draft(tmp_path):
    b = CashBreeze()
    out = bk.release(live_basket([bline(ref=1470.0)]), cgw(b, tmp_path), "icici-spouse", THU)   # ask 1500 = +2.0%
    assert not out["lines"][0]["order"]["ok"] and "re-draft" in out["lines"][0]["order"]["state"]
    assert b.calls == []


def test_release_still_meets_the_gateway_caps(tmp_path):
    g = cgw(CashBreeze(), tmp_path, limits=Limits(max_cash_order=10_000, max_cash_day=100_000))
    o = bk.release(live_basket([bline()]), g, "icici-spouse", THU)["lines"][0]["order"]
    assert not o["ok"] and "REFUSED" in o["state"]
    off = cgw(CashBreeze(), tmp_path, limits=Limits())                # cash caps not set: off
    assert not bk.release(live_basket([bline()]), off, "icici-spouse", THU)["lines"][0]["order"]["ok"]


# ── fills ───────────────────────────────────────────────────────────────────

def test_paper_release_fills_in_full_at_the_limit(tmp_path):
    g = cgw(CashBreeze(), tmp_path, live=False)
    b = bk.release(live_basket([bline()]), g, "icici-spouse", THU)
    lb = book()
    bk.sync(b, g, lb, "2027-01-01")
    assert lb.shares() == {"INFY": 20} and lb.cash == pytest.approx(300_000 - 20 * b["lines"][0]["order"]["price"])
    bk.sync(b, g, lb, "2027-01-01")                                    # idempotent
    assert lb.shares() == {"INFY": 20} and len(lb.fills) == 1


class Partial:
    def __init__(self, details):
        self.details = list(details)

    def status(self, oid, ex):
        assert ex == "NSE"
        return self.details.pop(0)


def test_live_sync_books_partial_fills_once():
    b = live_basket([{**bline(qty=100), "order": {"ok": True, "sent": True, "order_id": "O1", "price": 1503.8,
                                                   "filled": 0}}])
    lb = book()
    gw = Partial([{"status": "Ordered", "quantity": "100", "pending_quantity": "40", "average_price": "1501"},
                  {"status": "Executed", "quantity": "100", "pending_quantity": "0", "average_price": "1502"}])
    bk.sync(b, gw, lb, "2027-01-01")
    assert lb.shares() == {"INFY": 60} and "still open" in b["lines"][0]["order"]["state"]
    bk.sync(b, gw, lb, "2027-01-01")
    assert lb.shares() == {"INFY": 100} and [f["qty"] for f in lb.fills] == [60, 40]
    bk.sync(b, gw, lb, "2027-01-01")                                   # final: no more status calls
    assert lb.shares() == {"INFY": 100}


def test_cancelled_orders_use_the_shapes_seen_on_the_live_account():
    # 2026-12-03, ICICI order list: a cancelled unfilled order has pending = cancelled = quantity
    assert bk.filled_qty({"status": "Cancelled", "quantity": "50", "pending_quantity": "50",
                          "cancelled_quantity": "50", "average_price": "0"}, 50) == (0, None, True)
    # partly filled then cancelled: 30 filled whichever field ICICI reduces
    for pend, canc in (("20", "20"), ("20", "0"), ("0", "20"), ("20", "50")):
        got = bk.filled_qty({"status": "Cancelled", "quantity": "50", "pending_quantity": pend,
                             "cancelled_quantity": canc, "average_price": "101"}, 50)
        assert got[0] <= 30 and got[2]
    assert bk.filled_qty({"status": "Executed", "quantity": "50", "pending_quantity": "0",
                          "cancelled_quantity": "0", "average_price": "101.5"}, 50) == (50, 101.5, True)


def test_an_unknown_order_detail_books_nothing():
    assert bk.filled_qty({"status": "weird"}, 10) == (0, None, False)
    assert bk.filled_qty({"status": "Rejected", "quantity": "10", "pending_quantity": "10"}, 10)[0::2] == (0, True)


def test_a_sell_fill_reduces_the_book_and_returns_cash():
    lb = book(cash=0.0, holdings={"OLD": {"code": "OLDCO", "shares": 10}})
    lb.apply_fill("OLD", "OLDCO", "sell", 10, 500.0, "2027-02-01", "O9")
    assert lb.shares() == {} and lb.cash == 5000.0


# ── symbol map ──────────────────────────────────────────────────────────────

class Names(CashBreeze):
    def __init__(self, reply):
        super().__init__()
        self.reply = reply

    def get_names(self, **kw):
        return self.reply


def test_icici_code_is_kept_only_on_an_exact_nse_match(tmp_path):
    ok = cgw(Names({"exchange_stock_code": "SUPREMEIND", "isec_stock_code": "SUPIND"}), tmp_path)
    assert ok.icici_code("supremeind") == "SUPIND" and ok.symbol("SUPIND") == "SUPREMEIND"
    other = cgw(Names({"exchange_stock_code": "SOMETHINGELSE", "isec_stock_code": "SUPIND"}), tmp_path)
    assert other.icici_code("SUPIND") is None                          # matched ICICI's short name, not NSE's
    assert cgw(Names({"Status": 500, "Error": "not found"}), tmp_path).icici_code("NOPE") is None
