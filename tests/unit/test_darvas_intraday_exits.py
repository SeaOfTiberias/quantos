"""core/darvas/intraday_exits.py: synthetic sessions only."""
from datetime import date, datetime, timedelta, timezone

import pytest

from core.darvas import intraday_exits as ix

D0 = date(2024, 1, 1)


def S(k, bars, box=None, fb=False):
    return ix.Session(D0 + timedelta(days=k), bars, box, fb)


def test_gap_through_the_stop_fills_at_the_open():
    ss = [S(0, [(100, 101, 99, 100)]), S(1, [(85, 86, 84, 85)])]
    t = ix.manage(ss, 100, 90, 95, pyramid=False, cost_side=0)
    assert t.reason == "initial stop" and t.exit == 85 and t.gross_r == pytest.approx(-1.5)


def test_stop_inside_a_bar_fills_at_the_stop():
    ss = [S(0, [(100, 101, 89, 95)])]
    t = ix.manage(ss, 100, 90, 95, pyramid=False, cost_side=0)
    assert t.exit == 90 and t.gross_r == pytest.approx(-1.0)


def test_lock_takes_effect_from_the_next_bar():
    ss = [S(0, [(100, 109, 99, 108.5),        # close >= 108 arms the lock
                (108, 108, 104, 104)])]       # next bar: stop now 105, low 104 -> exit 105
    t = ix.manage(ss, 100, 90, 95, pyramid=False, cost_side=0)
    assert t.lock_d == D0 and t.reason == "lock" and t.exit == pytest.approx(105)


def test_the_bar_that_arms_the_lock_is_not_stopped_by_it():
    ss = [S(0, [(100, 109, 104, 108.5)]), S(1, [(110, 112, 109, 111)])]
    t = ix.manage(ss, 100, 90, 95, pyramid=False, cost_side=0)
    assert t.reason == "data end" and t.exit == 111


def test_new_box_raises_the_stop_from_the_next_session_only_above_the_seen_ceiling():
    ss = [S(0, [(100, 103, 99, 102)], box=(95, 92)),        # not above the seen ceiling 95: ignored
          S(1, [(102, 104, 101, 103)], box=(104, 97)),      # new box: stop -> 97 next session
          S(2, [(103, 103, 96, 97)])]
    t = ix.manage(ss, 100, 90, 95, pyramid=False, cost_side=0)
    assert t.reason == "box trail" and t.exit == 97


def test_pyramid_adds_after_the_lock_on_a_close_above_the_new_box():
    ss = [S(0, [(100, 109, 99, 108.5)]),
          S(1, [(109, 115, 108, 114)], box=(115, 106)),      # new box after the lock: add level 115, stop 106
          S(2, [(114, 117, 113, 116),                         # close above 115 -> add at the next bar's open
                (116.5, 118, 116, 117)]),
          S(3, [(117, 117, 100, 101)])]                       # stop 106 hit inside the bar
    t = ix.manage(ss, 100, 90, 95, pyramid=True, cost_side=0)
    assert [(u, f) for u, f, _ in t.units] == [(1.0, 100), (0.5, 116.5)]
    assert t.exit == 106 and t.gross_r == pytest.approx((6 + 0.5 * (106 - 116.5)) / 10)
    a = ix.manage(ss, 100, 90, 95, pyramid=False, cost_side=0)
    assert len(a.units) == 1 and a.gross_r == pytest.approx(0.6)


def test_add_skipped_when_open_risk_would_pass_1r():
    # 1R = 2 (stop 98). Lock stop 105 -> unit 1 risk -5. Add 0.5 at 130 with stop 105 = +12.5 -> total 7.5 > 2
    ss = [S(0, [(100, 109, 99, 108.5)]),
          S(1, [(109, 130, 108, 129)], box=(120, 104)),
          S(2, [(129, 131, 128, 130), (130, 131, 129, 130)])]
    t = ix.manage(ss, 100, 98, 95, pyramid=True, cost_side=0)
    assert len(t.units) == 1 and t.adds_skipped == 1


def test_no_add_before_the_lock():
    ss = [S(0, [(100, 104, 99, 103)], box=(104, 97)), S(1, [(104, 106, 103, 105.5), (105.5, 106, 105, 105.5)])]
    t = ix.manage(ss, 100, 90, 95, pyramid=True, cost_side=0)
    assert len(t.units) == 1 and t.adds_skipped == 0


def test_costs_on_every_unit_each_side():
    ss = [S(0, [(100, 101, 99, 100)]), S(1, [(110, 110, 110, 110)])]
    t = ix.manage(ss, 100, 90, 95, pyramid=False, cost_side=0.0015)
    assert t.cost_r == pytest.approx((100 + 110) * 0.0015 / 10)
    assert t.net_r() == pytest.approx(1.0 - 0.0315) and t.net_r(2) == pytest.approx(1.0 - 0.063)
    assert t.net_pct() == pytest.approx(0.10 - 0.00315)


def test_stop_at_or_above_entry_is_rejected():
    with pytest.raises(ValueError):
        ix.manage([S(0, [(100, 101, 99, 100)])], 100, 100, 95, pyramid=False)


def test_to_15m_buckets_are_0915_aligned():
    base = datetime(2024, 1, 2, 9, 15)
    rows = [(base + timedelta(minutes=5 * k), 10 + k, 11 + k, 9 + k, 10.5 + k) for k in range(6)]
    rows.append((datetime(2024, 1, 2, 15, 30), 1, 1, 1, 1))      # dropped
    out = ix.to_15m(rows)[date(2024, 1, 2)]
    assert out == [(10, 13, 9, 12.5), (13, 16, 12, 15.5)]


def test_weekly_fast_matches_pandas_resample():
    from core.brokers.base import OHLCV
    from core.darvas.weekly_discovery import _to_weekly
    d0 = datetime(2024, 1, 1, tzinfo=timezone.utc)
    days = [d0 + timedelta(days=k) for k in range(40) if (d0 + timedelta(days=k)).weekday() < 5]
    days.append(datetime(2024, 2, 11, tzinfo=timezone.utc))        # a Sunday (Muhurat-style) session
    bars = [OHLCV(x, 100 + i, 105 + i % 7, 95 - i % 5, 101 + i, 1000 + i) for i, x in enumerate(sorted(days))]
    a, b = _to_weekly(bars), ix.weekly_fast(bars)
    assert [(x.timestamp.date(), x.open, x.high, x.low, x.close, x.volume) for x in a] == \
           [(x.timestamp.date(), x.open, x.high, x.low, x.close, x.volume) for x in b]
