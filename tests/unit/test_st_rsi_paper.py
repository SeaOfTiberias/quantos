"""ST-RSI NIFTY forward paper: decision rules on synthetic bars (indicators stubbed)."""
from datetime import date, datetime, timedelta

import numpy as np
import pytest

from core.ops import st_rsi_paper as P

D = date(2027, 1, 4)


def bars(closes, start=datetime(2027, 1, 4, 9, 15), lows=None):
    out = []
    for i, c in enumerate(closes):
        lo = lows[i] if lows else c - 5
        out.append(P.Bar(start + timedelta(minutes=3 * i), c, c + 5, lo, c))
    return out


@pytest.fixture
def stub(monkeypatch):
    def set_(st, rsi):
        monkeypatch.setattr(P, "indicators", lambda b: (np.array(st[:len(b)], float), np.array(rsi[:len(b)], float)))
    return set_


def test_forming_bar_is_dropped():
    b = bars([100, 101, 102])
    assert len(P.completed(b, datetime(2027, 1, 4, 9, 23))) == 2     # 09:21 bar closes 09:24


def test_enters_on_first_qualifying_close_above_prev_high(stub):
    stub([-1, -1, -1, -1], [65, 75, 75, 75])
    st = P.new_state(D)
    b = bars([24990, 25010, 25020, 25030])
    act = P.decide(st, b, prev_high=25000, atr=200, now=datetime(2027, 1, 4, 9, 21, 25))   # the on-time run
    assert act["action"] == "enter" and act["bar"] == "09:18"            # 09:15 has RSI 65; 09:18 closes 25010 > 25000
    assert act["stop"] == pytest.approx(25010 - 50) and act["strike"] == 25000
    assert st["last_bar"] == "09:18"


def test_signal_seen_late_is_missed_not_entered(stub):
    # 12-15: the job came back at 09:30 after a dead token and saw the 09:18 bar's signal 9 minutes late
    stub([-1, -1, -1, -1], [65, 75, 75, 75])
    b = bars([24990, 25010, 25020, 25030])
    act = P.decide(P.new_state(D), b, prev_high=25000, atr=200, now=datetime(2027, 1, 4, 9, 30))
    assert act["action"] == "missed" and act["bar"] == "09:18" and act["late_min"] == 9.0
    act = P.decide(P.new_state(D), b, prev_high=25000, atr=200, now=datetime(2027, 1, 4, 9, 25))   # 4.0 min: still on time
    assert act["action"] == "enter"


def test_brief_lists_missed_signals():
    m = [dict(date="2027-01-04", signal_bar="09:18", late_min=9.5)]
    L = P.brief_lines([], {"date": "2027-01-04", "position": None}, "2027-01-04", m)
    assert any("MISSED signal on the 09:18 bar" in x for x in L) and "1 missed signals" in L[-1]


def test_no_entry_below_prev_high_or_after_trade(stub):
    stub([-1] * 4, [80] * 4)
    st = P.new_state(D)
    assert P.decide(st, bars([24900, 24950, 24960, 24970]), 25000, 200, datetime(2027, 1, 4, 9, 30)) is None
    st = P.new_state(D) | {"traded": True}
    assert P.decide(st, bars([25100] * 4), 25000, 200, datetime(2027, 1, 4, 9, 30)) is None


def test_no_entry_after_15_00_close(stub):
    stub([-1] * 3, [80] * 3)
    st = P.new_state(D)
    late = bars([25100] * 3, start=datetime(2027, 1, 4, 15, 0))         # closes 15:03, 15:06, 15:09
    assert P.decide(st, late, 25000, 200, datetime(2027, 1, 4, 15, 10)) is None


def test_exit_stop_then_supertrend_then_eod(stub):
    pos = dict(stop=24950.0)
    stub([-1, -1, 1], [75, 75, 40])
    st = P.new_state(D) | {"traded": True, "position": pos, "last_bar": "09:15"}
    act = P.decide(st, bars([25010, 25000, 24990], lows=[25000, 24940, 24980]), 25000, 200, datetime(2027, 1, 4, 9, 30))
    assert act == dict(action="exit", reason="stop", bar="09:18", index=24950.0)
    st = P.new_state(D) | {"traded": True, "position": pos, "last_bar": "09:15"}
    act = P.decide(st, bars([25010, 25000, 24990], lows=[25000, 24990, 24980]), 25000, 200, datetime(2027, 1, 4, 9, 30))
    assert act["reason"] == "st" and act["bar"] == "09:21"
    stub([-1] * 3, [75] * 3)
    st = P.new_state(D) | {"traded": True, "position": pos, "last_bar": "15:00"}
    act = P.decide(st, bars([25010] * 3, start=datetime(2027, 1, 4, 15, 6)), 25000, 200, datetime(2027, 1, 4, 15, 16))
    assert act["reason"] == "eod" and act["bar"] == "15:12"


def test_pending_exit_is_retried_first(stub):
    stub([-1], [75])
    pend = dict(action="exit", reason="st", bar="10:00", index=25000.0)
    st = P.new_state(D) | {"position": {"stop": 1}, "pending_exit": pend}
    assert P.decide(st, bars([25000]), 25000, 200, datetime(2027, 1, 4, 10, 30)) is pend


def test_fills_and_contract():
    row = dict(bid=99.5, ask=100.0, ltp=99.8)
    assert P.fill(row, "buy") == (100.0, "ask") and P.fill(row, "sell") == (99.5, "bid")
    assert P.fill(dict(bid=0, ask=0, ltp=12.0), "sell") == (12.0, "ltp (no quote)")
    assert P.fill({}, "buy") == (None, "no price")
    assert P.current_week([date(2027, 1, 11), date(2027, 1, 4), date(2027, 1, 18)], D) == date(2027, 1, 4)
    rows = [dict(option_type="CE", strike=24950), dict(option_type="CE", strike=25000), dict(option_type="PE", strike=25010)]
    assert P.pick_row(rows, 25010)["strike"] == 25000


def test_close_trade_and_brief_no_means_before_review():
    pos = dict(date="2027-01-04", strike=25000, expiry="2027-01-06", index=25010.0, entry_px=100.0,
               entry_time="09:21:25", entry_how="ask")
    tr = P.close_trade(pos, 120.0, "bid", dict(bar="10:00", reason="st", index=25060.0), datetime(2027, 1, 4, 10, 3))
    assert tr["net_pts"] == pytest.approx(20.0 - tr["cost_pts"], abs=0.01) and 0 < tr["cost_pts"] < 1
    assert tr["net_rs_lot"] == pytest.approx(tr["net_pts"] * 65, abs=1)
    lines = P.brief_lines([tr], None, "2027-01-04")
    assert any("1 of 40 closed trades (no means" in x for x in lines)
    assert not any("mean" in x and "no means" not in x for x in lines)
