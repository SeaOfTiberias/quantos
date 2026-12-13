"""Builder: rule validation, condition evaluation, premium SL/TP path, option charges, trade arithmetic."""
from datetime import date

import numpy as np
import pytest

from core.builder import engine as B
from core.builder.spec import Leg, SpecError, parse

BASE = dict(name="t", underlying="NIFTY", timeframe=3,
            indicators=dict(st=dict(type="supertrend", period=10, mult=2), rsi=dict(type="rsi", period=14),
                            bb=dict(type="bb", period=20, mult=2)),
            entry=dict(all=[["close", ">", "st"], ["rsi", ">", 70], ["close", ">", "pivot.r1"], ["close", ">", "bb.upper"]]),
            exit=dict(any=[["close", "<", "st"]]),
            legs=[dict(action="buy", kind="option", right="CE")])


def test_parse_quantman_setup():
    s = parse(BASE)
    assert s.underlying == "NIFTY" and s.timeframe == 3 and s.max_trades_per_day == 1
    assert s.legs[0] == Leg("buy", "option", "CE") and s.legs[0].sign == 1
    assert Leg("sell", "option", "PE").sign == 1 and Leg("buy", "option", "PE").sign == -1


@pytest.mark.parametrize("bad", [
    dict(underlying="SENSEX"),
    dict(timeframe=15),
    dict(entry=dict(all=[["close", ">", "macd"]])),                       # undefined indicator
    dict(entry=dict(all=[["close", "=>", "st"]])),                        # bad operator
    dict(entry=dict(all=[["close", ">", "bb"]])),                         # bollinger needs a field
    dict(entry=dict(all=[["close", ">", "pivot.r9"]])),
    dict(legs=[dict(action="buy", kind="future")]),                       # futures need 5m
    dict(legs=[dict(action="buy", kind="option", right="XX")]),
    dict(max_trades_per_day=9),
    dict(window=dict(first="09:10", last="15:00", square_off="15:15")),
])
def test_parse_rejects(bad):
    with pytest.raises(SpecError):
        parse(BASE | bad)


def test_evaluate_groups_and_crosses():
    ops = dict(close=np.array([1.0, 3.0, 2.0, 4.0]), x=np.array([2.0, 2.0, 2.5, 2.5]))
    assert B.evaluate(["close", ">", "x"], ops, 4).tolist() == [False, True, False, True]
    assert B.evaluate(["close", "crosses_above", "x"], ops, 4).tolist() == [False, True, False, True]
    assert B.evaluate(["close", "crosses_below", "x"], ops, 4).tolist() == [False, False, True, False]
    g = dict(any=[["close", ">", 3.5], dict(all=[["close", ">", "x"], ["close", "<", 3.5]])])
    assert B.evaluate(g, ops, 4).tolist() == [False, True, False, True]
    ops["n"] = np.array([np.nan, 1, 1, 1.0])
    assert B.evaluate(["close", ">", "n"], ops, 4).tolist() == [False, True, True, True]


def test_supertrend_line_and_direction():
    h = np.array([10, 11, 12, 13, 14, 15, 9, 8, 7, 6.0]); l = h - 1; c = h - 0.5
    d, line = B.supertrend(h, l, c, 3, 1.0)
    assert np.isnan(d[0]) and set(np.unique(d[~np.isnan(d)])) <= {-1.0, 1.0}
    assert d[5] == -1 and d[9] == 1                                       # up on the rise, down after the drop


def test_premium_path_stop_and_target():
    bars = {"09:21": [0, 100, 101, 99, 100], "09:22": [0, 100, 104, 96, 97], "09:23": [0, 80, 85, 78, 80], "09:24": [0, 90, 130, 89, 120]}
    buy_sl = Leg("buy", "option", "CE", sl_pct=20)
    assert B._premium_path(bars, buy_sl, 100.0, "09:21", "09:30") == (80.0, "sl", "09:23")   # gaps through 80: open
    buy_tp = Leg("buy", "option", "CE", tp_pct=25)
    assert B._premium_path(bars, buy_tp, 100.0, "09:21", "09:30") == (125.0, "tp", "09:24")
    sell_sl = Leg("sell", "option", "PE", sl_pct=3)
    assert B._premium_path(bars, sell_sl, 100.0, "09:21", "09:30") == (103.0, "sl", "09:22")
    assert B._premium_path(bars, buy_tp, 100.0, "09:21", "09:24") is None                    # exit comes first


def test_option_charges_sale_pays_stt():
    assert B.option_charges(120.0, 90.0) > B.option_charges(90.0, 120.0)
    assert 0 < B.option_charges(100.0, 100.0) < 0.5


def test_trade_net_and_rupees():
    f1 = B.LegFill(0, "c", 100.0, 120.0, "exit", 20.0, 0.5, 0.2, 1)
    f2 = B.LegFill(1, "p", 80.0, 70.0, "exit", 10.0, 0.4, 0.2, 2)
    t = B.Trade(date(2026, 1, 5), 1, "09:30", "10:30", "exit", 25000.0, 25100.0, [f1, f2], 65)
    assert t.net_pts == pytest.approx(19.5 + 2 * 9.6)
    assert t.net == pytest.approx(t.net_pts / 25000 * 1e4)
    assert t.rupees == pytest.approx(t.net_pts * 65)


def test_choose_expiry():
    xs = [date(2026, 1, 6), date(2026, 1, 13), date(2026, 1, 20), date(2026, 1, 27), date(2026, 2, 24)]
    assert B.choose_expiry(xs, "current") == date(2026, 1, 6)
    assert B.choose_expiry(xs, "next") == date(2026, 1, 13)
    assert B.choose_expiry(xs, "monthly") == date(2026, 1, 27)
