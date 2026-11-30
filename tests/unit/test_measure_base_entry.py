"""Base entry / turnaround rules (docs/BASE_ENTRY_PREREG_2026-11-30.md). Synthetic bars only."""

import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import scripts.measure_base_entry as m  # noqa: E402


def mk(o, h, l, c, v=None, start=date(2020, 1, 1)):
    n = len(c)
    v = np.full(n, 1000.0) if v is None else np.asarray(v, float)
    return m.Bars("X", [start + timedelta(days=i) for i in range(n)], *(np.asarray(x, float) for x in (o, h, l, c)), v)


class _Cost:
    def cost_of(self, entry, exit_, qty, side):
        return 0.0


def test_pivots_need_k_strictly_lower_each_side():
    h = np.array([1, 2, 3, 4, 5, 9, 5, 4, 3, 2, 1, 1.0])
    assert list(m.pivots_high(h, 5)) == [5]
    h2 = h.copy(); h2[8] = 9.0                       # an equal high on the right: not a pivot
    assert list(m.pivots_high(h2, 5)) == []
    l = 10 - h
    assert list(m.pivots_low(l, 3)) == [5]


def test_last_up_cross():
    a = np.array([1, 1, 3, 3, 1, 3.0])
    b = np.array([2, 2, 2, 2, 2, 2.0])
    assert m.last_up_cross(a, b, 5) == 5 and m.last_up_cross(a, b, 3) == 2 and m.last_up_cross(a, b, 1) is None


def test_rsi_all_up_is_100_and_cci_flat_is_nan():
    c = np.arange(1, 40, dtype=float)
    assert m.rsi(c)[-1] == pytest.approx(100.0)
    flat = np.full(60, 10.0)
    assert np.isnan(m.cci(flat, flat, flat)[-1])


def test_base_high_is_the_highest_unbroken_pivot_not_the_latest():
    # rise to a 120 top, then a lower pivot high at 110 inside the base
    up = list(np.linspace(80, 120, 40))
    down = list(np.linspace(119, 100, 10))
    mid = list(np.linspace(101, 110, 6)) + list(np.linspace(109, 102, 8))
    tail = [104.0] * 30
    h = np.array(up + down + mid + tail)
    b = mk(h - 1, h, h - 2, h - 1)
    t = len(h) - 1
    p = m.base_high(b, t)
    assert b.h[p] == pytest.approx(120.0)
    # once a close goes above 120 it is no longer a base high
    h2 = np.append(h, [121.0] * 6)
    b2 = mk(h2 - 1, h2, h2 - 2, h2 - 0.5)
    q = m.base_high(b2, len(h2) - 1)
    assert q is None or b2.h[q] != pytest.approx(120.0)


def _arm1_series():
    """400 bars: a steady uptrend into a 120 top, a 30-bar base 108-120 with a tight, quiet
    last 10 bars, then a trigger bar at index 399 (volume 2x, close near its high, below 120)."""
    n0 = 340
    c = list(np.linspace(50, 119, n0))
    c += [120 - 6 * abs(np.sin(i / 3)) for i in range(50)]        # base, lows ~114
    c += [116.5, 116.8, 116.6, 116.9, 116.7, 116.8, 116.6, 116.9, 116.7]
    c = np.array(c + [117.6])
    h = c + 0.4
    l = c - 0.4
    h[n0 - 1] = 121.0                                                  # the base top pivot
    o = c - 0.1
    v = np.full(len(c), 1000.0)
    v[-11:-1] = 600.0                                                  # dry-up
    v[-1] = 2000.0                                                     # trigger
    h[-1], l[-1] = 117.7, 116.4                                        # close in the top 35%
    return mk(o, h, l, c, v)


def test_arm1_trigger_and_stop():
    b = _arm1_series()
    t = len(b.c) - 1
    why, s = m.arm1_funnel(b, t)
    assert why == "setup", why
    assert s["H"] == pytest.approx(121.0)
    assert s["stop"] == pytest.approx(b.l[t - 10:t + 1].min() - 0.1 * b.atr[t])
    # same bar with ordinary volume fails at the trigger
    b.v[-1] = 1000.0
    assert m.arm1_funnel(b, t)[0] == "5a trigger volume"


def test_arm1_close_above_base_is_not_this_setup():
    b = _arm1_series()
    b.c[-1], b.h[-1], b.l[-1] = 121.5, 121.6, 120.0
    assert m.arm1_funnel(b, len(b.c) - 1)[0] in ("5c closed above the base", "2a no base high")


def test_drawdown_bar_window():
    h = np.concatenate([np.full(300, 100.0), np.full(30, 55.0), np.full(40, 70.0)])
    b = mk(h, h, h - 1, h)
    t = len(h) - 1
    d = m.drawdown_bar(b, t)
    assert d is not None and b.l[d] <= 60.0 and t - d <= 60
    assert m.drawdown_bar(b, 299) is None


def test_walk_gap_stop_break_even_trail_and_time():
    # entry at 100 (open of t+1), stop 95 -> R 5
    c = np.array([100, 100, 104, 106, 107, 103, 99, 98.0])
    o = c.copy(); o[1] = 100.0; o[6] = 101.0          # opens above the break-even stop, trades through it
    h = np.maximum(o, c) + 0.5; l = np.minimum(o, c) - 0.5
    b = mk(o, h, l, c)
    tr = m.walk(b, 0, 95.0, "arm1", _Cost())
    # close 106 at k=3 >= 105 -> break-even (stop 100); bar 6 low 98.5 < 100 -> exit at 100
    assert tr.reason == "break-even" and tr.exit == pytest.approx(100.0) and tr.net_r == pytest.approx(0.0)
    # gap through the stop exits at the open
    o2 = c.copy(); o2[1] = 100.0; o2[2] = 90.0
    c2 = c.copy(); c2[2] = 91.0
    b2 = mk(o2, np.maximum(o2, c2) + 0.5, np.minimum(o2, c2) - 0.5, c2)
    tr2 = m.walk(b2, 0, 95.0, "arm1", _Cost())
    assert tr2.reason == "stop (gap)" and tr2.exit == pytest.approx(90.0) and tr2.net_r == pytest.approx(-2.0)
    # opening at or below the stop: no trade
    o3 = c.copy(); o3[1] = 94.0
    assert m.walk(mk(o3, h, np.minimum(l, o3), c), 0, 95.0, "arm1", _Cost()) is None


def test_walk_time_exit_at_120_sessions():
    n = 200
    c = np.full(n, 100.0) + np.sin(np.arange(n)) * 0.2
    b = mk(c, c + 0.3, c - 0.3, c)
    tr = m.walk(b, 0, 90.0, "arm1", _Cost())
    assert tr.reason == "time" and tr.exit_i == 1 + m.MAX_HOLD - 1


def test_h2_untestable_below_100():
    trs = []
    for i in range(30):
        t = m.Trade("A", "arm1", i, date(2020, 1 + i % 12, 1), 100, 95, net_r=0.5, confluence=i < 10)
        trs.append(t)
    v = m.h2_claim(trs)
    assert v["holds"] is None and "untestable" in v["verdict"]


def test_claim_monthly_t_and_excess():
    trs, ctl = [], {}
    for i in range(60):
        d = date(2019 + i // 12, 1 + i % 12, 5)
        for j in range(3):
            tr = m.Trade("A", "arm1", i, d, 100, 95, net_r=0.3 + 0.1 * ((i + j) % 3) + 0.05 * (i % 4))
            trs.append(tr)
            ctl[id(tr)] = m.Trade("A", "c1", i, d, 100, 95, net_r=0.0 + 0.05 * (i % 2))
    v = m.claim(trs, ctl)
    assert v["months"] == 60 and v["holds"] and v["excess"] > 0


def test_arm1b_fires_only_when_the_confluence_turns_on(monkeypatch):
    b = _arm1_series()
    t = len(b.c) - 1
    state = {t: True, t - 1: False}
    monkeypatch.setattr(m, "confluence", lambda bb, i: state.get(i, False))
    why, s = m.arm1b_setup(b, t)
    assert why == "setup" and s["stop"] == pytest.approx(b.l[t - 10:t + 1].min() - 0.1 * b.atr[t])
    state[t - 1] = True
    assert m.arm1b_setup(b, t)[0] == "5 confluence already on"
    b.c[t] = 125.0
    assert m.arm1b_setup(b, t)[0] in ("3 closed above the base", "2a no base high")


def test_boot_ci_and_monthly_dated():
    xs = [float(i % 5 - 1) for i in range(80)]
    lo, hi = m.boot_ci(xs, n=2000)
    assert lo < sum(xs) / len(xs) < hi
    pairs = [(date(2020, 1, d), 1.0) for d in (1, 2, 3)] + [(date(2020, 2, 1), 5.0)]
    assert m.monthly_dated(pairs) == [(date(2020, 1, 1), 1.0)]           # Feb has < 3 trades
