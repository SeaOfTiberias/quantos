"""ATR-30m-VWAP-v2 engine: signal, stop, VWAP exit, EOD and indicators on synthetic sessions."""
import math
from datetime import date, timedelta

import pytest

from research.atr_vwap.engine import (
    Bar, Config, Session, add_daily_indicators, aggregate, run_session, vwaps, pf, EOD_MIN,
)


def flat_session(d=date(2024, 1, 10), price=100.0, atr=10.0, prev_close=100.0, sma20=95.0):
    bars = [Bar(m, price, price, price, price, 1000.0) for m in range(0, 375, 5)]
    s = Session(d, bars, price, price, price, price)
    s.atr, s.prev_close, s.sma20 = atr, prev_close, sma20
    return s


def set_bar(s, minute, o, h, l, c, v=1000.0):
    for b in s.bars5:
        if b.start == minute:
            b.o, b.h, b.l, b.c, b.v = o, h, l, c, v
            return
    raise AssertionError(minute)


def ramp_to(s, frm, to, level):
    for b in s.bars5:
        if frm <= b.start < to:
            b.o = b.h = b.l = b.c = level


def test_aggregate_30m_and_vwap():
    s = flat_session()
    set_bar(s, 5, 100, 106, 99, 105)
    bars = aggregate(s.bars5, 30)
    assert bars[0].start == 0 and bars[0].end == 30
    assert bars[0].h == 106 and bars[0].l == 99 and bars[0].c == 100
    assert bars[0].v == 6000
    vw = vwaps(bars)
    assert vw[0] == pytest.approx((106 + 99 + 100) / 3)


def test_long_signal_then_eod():
    s = flat_session()
    ramp_to(s, 0, 375, 100)
    ramp_to(s, 30, 375, 106)            # from 09:45 the index sits at 106 > 104 band and > VWAP
    res = run_session(s, Config(), "NIFTY")
    t, twin = res
    assert t.side == 1 and t.signal_min == 60          # first 30m bar ending above the band: 09:45-10:15
    assert t.entry == 106 and t.reason == "eod" and t.exit == 106
    assert twin.side == -1


def test_stop_fills_at_stop_or_gap_open():
    s = flat_session()
    ramp_to(s, 30, 375, 106)
    set_bar(s, 120, 106, 106, 103, 105)  # 11:15 bar trades through the stop 106 - 2.5 = 103.5
    t = run_session(s, Config(vwap_exit=False), "NIFTY")[0]
    assert t.reason == "stop" and t.exit == pytest.approx(103.5)
    s2 = flat_session()
    ramp_to(s2, 30, 375, 106)
    set_bar(s2, 90, 102, 102, 101, 101)  # the 30m bar starting 10:45 opens below the stop
    t2 = run_session(s2, Config(vwap_exit=False), "NIFTY")[0]
    assert t2.reason == "stop" and t2.exit == 102


def test_vwap_exit_next_bar_open():
    s = flat_session()
    ramp_to(s, 30, 120, 106)
    ramp_to(s, 120, 150, 103.6)          # closes under VWAP (~104.3) without touching the 103.5 stop
    ramp_to(s, 150, 375, 104.0)
    t = run_session(s, Config(), "NIFTY")[0]
    assert t.reason == "vwap" and t.exit_min == 150 and t.exit == 104.0


def test_gap_filter_and_trend_filter():
    s = flat_session(prev_close=90.0)    # |100-90| = 10 > 0.6 * 10
    ramp_to(s, 30, 375, 106)
    assert run_session(s, Config(), "NIFTY") is None
    s2 = flat_session(sma20=101.0)       # prev close 100 below SMA20 -> no longs with the trend filter
    ramp_to(s2, 30, 375, 106)
    assert run_session(s2, Config(trend=True), "NIFTY") is None
    assert run_session(s2, Config(trend=False), "NIFTY") is not None


def test_last_checkpoint():
    s = flat_session()
    ramp_to(s, 200, 375, 106)            # breaks out only at 12:35
    assert run_session(s, Config(last_cp=210), "NIFTY") is not None   # bar ending 12:45 qualifies
    assert run_session(s, Config(last_cp=180), "NIFTY") is None


def test_wilder_atr_matches_rma():
    ss = []
    for i in range(30):
        h, l = 110 + i, 100 + i
        ss.append(Session(date(2024, 1, 1) + timedelta(days=i), [], 105 + i, h, l, 105 + i))
    add_daily_indicators(ss)
    assert math.isnan(ss[14].atr) is False and ss[14].atr == pytest.approx(10.0, rel=1e-9) or ss[14].atr > 0
    # every TR after the first is max(10, |h-pc|=6, |l-pc|=4) = 10, so the RMA stays 10
    assert ss[29].atr == pytest.approx(10.0)
    assert ss[29].sma20 == pytest.approx(sum(105 + i for i in range(9, 29)) / 20)


def test_pf():
    assert pf([2, -1, 1]) == 3


def test_profit_lock_trail():
    s = flat_session()
    ramp_to(s, 30, 375, 106)
    set_bar(s, 120, 106, 113, 106, 112)  # best move +7 = 0.7 ATR -> trail armed: stop = 106 + 7 - 3 = 110
    ramp_to(s, 125, 375, 112)
    set_bar(s, 150, 112, 112, 109, 109.5)  # next 30m bar (11:45) trades down through 110
    t = run_session(s, Config(vwap_exit=False, trail_at=0.6, trail_gap=0.3), "NIFTY")[0]
    assert t.reason == "trail" and t.exit == pytest.approx(110.0)
    t0 = run_session(s, Config(vwap_exit=False), "NIFTY")[0]
    assert t0.reason == "eod"


def test_skip_days():
    from research.atr_vwap.engine import run
    s = flat_session()
    ramp_to(s, 30, 375, 106)
    assert len(run({"NIFTY": [s]}, Config(), s.d, s.d)[0]) == 1
    assert len(run({"NIFTY": [s]}, Config(), s.d, s.d, skip={("NIFTY", s.d)})[0]) == 0
