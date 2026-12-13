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


def test_premium_trail_moves_sl_in_steps():
    # buy at 100, SL 20%: every full 10% rise moves the SL 10 points of entry; it never loosens
    bars = {"09:21": [0, 100, 105, 99, 104], "09:22": [0, 104, 121, 103, 118], "09:23": [0, 118, 119, 101, 102],
            "09:24": [0, 102, 103, 90, 95]}
    leg = Leg("buy", "option", "CE", sl_pct=20, trail_pct=(10, 10))
    # after 09:22 the best is 121: 2 steps -> SL 100; 09:23 low 101 holds, 09:24 opens 102 and trades through 100
    assert B._premium_path(bars, leg, 100.0, "09:21", "09:30") == (100.0, "tsl", "09:24")
    sell = Leg("sell", "option", "PE", sl_pct=30, trail_pct=(20, 10))
    sbars = {"09:21": [0, 100, 101, 79, 80], "09:22": [0, 80, 125, 78, 120]}    # 21% fall -> 1 step: SL 120
    assert B._premium_path(sbars, sell, 100.0, "09:21", "09:30") == (120.0, "tsl", "09:22")
    assert B._premium_path(sbars, Leg("sell", "option", "PE", sl_pct=30), 100.0, "09:21", "09:30") is None


def test_parse_trails():
    s = parse(BASE | {"index_trail": {"trigger_atr": 0.6, "keep": 0.5},
                      "legs": [dict(action="buy", kind="option", right="CE", sl_pct=30, trail_pct=[20, 10])]})
    assert s.index_trail == (0.6, 0.5) and s.legs[0].trail_pct == (20.0, 10.0)
    for bad in ({"index_trail": {"trigger_atr": 0.6, "keep": 1.2}}, {"index_trail": {"keep": 0.5}},
                {"legs": [dict(action="buy", kind="option", right="CE", trail_pct=[20, 10])]}):        # trail needs an SL
        with pytest.raises(SpecError):
            parse(BASE | bad)


def _mk(o, h, l, c, atr=10.0):
    from datetime import datetime, time, timedelta
    import pandas as pd
    d = date(2026, 1, 5)
    n = len(c)
    ts = [datetime(2026, 1, 5, 9, 15) + timedelta(minutes=3 * k) for k in range(n)]
    return B.Market("NIFTY", 3, ts, [d] * n, [x.time() for x in ts], np.array(o, float), np.array(h, float),
                    np.array(l, float), np.array(c, float), {d: list(range(n))}, pd.DataFrame({"p_atr": [atr]}, index=[d]),
                    [d], {d: [date(2026, 1, 6)]})


def test_index_trail_locks_part_of_the_move():
    # entry close 100 at bar 0; ATR 10; trigger 0.6 ATR = 6 points, keep half of the best move
    m = _mk(o=[100, 101, 107, 108, 104], h=[100, 103, 110, 108, 104], l=[100, 100, 106, 105, 103], c=[100, 102, 108, 106, 103])
    spec = parse(BASE | {"index_trail": {"trigger_atr": 0.6, "keep": 0.5}, "window": {"first": "09:18", "last": "15:00", "square_off": "15:15"}})
    ex = np.zeros(5, bool)
    # bar 2 high 110 -> peak 10 -> stop 105 from bar 3; bar 3 low 105 touches it
    assert B.exit_from(m, spec, ex, m.d[0], 0) == (3, "trail", 105.0)
    # a short side (buy PE): mirrored
    sp = parse(BASE | {"index_trail": {"trigger_atr": 0.6, "keep": 0.5}, "legs": [dict(action="buy", kind="option", right="PE")]})
    m2 = _mk(o=[100, 99, 93, 92, 96], h=[100, 100, 94, 95, 97], l=[100, 97, 90, 92, 96], c=[100, 98, 92, 94, 96])
    assert B.exit_from(m2, sp, ex, m2.d[0], 0) == (3, "trail", 95.0)
    # below the trigger nothing changes
    m3 = _mk(o=[100, 101, 103, 102, 101], h=[100, 103, 105, 103, 101], l=[100, 100, 102, 100, 99], c=[100, 102, 104, 101, 100])
    assert B.exit_from(m3, spec, ex, m3.d[0], 0)[1] == "square_off"
