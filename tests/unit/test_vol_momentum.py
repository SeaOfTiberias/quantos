"""Vol-adjusted 12-1 momentum rule and its paper book (core/momentum/vol_momentum.py), synthetic data only."""

from datetime import date

import numpy as np
import pandas as pd
import pytest

from core.market_map.l1_store import Store
from core.momentum import vol_momentum as vm


def _fill(store, sym, closes, dates, opens=None):
    for i, (d, c) in enumerate(zip(dates, closes)):
        o = opens[i] if opens is not None else c
        store.append_day(pd.DataFrame([(sym, "EQ", o, max(o, c) * 1.01, min(o, c) * 0.99, c, 1000, 1e7)],
                                      columns=["sym", "series", "o", "h", "l", "c", "vol", "val"]), d.date())


DATES = pd.bdate_range("2025-01-01", "2026-03-31")


def _path(drift, noise, seed):
    rng = np.random.default_rng(seed)
    return 100 * np.exp(np.cumsum(drift + noise * rng.standard_normal(len(DATES))))


def test_score_is_twelve_minus_one_return_over_realised_vol(tmp_path):
    s = Store(tmp_path)
    c = _path(0.001, 0.01, 1)
    _fill(s, "AAA", c, DATES)
    asof = date(2026, 2, 27)                                 # last session of Feb 2026
    adj, _ = s.adjusted("AAA")
    got = vm.score_symbol(adj, asof)
    ser = pd.Series(c, index=DATES)
    me = ser.groupby(ser.index.to_period("M")).last()
    r = me[pd.Period("2026-01", "M")] / me[pd.Period("2025-02", "M")] - 1
    upto = ser[ser.index <= pd.Timestamp(asof)].to_numpy()
    vol = np.std(np.diff(np.log(upto[-253:])), ddof=1) * np.sqrt(252)
    assert got["r12_1"] == pytest.approx(r)
    assert got["vol"] == pytest.approx(vol)
    assert got["score"] == pytest.approx(r / vol)


def test_short_history_has_no_score(tmp_path):
    s = Store(tmp_path)
    _fill(s, "NEW", _path(0.001, 0.01, 2)[-150:], DATES[-150:])
    adj, _ = s.adjusted("NEW")
    assert vm.score_symbol(adj, date(2026, 2, 27)) is None


def test_rank_prefers_steady_gainers_over_volatile_ones(tmp_path):
    s = Store(tmp_path)
    _fill(s, "STEADY", _path(0.0015, 0.005, 3), DATES)
    _fill(s, "WILD", _path(0.0015, 0.04, 4), DATES)
    _fill(s, "DOWN", _path(-0.001, 0.01, 5), DATES)
    r = vm.rank(s, date(2026, 2, 27))
    assert [x["sym"] for x in r][0] == "STEADY"
    assert r[-1]["sym"] == "DOWN"


def test_rebalance_conserves_equity_less_costs(tmp_path):
    s = Store(tmp_path)
    for k, sym in enumerate(["A", "B", "C"]):
        _fill(s, sym, _path(0.001, 0.01, 10 + k), DATES)
    book = vm.Book()
    d = date(2026, 3, 2)
    ranked = [{"sym": "A", "score": 2.0}, {"sym": "B", "score": 1.0}, {"sym": "C", "score": 0.5}]
    rec = vm.rebalance(s, book, d, date(2026, 2, 27), ranked, n_hold=2)
    assert rec["entering"] == ["A", "B"] and rec["leaving"] == []
    assert rec["cost"] == pytest.approx(round(1_000_000 * vm.SIDE_COST, 2))
    total = book.cash + sum(p["alloc"] for p in book.positions.values())
    assert total == pytest.approx(1_000_000 * (1 - vm.SIDE_COST))
    assert book.positions["A"]["alloc"] == pytest.approx(book.positions["B"]["alloc"])


def test_position_value_follows_the_adjusted_price_through_a_split(tmp_path):
    s = Store(tmp_path)
    c = np.full(len(DATES), 200.0)
    split = DATES.get_loc(pd.Timestamp("2026-03-16"))
    c[split:] = 100.0                                         # 1:2 split, no real change in value
    _fill(s, "SPL", c, DATES)
    s.add_actions([dict(sym="SPL", ex="2026-03-16", factor=0.5, purpose="Split 2:1", source="test")])
    pos = {"entry": "2026-03-02", "alloc": 50_000.0}
    assert vm.position_value(s, "SPL", pos, date(2026, 3, 20), "c") == pytest.approx(50_000.0)


def test_stopped_stock_is_held_at_its_last_close(tmp_path):
    s = Store(tmp_path)
    c = np.linspace(100, 120, len(DATES))
    cut = DATES.get_loc(pd.Timestamp("2026-03-10"))
    _fill(s, "GONE", c[:cut], DATES[:cut])
    pos = {"entry": "2026-03-02", "alloc": 10_000.0}
    entry_open = c[DATES.get_loc(pd.Timestamp("2026-03-02"))]
    assert vm.position_value(s, "GONE", pos, date(2026, 3, 20), "c") == pytest.approx(10_000.0 * c[cut - 1] / entry_open)


def test_run_day_waits_for_the_start_date_then_rebalances_once_a_month(tmp_path, monkeypatch):
    s = Store(tmp_path)
    for k, sym in enumerate(["A", "B", "C"]):
        _fill(s, sym, _path(0.001, 0.01, 20 + k), DATES)
    _fill(s, "RELIANCE", _path(0.0, 0.01, 30), DATES)
    book = vm.Book()
    monkeypatch.setattr(vm, "START", date(2026, 3, 2))
    assert vm.run_day(s, book, date(2026, 2, 27), date(2026, 2, 26)).get("skipped")
    out = vm.run_day(s, book, date(2026, 3, 2), date(2026, 2, 27))
    assert out["rebalanced"] and out["rebalance"]["signal_asof"] == "2026-02-27" and not out.get("late")
    assert set(out["rebalance"]["holdings"]) == {"A", "B", "C", "RELIANCE"}
    out2 = vm.run_day(s, book, date(2026, 3, 3), date(2026, 3, 2))
    assert not out2["rebalanced"]
    assert [h["date"] for h in book.history] == ["2026-03-02", "2026-03-03"]


def test_missed_first_session_rebalances_late_on_last_months_signal(tmp_path, monkeypatch):
    s = Store(tmp_path)
    for k, sym in enumerate(["A", "B", "RELIANCE"]):
        _fill(s, sym, _path(0.001, 0.01, 40 + k), DATES)
    book = vm.Book()
    monkeypatch.setattr(vm, "START", date(2026, 3, 1))
    out = vm.run_day(s, book, date(2026, 3, 4), date(2026, 3, 3))
    assert out["late"] and out["rebalance"]["signal_asof"] == "2026-02-27"
    assert len(out["rebalance"]["holdings"]) == 3


def test_universe_ignores_bars_after_the_signal_date(tmp_path):
    s = Store(tmp_path)
    _fill(s, "A", _path(0.001, 0.01, 50), DATES)
    late = DATES[DATES >= pd.Timestamp("2026-03-02")]
    _fill(s, "LATE", np.full(len(late), 50.0), late)            # lists after the signal date
    assert [u["sym"] for u in vm.universe_asof(s, date(2026, 2, 27))] == ["A"]


# ------------------------------------------------------------------ trend_half variant
def _index(closes_by_month):
    """Synthetic index bars: one bar on the last business day of each month."""
    rows = [(pd.Period(m, "M").to_timestamp() + pd.offsets.BMonthEnd(0), c) for m, c in closes_by_month]
    return pd.DataFrame({"date": [pd.Timestamp(d) for d, _ in rows], "c": [c for _, c in rows]})


def test_trend_exposure_halves_below_the_ten_month_average():
    months = [str(p) for p in pd.period_range("2025-04", "2026-02", freq="M")]
    up = _index(list(zip(months, np.linspace(100, 120, len(months)))))
    down = _index(list(zip(months, list(np.linspace(100, 120, len(months) - 1)) + [105.0])))
    asof = date(2026, 2, 27)
    assert vm.trend_exposure(up, asof) == 1.0
    assert vm.trend_exposure(down, asof) == 0.5            # 105 < mean of last 10 month-ends (~112)
    assert vm.trend_exposure(up.iloc[:-1], asof) is None   # no bar in the signal month
    assert vm.trend_exposure(up.iloc[-9:], asof) is None   # fewer than 10 month-ends


def test_half_exposure_keeps_half_in_cash_and_charges_the_move(tmp_path):
    s = Store(tmp_path)
    for k, sym in enumerate(["A", "B"]):
        _fill(s, sym, _path(0.001, 0.01, 60 + k), DATES)
    book = vm.Book()
    ranked = [{"sym": "A", "score": 2.0}, {"sym": "B", "score": 1.0}]
    rec = vm.rebalance(s, book, date(2026, 3, 2), date(2026, 2, 27), ranked, n_hold=2, exposure=0.5)
    eq = 1_000_000
    cost = vm.SIDE_COST * (2 * 0.5 * eq / 2) + vm.SIDE_COST * 0.5 * eq
    assert rec["cost"] == pytest.approx(round(cost, 2)) and rec["exposure"] == 0.5
    invested = sum(p["alloc"] for p in book.positions.values())
    assert invested == pytest.approx(0.5 * (eq - cost))
    assert book.cash + invested == pytest.approx(eq - cost) and book.exposure == 0.5


def test_full_exposure_matches_momentum_v1(tmp_path):
    s = Store(tmp_path)
    for k, sym in enumerate(["A", "B", "C", "RELIANCE"]):
        _fill(s, sym, _path(0.001, 0.01, 70 + k), DATES)
    r1 = vm.rebalance(s, vm.Book(), date(2026, 3, 2), date(2026, 2, 27), vm.rank(s, date(2026, 2, 27)))
    r2 = vm.rebalance(s, vm.Book(), date(2026, 3, 2), date(2026, 2, 27), vm.rank(s, date(2026, 2, 27)), exposure=1.0)
    assert r1 == r2


def test_missing_index_month_end_defers_the_rebalance(tmp_path, monkeypatch):
    s = Store(tmp_path)
    for k, sym in enumerate(["A", "RELIANCE"]):
        _fill(s, sym, _path(0.001, 0.01, 80 + k), DATES)
    book = vm.Book()
    monkeypatch.setattr(vm, "START", date(2026, 3, 1))
    out = vm.run_day(s, book, date(2026, 3, 2), date(2026, 2, 27), exposure_fn=lambda asof: None)
    assert out.get("error") and not out["rebalanced"]
    assert book.positions == {} and book.last_rebalance is None and book.history == []
