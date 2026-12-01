import math

import pytest

from scripts import measure_e2_dispersion as m2


def test_implied_corr_recovers_rho():
    w = [0.5, 0.3, 0.2]
    s = [0.2, 0.3, 0.25]
    rho = 0.6
    a = sum(wi * si for wi, si in zip(w, s))
    own = sum((wi * si) ** 2 for wi, si in zip(w, s))
    idx = math.sqrt(own + rho * (a * a - own))
    assert m2.implied_corr(idx, s, w) == pytest.approx(rho)
    assert m2.implied_corr(a, s, w) == pytest.approx(1.0)          # index vol = weighted sum -> perfect correlation


def test_total_var_and_jump():
    c = [100.0, 101.0, 100.0, 102.0]
    assert m2.total_var(c) == pytest.approx(sum(math.log(b / a) ** 2 for a, b in zip(c[:-1], c[1:])))
    assert m2.total_var([100.0, 101.0]) is None
    assert m2.big_jump([660.0, 396.0]) and not m2.big_jump([100.0, 85.0, 100.0])


def test_avg_pairwise():
    a = [100, 101, 99, 102, 100]
    assert m2.avg_pairwise({"A": a, "B": [2 * x for x in a]}) == pytest.approx(1.0)


def test_atm_iv_needs_both_sides_at_nearest_strike():
    f, t, k = 1004.0, 20 / 365, 1000.0
    ce = m2.p1.b76_price(f, k, t, 0.25, "CE")
    pe = m2.p1.b76_price(f, k, t, 0.25, "PE")
    rows = [(1000.0, "CE", ce, 10, ce), (1000.0, "PE", pe, 10, pe), (1050.0, "CE", 5.0, 10, 5.0)]
    iv, kk, c, p = m2.atm_iv(rows, 1004.0, t)
    assert kk == 1000.0 and iv == pytest.approx(0.25, abs=1e-3)
    assert m2.atm_iv([(1000.0, "CE", ce, 10, ce), (1000.0, "PE", pe, 0, pe)], 1004.0, t) is None


def test_straddle_vega_atm():
    f, t, iv = 1000.0, 20 / 365, 0.2
    assert m2.straddle_vega(f, f, t, iv) == pytest.approx(2 * f * math.sqrt(t) / math.sqrt(2 * math.pi), rel=0.01)
