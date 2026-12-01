from datetime import date
from types import SimpleNamespace

import numpy as np
import pytest

from scripts import measure_base_entry_hedged as mh


def test_beta_recovers_slope():
    rng = np.random.default_rng(1)
    ri = rng.normal(0, 0.01, 252)
    rs = 1.5 * ri + rng.normal(0, 0.002, 252)
    idx = np.cumprod(np.r_[100.0, 1 + ri])
    stk = np.cumprod(np.r_[50.0, 1 + rs])
    b, n = mh.beta(list(stk), list(idx))
    assert n == 252 and b == pytest.approx(1.5, abs=0.05)


def test_beta_short_history_and_clip():
    assert mh.beta([1, 2, 3], [1, 2, 3]) == (1.0, 2)
    idx = np.cumprod(np.r_[100.0, 1 + np.tile([0.01, -0.01], 120)])
    stk = np.cumprod(np.r_[100.0, 1 + 5 * np.tile([0.01, -0.01], 120)])
    assert mh.beta(list(stk), list(idx))[0] == mh.BETA_HI


def test_rolls_and_cost():
    assert mh.rolls(date(2024, 1, 5), date(2024, 1, 30)) == 0
    assert mh.rolls(date(2024, 1, 5), date(2024, 3, 2)) == 2
    assert mh.rolls(date(2024, 12, 20), date(2025, 1, 3)) == 1
    assert mh.hedge_cost(0) == pytest.approx(2e-4 + 5e-4)
    assert mh.hedge_cost(2) == pytest.approx(6e-4 + 15e-4)


def test_index_exit_conservative():
    assert mh.index_exit("stop (gap)", 100, 90) == 100
    assert mh.index_exit("time", 100, 90) == 90
    assert mh.index_exit("data end", 100, 110) == 110
    assert mh.index_exit("stop", 100, 90) == 100
    assert mh.index_exit("trail", 100, 110) == 110


def test_hedged_r_arithmetic():
    # stock bought 100, risk 5; index +2%, beta 1.2, cost 7 bp: hedge loses 1.2*100*(0.02+0.0007)/5
    r = mh.hedged_r(1.0, 100.0, 5.0, 1.2, 1000.0, 1020.0, 0.0007)
    assert r == pytest.approx(1.0 - 1.2 * 100 * 0.0207 / 5)
    # index falls 3%: the hedge adds
    assert mh.hedged_r(-1.0, 100.0, 5.0, 1.0, 1000.0, 970.0, 0.0) == pytest.approx(-1.0 + 0.6)
    assert mh.hedged_r(0.0, 100.0, 5.0, 1.0, 1000.0, 1000.0, 0.0, carry=0.01) == pytest.approx(0.2)


def test_hedge_trade_uses_bars_up_to_t_only():
    days = [date(2023, 1, 1).fromordinal(date(2023, 1, 1).toordinal() + k) for k in range(300)]
    c = np.linspace(100, 130, 300)
    bars = SimpleNamespace(d=days, c=c)
    ix = mh.Index({d: (1000.0 + k, 1000.0 + k) for k, d in enumerate(days)})
    tr = SimpleNamespace(t=260, entry_date=days[261], exit_date=days[280], reason="time", net_r=0.5, entry=120.0, risk=6.0)
    h, why = mh.hedge_trade(tr, bars, ix)
    assert why == "" and h.n_beta == 252
    # changing bars after t must not change beta
    bars.c = c.copy()
    bars.c[261:] *= 3
    h2, _ = mh.hedge_trade(tr, bars, ix)
    assert h2.beta == h.beta
    tr.exit_date = date(2030, 1, 1)
    assert mh.hedge_trade(tr, bars, ix)[1] == "no NIFTY bar on the exit day"
