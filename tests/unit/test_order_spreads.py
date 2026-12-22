"""core/orders/spreads.py -- spread open/close through the gateway, against a fake Breeze; nothing reaches a broker."""

from datetime import date

from core.orders import spreads as SP
from core.orders.gateway import Gateway
from tests.unit.test_order_gateway import MON
from tests.unit.test_qorder import OptBreeze

EXP = date(2026, 11, 23)


class Moving(OptBreeze):
    """Quotes that move after each order: the 2026-12-22 case (the long's ask ran while it was being worked)."""
    def __init__(self, path, **kw):
        super().__init__(**kw)
        self.path = list(path)            # successive (bid, ask) for the long strike 820

    def get_quotes(self, **kw):
        if float(kw.get("strike_price") or 0) == 820.0 and self.path:
            bid, ask = self.path[0] if len(self.path) == 1 else self.path.pop(0)
            return {"Status": 200, "Success": [{"best_bid_price": bid, "best_offer_price": ask, "right": kw.get("right")}]}
        return super().get_quotes(**kw)


def gw(b, tmp_path, live=True):
    g = Gateway(b, live=live, journal=tmp_path / "orders.jsonl", kill_switch=tmp_path / "ORDERS_OFF",
                clock=lambda: MON, fo_master=tmp_path / "no_master.csv")
    g._lots["INDHOT"] = 1000
    return g


NOSLEEP = dict(sleep=lambda s: None, wait_s=2, tries=3)


def test_open_buys_long_then_sells_short(tmp_path):
    b = OptBreeze(fill_after=1)
    r = SP.open_spread(gw(b, tmp_path), "INDHOT", EXP, "call", 820, 860, 1000, max_debit=8.0, **NOSLEEP)
    assert r["ok"] and r["debit_quote"] == round(13.1 - 5.3, 2)
    places = [c[1] for c in b.calls if c[0] == "place"]
    assert [(p["action"], p["strike_price"]) for p in places] == [("buy", "820"), ("sell", "860")]


def test_open_refused_over_max_debit_sends_nothing(tmp_path):
    b = OptBreeze(fill_after=1)
    r = SP.open_spread(gw(b, tmp_path), "INDHOT", EXP, "call", 820, 860, 1000, max_debit=7.0, **NOSLEEP)
    assert not r["ok"] and r["stage"] == "quote" and b.calls == []


def test_long_leg_not_chased_past_the_cap(tmp_path):
    # first ask 13.1 (debit 7.8 <= 8.0), unfilled; then the ask runs to 13.6, past the cap 8.0 + 5.3 = 13.3
    b = Moving([(12.9, 13.1), (12.9, 13.1), (13.4, 13.6)], fill_after=99)
    r = SP.open_spread(gw(b, tmp_path), "INDHOT", EXP, "call", 820, 860, 1000, max_debit=8.0, **NOSLEEP)
    assert not r["ok"] and r["stage"] == "long"
    assert "not chased" in r["reasons"][0]
    prices = [float(c[1]["price"]) for c in b.calls if c[0] == "place"]
    assert prices and max(prices) <= 13.3
    assert all(c[1]["action"] == "buy" for c in b.calls if c[0] == "place")     # the short never went


def test_close_buys_back_short_first(tmp_path):
    b = OptBreeze(fill_after=1, positions=[
        {"stock_code": "INDHOT", "action": "Buy", "quantity": "1000", "product_type": "Options",
         "expiry_date": "23-Nov-2026", "right": "Call", "strike_price": "820"},
        {"stock_code": "INDHOT", "action": "Sell", "quantity": "1000", "product_type": "Options",
         "expiry_date": "23-Nov-2026", "right": "Call", "strike_price": "860"}])
    r = SP.close_spread(gw(b, tmp_path), "INDHOT", EXP, "call", 820, 860, 1000, **NOSLEEP)
    assert r["ok"], r
    places = [c[1] for c in b.calls if c[0] == "place"]
    assert [(p["action"], p["strike_price"]) for p in places] == [("buy", "860"), ("sell", "820")]
    assert places[0]["price"] == "5.50" and places[1]["price"] == "12.90"        # ask to buy back, bid to sell


def test_close_refused_when_nothing_is_held(tmp_path):
    b = OptBreeze(fill_after=1)
    r = SP.close_spread(gw(b, tmp_path), "INDHOT", EXP, "call", 820, 860, 1000, **NOSLEEP)
    assert not r["ok"] and r["stage"] == "short" and b.calls == []


def test_paper_close_journals_and_sends_nothing(tmp_path):
    b = OptBreeze(fill_after=1, positions=[
        {"stock_code": "INDHOT", "action": "Buy", "quantity": "1000", "product_type": "Options",
         "expiry_date": "23-Nov-2026", "right": "Call", "strike_price": "820"}])
    r = SP.close_single(gw(b, tmp_path, live=False), "INDHOT", EXP, "call", 820, 1000, **NOSLEEP)
    assert r["ok"] and not r["legs"][0]["sent"] and b.calls == []


def _rows():
    return [dict(key=("WAAENE", date(2026, 12, 29), "put", 1920.0), qty=175, avg=34.5),
            dict(key=("WAAENE", date(2026, 12, 29), "put", 1820.0), qty=-175, avg=8.8),
            dict(key=("TCS", date(2026, 12, 29), "call", 4000.0), qty=-50, avg=20.0),
            dict(key=("INDHOT", date(2026, 12, 29), "others", 0.0), qty=1000, avg=782.0)]


def test_group_positions_pairs_spreads_and_skips_futures():
    g = SP.group_positions(_rows())
    assert [x["kind"] for x in g] == ["single", "spread"]
    s = g[1]
    assert (s["long_k"], s["short_k"], s["qty"], s["right"]) == (1920.0, 1820.0, 175, "put")
    assert s["id"] == "WAAENE|2026-12-29|put|1920|1820|175"


def test_group_unequal_sizes_stay_single():
    rows = _rows()[:2]
    rows[1] = dict(rows[1], qty=-350)
    assert [x["kind"] for x in SP.group_positions(rows)] == ["single", "single"]


def test_close_value_spread_matches_the_2026_12_22_exit():
    s = SP.group_positions(_rows())[1]
    v = SP.close_value(s, {1920.0: {"bid": 45.15, "ask": 45.6}, 1820.0: {"bid": 10.9, "ask": 11.15}})
    assert v["per_share"] == 34.0 and v["cost_per_share"] == 25.7
    assert v["value"] == 5950.0 and v["pnl"] == 1452.5


def test_close_value_short_single_and_missing_quote():
    t = SP.group_positions(_rows())[0]
    v = SP.close_value(t, {4000.0: {"bid": 14.0, "ask": 15.0}})
    assert v["per_share"] == -15.0 and v["pnl"] == 250.0              # sold at 20, buy back at 15, x50
    assert SP.close_value(t, {})["pnl"] is None
