"""Cash (delivery) equity orders through core/orders (momentum go-live, G2). Fake broker only."""

import json
from datetime import datetime

import pytest

from core.orders.checks import CASH_EXPIRY, Context, Intent, Limits, cash_tick, check
from core.orders.gateway import IST, Gateway
from tests.unit.test_order_gateway import FakeBreeze

THU = datetime(2027, 1, 7, 9, 20, tzinfo=IST)
ON = Limits(max_cash_order=40_000, max_cash_day=1_000_000)
KEY = ("INFTEC", CASH_EXPIRY, "others", 0.0)


def buy(qty=20, price=1500.0, **kw):
    return Intent(**{**dict(account="icici-spouse", product="cash", code="INFTEC", expiry=CASH_EXPIRY,
                            action="buy", qty=qty, price=price, purpose="entry"), **kw})


def ctx(**kw):
    return Context(**{**dict(now=THU, lot=1, bid=1499.9, ask=1500.0, quote_age_s=1.0, tick=0.10), **kw})


# ── checks ──────────────────────────────────────────────────────────────────

def test_cash_is_off_until_the_config_sets_a_cap():
    assert any("cash orders are off" in r for r in check(buy(), ctx()))
    assert check(buy(), ctx(), ON) == []


def test_cash_buy_is_capped_per_order_and_per_day():
    assert any("per-order cap" in r for r in check(buy(qty=30), ctx(), ON))          # Rs45,000
    assert any("daily cap" in r for r in check(buy(), ctx(cash_bought_today=990_000), ON))


def test_no_short_selling_in_cash():
    sell = buy(action="sell", purpose="entry", price=1499.9)
    assert any("no short selling" in r for r in check(sell, ctx(), ON))
    exit_none = buy(action="sell", purpose="exit", price=1499.9)
    assert any("must reduce" in r for r in check(exit_none, ctx(), ON))
    assert check(exit_none, ctx(positions={KEY: 20}), ON) == []
    assert any("more than the 10 held" in r for r in check(exit_none, ctx(positions={KEY: 10}), ON))


def test_cash_order_shape():
    assert any("no expiry" in r for r in check(buy(right="call"), ctx(), ON))
    assert any("plain limit" in r for r in check(buy(trigger=1490.0), ctx(), ON))
    assert any("must be an entry" in r for r in check(buy(purpose="stop", action="sell", price=1499.9),
                                                         ctx(positions={KEY: 20}), ON))


def test_cash_has_its_own_daily_count_and_no_lot_cap():
    lim = Limits(max_cash_order=10_000_000, max_cash_day=10_000_000, max_cash_orders_per_day=2)
    assert check(buy(qty=5000), ctx(orders_today=40), lim) == []                    # F&O cap full: cash still goes
    assert any("cash orders sent today" in r for r in check(buy(), ctx(cash_orders_today=2), lim))


def test_cash_still_meets_the_band_hours_and_kill_switch():
    assert any("over the ask" in r for r in check(buy(price=1530.0), ctx(), ON))
    assert any("market closed" in r for r in check(buy(), ctx(now=THU.replace(hour=16)), ON))
    assert any("kill switch" in r for r in check(buy(), ctx(kill_switch=True), ON))
    assert any("not allowed" in r for r in check(buy(account="son"), ctx(), ON))


@pytest.mark.parametrize("price,tick", [(120, 0.05), (800, 0.05), (1500, 0.10), (7000, 0.50), (15000, 1.0), (60000, 5.0)])
def test_cash_tick_is_a_multiple_of_every_finer_step(price, tick):
    assert cash_tick(price) == tick


# ── gateway ─────────────────────────────────────────────────────────────────

class CashBreeze(FakeBreeze):
    def __init__(self, holdings=(), **kw):
        super().__init__(bid=1499.9, ask=1500.0, **kw)
        self.holdings = list(holdings)
        self.quote_kw = None

    def get_portfolio_holdings(self, **kw):
        assert kw.get("exchange_code") == "NSE"
        return {"Status": 200, "Success": self.holdings}

    def get_quotes(self, **kw):
        self.quote_kw = kw
        return super().get_quotes(**kw)


def cgw(client, tmp_path, live=True, limits=ON):
    return Gateway(client, live=live, limits=limits, journal=tmp_path / "orders.jsonl",
                   kill_switch=tmp_path / "ORDERS_OFF", clock=lambda: THU, fo_master=tmp_path / "none.csv")


def test_cash_buy_goes_to_nse_as_delivery(tmp_path):
    b = CashBreeze()
    r = cgw(b, tmp_path).place(buy(price=1500.03))
    assert r.ok and r.sent
    kind, kw = b.calls[0]
    assert kw["exchange_code"] == "NSE" and kw["product"] == "cash" and kw["order_type"] == "limit"
    assert kw["price"] == "1500.10" and "expiry_date" not in kw                    # snapped up to the 0.10 step
    assert b.quote_kw["exchange_code"] == "NSE" and b.quote_kw["product_type"] == "cash"


def test_cash_sell_reads_demat_holdings(tmp_path):
    b = CashBreeze(holdings=[{"stock_code": "INFTEC", "quantity": "20"}])
    g = cgw(b, tmp_path)
    assert g.place(buy(action="sell", purpose="exit", price=1499.9)).ok
    assert not g.place(buy(action="sell", purpose="exit", qty=21, price=1499.9)).ok


def test_daily_cash_total_counts_earlier_buys_in_the_journal(tmp_path):
    b = CashBreeze()
    g = cgw(b, tmp_path, limits=Limits(max_cash_order=40_000, max_cash_day=60_000))
    assert g.place(buy()).ok                                                        # Rs30,000
    assert g.place(buy()).ok                                                        # Rs60,000
    r = g.place(buy(qty=1))
    assert not r.ok and any("daily cap" in x for x in r.reasons)
    assert g.cash_today()[0] == 2 and g.orders_today() == 0                         # F&O count untouched


def test_paper_rehearsal_meets_the_same_daily_cap(tmp_path):
    g = cgw(CashBreeze(), tmp_path, live=False, limits=Limits(max_cash_order=40_000, max_cash_day=45_000))
    assert g.place(buy()).order_id == "paper"
    assert not g.place(buy()).ok
    recs = [json.loads(x) for x in (tmp_path / "orders.jsonl").read_text().splitlines()]
    assert [r["ok"] for r in recs] == [True, False] and not any(r["sent"] for r in recs)
