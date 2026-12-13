"""Nightly builder data refresh: pure parts (core/builder/refresh.py). Synthetic bars only."""
import json
from dataclasses import dataclass
from datetime import date, datetime, timezone

from core.builder import refresh as R
from core.builder.store import load_expiries


@dataclass
class C:
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int


def test_fut_symbol():
    assert R.fut_symbol("NIFTY", date(2026, 12, 29)) == "NSE:NIFTY26DECFUT"
    assert R.fut_symbol("BANKNIFTY", date(2027, 1, 27)) == "NSE:BANKNIFTY27JANFUT"


def test_candle_rows_convert_utc_to_ist():
    c = C(datetime(2026, 12, 1, 3, 45, tzinfo=timezone.utc), 1, 2, 0.5, 1.5, 7)
    assert R.candle_rows([c], volume=False) == [["2026-12-01 09:15", 1, 2, 0.5, 1.5]]
    assert R.candle_rows([c], volume=True)[0][-1] == 7


def test_merge_bars_upserts_sorted_and_counts_new(tmp_path):
    p = tmp_path / "X.csv"
    p.write_text("ts_ist,open,high,low,close\n2026-11-27 09:15,1,1,1,1\n2026-11-27 09:18,2,2,2,2\n", encoding="utf-8")
    assert R.last_ts(p) == datetime(2026, 11, 27, 9, 18)
    n = R.merge_bars(p, [["2026-11-30 09:15", 3, 3, 3, 3], ["2026-11-27 09:18", 9, 9, 9, 9]], ["ts_ist", "open", "high", "low", "close"])
    assert n == 1
    lines = p.read_text(encoding="utf-8").splitlines()
    assert lines == ["ts_ist,open,high,low,close", "2026-11-27 09:15,1,1,1,1", "2026-11-27 09:18,9,9,9,9", "2026-11-30 09:15,3,3,3,3"]
    assert not (tmp_path / "X.tmp").exists()
    assert R.last_ts(tmp_path / "none.csv") is None


def test_days_between_skips_weekends():
    assert R.days_between(date(2026, 11, 27), date(2026, 12, 1)) == [date(2026, 11, 27), date(2026, 11, 30), date(2026, 12, 1)]
    assert R.days_between(date(2026, 12, 2), date(2026, 12, 1)) == []


def test_live_future_skips_expired_and_expiring():
    dec, jan, feb = date(2026, 12, 29), date(2027, 1, 26), date(2027, 2, 23)
    assert R.live_future([jan, dec, feb], date(2026, 12, 11)) == dec
    assert R.live_future([dec, jan, feb], date(2026, 12, 29)) == jan          # expiry evening: the next contract
    import pytest
    with pytest.raises(ValueError):
        R.live_future([dec], date(2026, 12, 30))


def test_merge_expiries_keeps_the_store_shape(tmp_path):
    p = tmp_path / "expiries.json"
    p.write_text(json.dumps({"2026-11-27": {"NIFTY": ["2026-12-02"], "BANKNIFTY": ["2026-12-29"]}}), encoding="utf-8")
    n = R.merge_expiries(p, {date(2026, 11, 30): {"NIFTY": {date(2026, 12, 2), date(2026, 12, 9)}, "BANKNIFTY": {date(2026, 12, 29)}}})
    assert n == 1 and R.last_expiry_day(p) == date(2026, 11, 30)
    fo = load_expiries(p)
    assert fo[date(2026, 11, 30)]["NIFTY"].expiries == {date(2026, 12, 2), date(2026, 12, 9)}
    assert R.merge_expiries(p, {date(2026, 11, 30): {"NIFTY": [date(2026, 12, 2)], "BANKNIFTY": []}}) == 0   # re-run: no new day
