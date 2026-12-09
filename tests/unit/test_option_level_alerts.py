"""scripts/option_level_alerts.py -- the pure level check (synthetic levels)."""

from datetime import date, datetime

from core.orders.gateway import IST
from scripts.option_level_alerts import Levels, check, in_session

LV = Levels(close_stop=100.0, emergency=95.0, target=120.0, time_stop=date(2026, 12, 22))
AM = datetime(2026, 12, 9, 10, 0, tzinfo=IST)
PM = datetime(2026, 12, 9, 15, 21, tzinfo=IST)


def keys(out):
    return [k for k, _ in out]


def test_touch_levels_fire_once():
    sent = set()
    assert check(LV, 105.0, AM, sent) == []
    out = check(LV, 95.0, AM, sent)
    assert keys(out) == ["emergency"] and "exit now" in out[0][1]
    sent.update(keys(out))
    assert check(LV, 94.0, AM, sent) == []
    out = check(LV, 120.0, AM, sent)
    assert keys(out) == ["target"]


def test_daily_close_check_once_a_day_after_1520():
    sent = set()
    assert check(LV, 99.0, datetime(2026, 12, 9, 15, 19, tzinfo=IST), sent) == []
    out = check(LV, 99.0, PM, sent)
    assert keys(out) == ["close-2026-12-09"] and "CLOSE" in out[0][1]
    sent.update(keys(out))
    assert check(LV, 99.0, PM, sent) == []
    out = check(LV, 101.0, datetime(2026, 12, 10, 15, 25, tzinfo=IST), sent)
    assert keys(out) == ["close-2026-12-10"] and "HOLD" in out[0][1]


def test_time_stop_once_on_or_after_the_date():
    sent = set()
    assert check(LV, 105.0, datetime(2026, 12, 21, 10, 0, tzinfo=IST), sent) == []
    out = check(LV, 105.0, datetime(2026, 12, 22, 9, 20, tzinfo=IST), sent)
    assert keys(out) == ["time"]


def test_session_hours():
    assert in_session(AM) and not in_session(datetime(2026, 12, 9, 9, 14, tzinfo=IST))
    assert not in_session(datetime(2026, 12, 12, 10, 0, tzinfo=IST))      # Saturday
