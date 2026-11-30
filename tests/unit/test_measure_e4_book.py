"""E4 phase 2 book rules (docs/E4_PHASE2_PREREG_2026-11-30.md). Synthetic rows only."""

import math
import sys
from datetime import date, datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import scripts.measure_e4_book as m  # noqa: E402

LISTED = [float(k) for k in range(900, 1110, 10)]


def test_wing_is_the_fifth_listed_strike_out():
    traded = set(LISTED)
    assert m.wing_strike(LISTED, traded, 1000.0, "PE") == (950.0, 5)
    assert m.wing_strike(LISTED, traded, 1000.0, "CE") == (1050.0, 5)
    assert m.wing_strike(LISTED, traded, 1000.0, "PE", n=8) == (920.0, 8)


def test_wing_walks_out_to_the_eighth_then_gives_up():
    traded = set(LISTED) - {950.0, 940.0}
    assert m.wing_strike(LISTED, traded, 1000.0, "PE") == (930.0, 7)
    traded = set(LISTED) - {950.0, 940.0, 930.0, 920.0}
    assert m.wing_strike(LISTED, traded, 1000.0, "PE") == (None, 0)
    # the walk never comes inward: an untraded 5th with a traded 4th still walks out
    assert m.wing_strike(LISTED, set(LISTED) - {1050.0}, 1000.0, "CE") == (1060.0, 6)


def test_wing_not_enough_listed_strikes():
    assert m.wing_strike([960.0, 970.0, 980.0, 990.0, 1000.0], {960.0}, 1000.0, "PE") == (None, 0)


def test_lot_proxy_rounds_up_to_25():
    assert m.lot_proxy(1000.0) == 750                  # 735 -> 750
    assert m.lot_proxy(1393.0) == 550                  # 527.6 -> 550
    assert m.lot_proxy(311.0) % 25 == 0 and m.lot_proxy(311.0) * 311.0 >= m.LOT_MCV


def test_spread_mark_is_clamped_to_zero_and_width():
    assert m.spread_mark(10.0, 4.0, 50.0) == 6.0
    assert m.spread_mark(1.0, 3.0, 50.0) == 0.0         # stale wing settle above the short
    assert m.spread_mark(80.0, 5.0, 50.0) == 50.0


def test_margin_proxy_sums_both_sides_plus_exposure():
    # RELIANCE put spread 1260/1210, lot 500, F 1393 -> 25,000 + 13,930
    assert m.margin_proxy([50.0], 500, 1393.0, 1.0) == pytest.approx(38_930.0)
    assert m.margin_proxy([50.0, 70.0], 100, 1000.0, 1.0) == pytest.approx(12_000 + 2_000)
    # the RELIANCE condor ICICI charged Rs 71,571 for: 1260/1210 PE + 1520/1580 CE, lot 500, F 1393
    assert m.margin_proxy([50.0, 60.0], 500, 1393.0, 1.0) == pytest.approx(68_930.0)
    assert m.margin_proxy([50.0], 100, 1000.0, 1.2) == pytest.approx((5_000 + 2_000) * 1.2)
    assert m.margin_proxy([], 100, 1000.0) == 0.0


def test_margin_rule_needs_both_total_and_half_cash():
    assert m.margin_ok(300_000, 300_000, 0.06, 200_000)          # 282k + 200k >= 300k; cash 200k >= 150k
    assert not m.margin_ok(450_000, 300_000, 0.06, 200_000)      # cash 200k < 225k
    assert not m.margin_ok(400_000, 100_000, 0.06, 200_000)      # 94k + 200k < 400k
    assert m.margin_ok(400_000, 300_000, 0.06, 200_000)          # boundary: cash exactly half


def _ev(pe, b):
    return (pe, b)


def test_results_rule_prior_year_date_plus_364():
    # Sep quarter: last year's result came on 2025-10-20 -> predicted 2026-10-19
    evs = [_ev(date(2025, 9, 30), datetime(2025, 10, 20, 16, 0))]
    assert m.results_skip(evs, date(2026, 10, 6), date(2026, 10, 26)) == (True, "predicted")
    # a cycle ending well before (E-10, X+10] contains the predicted date: Sep 2026 cycle, X 09-28 -> hi 10-08
    assert m.results_skip(evs, date(2026, 9, 7), date(2026, 9, 28))[0] is False
    # predicted date within X + 10 days counts
    assert m.results_skip(evs, date(2026, 9, 18), date(2026, 10, 10))[0] is True


def test_results_rule_ignores_events_not_yet_known_and_falls_back_to_sebi():
    # no prior-year event at all -> SEBI window (Sep 30, Nov 14] overlaps (E, X]
    assert m.results_skip([], date(2026, 10, 6), date(2026, 10, 26)) == (True, "SEBI window (no prior-year event)")
    # Feb-Mar cycle: Dec quarter window ends Feb 14 -> (E, X] = (Mar 9, Mar 27] is clear
    assert m.results_skip([], date(2026, 3, 9), date(2026, 3, 27))[0] is False
    # March quarter gets 60 days: a cycle (May 5, May 26] overlaps (Mar 31, May 30]
    assert m.results_skip([], date(2026, 5, 5), date(2026, 5, 26))[0] is True


def test_results_rule_quarter_far_from_window_is_clear():
    evs = [_ev(date(2025, 12, 31), datetime(2026, 1, 20, 15, 0))]   # Dec quarter last year
    # Jan 2027 cycle predicted 2027-01-19: inside (E-10, X+10]
    assert m.results_skip([_ev(date(2025, 12, 31), datetime(2026, 1, 20, 15, 0))],
                          date(2027, 1, 4), date(2027, 1, 22))[0] is True
    # a July cycle has nothing to do with the Dec quarter, and the Jun quarter has no prior-year event -> SEBI
    assert m.results_skip(evs, date(2026, 7, 6), date(2026, 7, 27)) == (True, "SEBI window (no prior-year event)")


def test_max_drawdown():
    assert m.max_drawdown([0, 10, 4, 12, 1, 5]) == 11
    assert m.max_drawdown([0, 1, 2, 3]) == 0


def test_deflated_sharpe_shape():
    rs = [0.01 + 0.002 * ((i * 7) % 5 - 2) for i in range(96)]       # strong, steady
    d = m.deflated_sharpe(rs, 50)
    assert d["sr"] > 1 and d["dsr"] > 0.99
    noisy = [0.001 + 0.03 * ((i * 7) % 11 - 5) / 5 for i in range(96)]
    d2 = m.deflated_sharpe(noisy, 50)
    assert d2["dsr"] < 0.5
    # more trials -> higher bar -> lower DSR
    mid = [0.004 + 0.02 * ((i * 7) % 11 - 5) / 5 for i in range(96)]
    assert m.deflated_sharpe(mid, 50)["dsr"] < m.deflated_sharpe(mid, 2)["dsr"]
    # SR0 for N = 50, T = 96: sqrt(1/96) * ((1-g) z(0.98) + g z(1 - 1/(50e)))
    g = 0.5772156649015329
    from statistics import NormalDist
    z = NormalDist().inv_cdf
    assert d["sr0"] == pytest.approx(math.sqrt(1 / 96) * ((1 - g) * z(1 - 1 / 50) + g * z(1 - 1 / (50 * math.e))))


def test_spread_net_and_stop_level():
    sp = m.Spread("X", "PE", 1000.0, 950.0, 5, prem_s=10.0, prem_w=4.0, lot=100)
    assert sp.credit == pytest.approx(6.0) and sp.width == 50.0
    sp.px_s, sp.px_w, sp.bb = 30.0, 6.0, 24.0          # buy-back 24 = credit + 3 x credit -> the stop level
    gross = (6.0 - 24.0) * 100
    assert sp.net(0.0, 0.0) < gross and sp.net(0.0, 0.0) > gross - 100   # costs are small
    assert sp.bb - sp.credit >= m.STOP_X * sp.credit


def _cycle(px_path_s, px_path_w, actual=False):
    """One stock, one put spread: short 1000 @ 10, wing 950 @ 4, lot 100, F 1100."""
    e, days = date(2024, 1, 1), [date(2024, 1, d) for d in (2, 3, 4)]
    side = m.Side("PE", 1000.0, 0.1, 10.0, LISTED, set(LISTED), {k: 4.0 for k in LISTED})
    c = m.Cand("X", 1, 1100.0, 100, 100, "IT", False, "clear", actual, True, {"PE": side}, {"CE": "outside the delta band"})
    cy = m.CycleData(date(2024, 1, 5), e, days[-1], [c], days)
    cy.px[("X", "PE", 1000.0)] = dict(zip(days, px_path_s))
    cy.px[("X", "PE", 950.0)] = dict(zip(days, px_path_w))
    cy.fut["X"] = {d: 1100.0 for d in days}
    cy.nifty = {e: 20000.0, **{d: 20000.0 for d in days}}
    return cy


def test_book_stop_closes_at_that_close_and_counts():
    cy = _cycle([12.0, 30.0, 5.0], [4.0, 6.0, 1.0])     # day 2 buy-back 24 = 4 x credit -> stop
    bc = m.run_book([cy], h=0.0, floor=0.0)[0]
    (c, sps), = bc.positions
    assert sps[0].reason == "stop" and sps[0].exit_day == date(2024, 1, 3)
    assert bc.pnl == pytest.approx(sps[0].net(0.0, 0.0)) and bc.pnl < -1700


def test_book_expiry_eve_exit_and_no_shortfall():
    cy = _cycle([8.0, 5.0, 2.0], [3.0, 2.0, 0.5])
    bc = m.run_book([cy], h=0.0, floor=0.0)[0]
    sp = bc.positions[0][1][0]
    assert sp.reason == "expiry-eve" and sp.px_s == 2.0 and sp.px_w == 0.5
    assert bc.pnl == pytest.approx(sp.net(0.0, 0.0)) and bc.pnl > 0
    assert bc.shortfall == [] and bc.shortfall_stress == []


def test_book_skips_results_and_respects_caps():
    cy = _cycle([8.0, 5.0, 2.0], [3.0, 2.0, 0.5])
    c0 = cy.cands[0]
    cy.cands = [m.Cand(f"S{i}", i, c0.f, c0.lot, c0.lot, "IT" if i < 5 else f"sec{i}", i == 7, "predicted", False, True,
                       dict(c0.sides), {}) for i in range(14)]
    for c in cy.cands:
        cy.px[(c.symbol, "PE", 1000.0)] = cy.px[("X", "PE", 1000.0)]
        cy.px[(c.symbol, "PE", 950.0)] = cy.px[("X", "PE", 950.0)]
        cy.fut[c.symbol] = cy.fut["X"]
    bc = m.run_book([cy], h=0.0, floor=0.0)[0]
    taken = [c.symbol for c, _ in bc.positions]
    assert len(taken) <= m.MAX_POS
    assert sum(1 for c, _ in bc.positions if c.sector == "IT") == m.MAX_SECTOR
    assert "S7" not in taken and bc.counts["stock: results skip (predicted)"] == 1


def test_book_margin_at_entry_blocks_when_cash_short():
    cy = _cycle([8.0, 5.0, 2.0], [3.0, 2.0, 0.5])
    c0 = cy.cands[0]
    big = m.Cand("BIG", 2, 1100.0, 20_000, 20_000, "Energy", False, "clear", False, True, dict(c0.sides), {})
    cy.cands.append(big)                              # Rs 14.4L of margin: breaks the half-cash rule (cash Rs 4L)
    bc = m.run_book([cy], h=0.0, floor=0.0)[0]
    assert [c.symbol for c, _ in bc.positions] == ["X"] and bc.counts["stock: margin at entry"] == 1


def test_stress_window_flags_shortfall_when_the_normal_rule_holds():
    cy = _cycle([8.0, 5.0, 2.0], [3.0, 2.0, 0.5])
    cy.cands[0].lot = cy.cands[0].lot_real = 8_000                            # margin 400,000 + 176,000 = 576,000: cash 400k >= half
    old = m.STRESS_DAYS
    m.STRESS_DAYS = ((date(2024, 1, 2), date(2024, 1, 3)),)
    try:
        bc = m.run_book([cy], h=0.0, floor=0.0)[0]
    finally:
        m.STRESS_DAYS = old
    assert bc.shortfall == [] and bc.shortfall_stress            # x1.5 = 864,000: cash ~408-424k < half
