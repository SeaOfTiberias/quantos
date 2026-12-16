"""ST-RSI round F forward paper: decision rules on synthetic bars (indicators stubbed), legs, charges, cells."""
from datetime import date, datetime, timedelta

import numpy as np
import pytest

from core.ops import st_rsi_f_paper as F

D = date(2027, 1, 4)


def bars(closes, start=datetime(2027, 1, 4, 9, 15)):
    return [F.Bar(start + timedelta(minutes=3 * i), c, c + 5, c - 5, c) for i, c in enumerate(closes)]


@pytest.fixture
def stub(monkeypatch):
    def set_(st, rsi, bbu):
        monkeypatch.setattr(F, "indicators", lambda b: (np.array(st[:len(b)], float), np.array(rsi[:len(b)], float),
                                                        np.array(bbu[:len(b)], float)))
    return set_


def test_r1_is_traditional_floor_pivot():
    assert F.pivot_r1(110, 90, 100) == pytest.approx(2 * 100 - 90)


def test_entry_needs_all_four_conditions(stub):
    # bar 0: RSI 65; bar 1: close under R1; bar 2: close under BB upper; bar 3: Supertrend down; bar 4: all four
    stub([-1, -1, -1, 1, -1], [65, 75, 75, 75, 75], [0, 0, 25100, 0, 0])
    st = F.new_state(D)
    act = F.decide(st, bars([25050, 24990, 25050, 25050, 25060]), r1=25000, step=50, now=datetime(2027, 1, 4, 9, 30, 25))
    assert act["action"] == "enter" and act["bar"] == "09:27" and act["strike"] == 25050


def test_reentry_after_exit_and_max_three(stub):
    stub([-1] * 10, [80] * 10, [0] * 10)
    st = F.new_state(D) | {"n_trades": 3}
    assert F.decide(st, bars([25100] * 10), 25000, 50, datetime(2027, 1, 4, 9, 50)) is None
    st = F.new_state(D) | {"n_trades": 1, "last_bar": "09:21"}           # previous trade exited on the 09:21 bar
    act = F.decide(st, bars([25100] * 10), 25000, 50, datetime(2027, 1, 4, 9, 27, 25))
    assert act["action"] == "enter" and act["bar"] == "09:24"


def test_late_signal_is_missed_and_its_ghost_exits_like_a_trade(stub):
    # signal on the 09:18 bar seen at 09:30 (job down): missed; the ghost then exits on the Supertrend flip
    stub([-1, -1, -1, -1, -1, 1], [80] * 6, [0] * 6)
    st = F.new_state(D)
    act = F.decide(st, bars([25100] * 6), 25000, 50, datetime(2027, 1, 4, 9, 30, 30))
    assert act["action"] == "missed" and act["bar"] == "09:15" and act["late_min"] > F.MAX_LATE_MIN
    st |= {"n_trades": 1, "position": dict(ghost=True, n_in_day=1)}
    act = F.decide(st, bars([25100] * 6), 25000, 50, datetime(2027, 1, 4, 9, 33, 25))
    assert act == dict(action="exit", reason="st", bar="09:30", index=25100)


def test_brief_shows_missed_and_ignores_ghost_position():
    m = [dict(date="2027-01-04", index_name="BANKNIFTY", n_in_day=1, signal_bar="09:18", late_min=9.5)]
    states = {"BANKNIFTY": dict(date="2027-01-04", position=dict(ghost=True, n_in_day=1)), "NIFTY": None}
    L = F.brief_lines([], states, "2027-01-04", m)
    assert any("BANKNIFTY #1: MISSED" in x for x in L)
    assert not any("still open" in x for x in L) and not any("no trade" in x for x in L)
    assert "1 missed signals" in L[-1]


def test_exit_on_supertrend_then_eod_no_stop(stub):
    pos = dict(n_in_day=1)
    stub([-1, -1, 1], [75, 40, 40], [0, 0, 0])
    st = F.new_state(D) | {"n_trades": 1, "position": pos, "last_bar": "09:15"}
    act = F.decide(st, bars([25010, 24000, 24990]), 25000, 50, datetime(2027, 1, 4, 9, 30))   # a deep low is not an exit
    assert act == dict(action="exit", reason="st", bar="09:21", index=24990)
    stub([-1] * 3, [75] * 3, [0] * 3)
    st = F.new_state(D) | {"n_trades": 1, "position": pos, "last_bar": "15:00"}
    act = F.decide(st, bars([25010] * 3, start=datetime(2027, 1, 4, 15, 6)), 25000, 50, datetime(2027, 1, 4, 15, 16))
    assert act["reason"] == "eod" and act["bar"] == "15:12"


def test_leg_fills_sides():
    row = dict(bid=99.0, ask=100.0, ltp=99.5)
    assert F.leg_fill(row, "CE", opening=True) == (100.0, "ask")         # buy CE at the ask
    assert F.leg_fill(row, "CE", opening=False) == (99.0, "bid")
    assert F.leg_fill(row, "PE", opening=True) == (99.0, "bid")          # sell PE at the bid
    assert F.leg_fill(row, "PE", opening=False) == (100.0, "ask")        # buy it back at the ask
    assert F.leg_fill(dict(ltp=5.0), "PE", opening=True) == (5.0, "ltp (no quote)")


def test_short_put_pnl_and_cells():
    pos = dict(date="2027-01-04", n_in_day=1, index=25000.0, strike=25000, expiry="2027-01-06",
               legs={"PE": dict(strike=25000, entry_px=120.0, entry_how="bid", entry_time="09:21:25"),
                     "CE": dict(strike=25000, entry_px=110.0, entry_how="ask", entry_time="09:21:25")})
    act = dict(bar="10:00", reason="st", index=25080.0)
    pe = F.close_leg("NIFTY", pos, "PE", 90.0, "ask", act, datetime(2027, 1, 4, 10, 3))
    assert pe["side"] == "short" and pe["net_pts"] == pytest.approx(30.0 - pe["cost_pts"], abs=0.01)
    assert 0 < pe["cost_pts"] < 1 and pe["net_rs_lot"] == pytest.approx(pe["net_pts"] * 65, abs=1)
    assert pe["cells"] == ["A", "B"] and pe["entry_px"] == 120.0
    ce = F.close_leg("BANKNIFTY", pos | {"n_in_day": 1}, "CE", 130.0, "bid", act, datetime(2027, 1, 4, 10, 3))
    assert ce["cells"] == ["B"]                                          # BANKNIFTY CE A failed round F
    assert F.cells("NIFTY", "CE", 2) == ["B"]
    # the sale pays STT: selling at 120 costs more than buying at 120
    assert F.charges(120.0, 90.0) > F.charges(90.0, 120.0)


def test_brief_no_means_before_review():
    t = dict(date="2027-01-04", index_name="NIFTY", n_in_day=1, right="PE", side="short", strike=25000, expiry="2027-01-06",
             entry_time="09:21:25", entry_px=120.0, exit_time="10:03:00", exit_px=90.0, exit_reason="st", net_pts=29.5,
             net_rs_lot=1918.0, net_bps=11.8, cells=["A", "B"])
    lines = F.brief_lines([t], {"NIFTY": None, "BANKNIFTY": None}, "2027-01-04")
    assert any("NIFTY PE A: 1/40" in x for x in lines)
    assert not any("mean" in x and "no means" not in x for x in lines)
