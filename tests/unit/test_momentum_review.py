"""Daily review of the momentum paper books (core/momentum/review.py), synthetic data only."""

from datetime import date

import numpy as np
import pandas as pd
import pytest

from core.market_map.l1_store import Store
from core.momentum import review, vol_momentum as vm
from tests.unit.test_vol_momentum import DATES, _fill, _path


def _bars(closes, dates, opens=None):
    return pd.DataFrame({"date": pd.DatetimeIndex(dates), "o": opens if opens is not None else closes, "c": closes})


def test_index_since_runs_from_the_first_fill_open():
    dates = pd.bdate_range("2026-12-01", "2026-12-10")
    c = np.linspace(100, 109, len(dates))
    bars = _bars(c, dates, opens=c - 1)
    k = dates.get_loc(pd.Timestamp("2026-12-03"))
    assert review.index_since(bars, date(2026, 12, 3), date(2026, 12, 10)) == pytest.approx(c[-1] / (c[k] - 1) - 1)
    assert review.index_since(bars, date(2026, 12, 5), date(2026, 12, 10)) is None     # Saturday: no open


def test_provisional_trend_uses_todays_close_as_the_month_end():
    dates = pd.bdate_range("2026-01-01", "2026-12-15")
    c = np.full(len(dates), 100.0)
    c[-5:] = 80.0                                                    # falls hard in December
    t = review.provisional_trend(_bars(c, dates), date(2026, 12, 15))
    assert t["close"] == 80.0 and t["exposure"] == 0.5 and t["sma10"] == pytest.approx(98.0)


def test_next_first_session_skips_the_weekend():
    assert review.next_first_session(date(2026, 12, 3)) == date(2027, 1, 1)        # Friday
    assert review.next_first_session(date(2027, 4, 20)) == date(2027, 5, 3)        # 1 May is a Saturday


def test_build_reports_equity_movers_and_a_book_that_did_not_step(tmp_path, monkeypatch):
    s = Store(tmp_path)
    for k, sym in enumerate(["A", "B", "RELIANCE"]):
        _fill(s, sym, _path(0.001, 0.01, 90 + k), DATES)
    monkeypatch.setattr(vm, "START", date(2026, 3, 2))
    b1, b2 = vm.Book(), vm.Book()
    for d, p in ((date(2026, 3, 2), date(2026, 2, 27)), (date(2026, 3, 3), date(2026, 3, 2))):
        vm.run_day(s, b1, d, p)
    vm.run_day(s, b2, date(2026, 3, 2), date(2026, 2, 27))           # b2 missed 3 Mar
    nifty = _bars(np.linspace(100, 110, len(DATES)), DATES)
    r = review.build(s, {"v1": b1, "trend half": b2}, nifty, nifty, date(2026, 3, 3), date(2026, 3, 2),
                     golive=date(2026, 3, 10))
    one, two = r["books"]
    assert one["stepped"] and not two["stepped"]
    assert one["day"] == pytest.approx(b1.history[-1]["equity"] / b1.history[-2]["equity"] - 1)
    assert len(one["movers"]) == 3 and two["movers"] == []
    eq_sum = sum(v for _, _, v in review.movers(s, b1, date(2026, 3, 3), date(2026, 3, 2), k=10))
    assert eq_sum == pytest.approx(b1.history[-1]["equity"] - b1.history[-2]["equity"])
    text = review.fmt(r)
    assert "DID NOT STEP" in text and "Go-live target 2026-03-10: 7 days" in text
