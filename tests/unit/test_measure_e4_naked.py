import math
from datetime import date

import pytest

from scripts import measure_e4_naked as mn
from scripts import measure_e4_book as eb
from scripts.measure_e4_book import CycleData, Cand, Side


def test_k_ref_from_icici_quote():
    assert mn.K_REF == pytest.approx(0.1056, abs=1e-4)


def test_margin_frac_never_below_ref():
    assert mn.margin_frac(0.01, 0.02) == mn.K_REF
    assert mn.margin_frac(0.04, 0.02) == pytest.approx(2 * mn.K_REF)
    assert mn.margin_frac(None, 0.02) == mn.K_REF
    # RELIANCE quote reproduced: 0.1056 x 1391.70 x 500
    assert mn.leg_margin(mn.K_REF, 1391.70, 500) == pytest.approx(73_515.68, abs=0.01)


def test_sigma():
    c = [100 * math.exp(0.01 * ((-1) ** i)) for i in range(61)]
    assert mn.sigma(c) == pytest.approx(0.02 * math.sqrt(60 / 59), rel=1e-6)   # log returns alternate +-0.02
    assert mn.sigma([100, 101]) is None


def test_stops():
    assert not mn.stop_hit(None, 5, 100, 0, 0, "PE")
    assert mn.stop_hit("tight", 5, 15, 0, 0, "PE") and not mn.stop_hit("tight", 5, 14.9, 0, 0, "PE")
    assert mn.stop_hit("p2", 5, 20, 0, 0, "PE") and not mn.stop_hit("p2", 5, 19.9, 0, 0, "PE")
    assert mn.stop_hit("underlying", 5, 0, 99, 100, "PE") and not mn.stop_hit("underlying", 5, 0, 101, 100, "PE")
    assert mn.stop_hit("underlying", 5, 0, 101, 100, "CE")


def _cycle(path, f_path=None, lot=1000, credit=4.0, k=900.0):
    days = [date(2024, 1, d) for d in (2, 3, 4)]
    c = Cand("AAA", 1, 1000.0, lot, lot, "Tech", False, "clear", False, None)
    c.sides["PE"] = Side("PE", k, -0.1, credit, [k], set(), {})
    cy = CycleData(date(2024, 1, 25), date(2024, 1, 1), days[-1], [c], days)
    cy.nifty = {date(2024, 1, 1): 20000.0, **{d: 20000.0 for d in days}}
    cy.px = {("AAA", "PE", k): dict(zip(days, path))}
    cy.fut = {"AAA": dict(zip(days, f_path or [1000.0] * 3))}
    return cy


def test_hold_to_x_and_net():
    cy = _cycle([3.0, 2.0, 0.5])
    bc = mn.run_naked([cy], {})[0]
    lg = bc.positions[0][1][0]
    assert lg.reason == "expiry-eve" and lg.bb == 0.5
    assert lg.net(0.0, 0.0) == pytest.approx((4.0 - 0.5 - mn.p1.leg_cost(4.0, 0.5, 0.0, 0.0)) * 1000)


def test_tight_stop_and_underlying_stop():
    cy = _cycle([13.0, 30.0, 0.5])
    assert mn.run_naked([cy], {}, stop="tight")[0].positions[0][1][0].reason == "stop"
    assert mn.run_naked([cy], {})[0].positions[0][1][0].reason == "expiry-eve"
    cy2 = _cycle([3.0, 2.0, 0.5], f_path=[950.0, 890.0, 950.0])
    lg = mn.run_naked([cy2], {}, stop="underlying")[0].positions[0][1][0]
    assert lg.reason == "stop" and lg.exit_day == date(2024, 1, 3)


def test_margin_blocks_entry_and_stress_shortfall():
    # margin 0.1056 x 1000 x 100k = 10.6L > what a Rs 10L book can post
    assert mn.run_naked([_cycle([3, 2, 1], lot=100_000)], {})[0].counts["stock: margin at entry"] == 1
    # a loss that eats the cash triggers a shortfall
    cy = _cycle([3.0, 400.0, 0.5], lot=2_000)
    bc = mn.run_naked([cy], {})[0]
    assert bc.shortfall


def test_corp_action_from_actions_file():
    cy = _cycle([3.0, 2.0, 0.5])
    c = cy.cands[0]
    assert mn.corp_action(cy, c, {}) == ""
    assert "Bonus" in mn.corp_action(cy, c, {"AAA": [{"ex": "2024-01-03", "factor": 0.5, "purpose": "Bonus 1:1"}]})
    assert mn.corp_action(cy, c, {"AAA": [{"ex": "2024-01-01", "factor": 0.5, "purpose": "Bonus 1:1"}]}) == ""  # ex on E: priced in


def test_corp_action_detector_restruck_strike():
    # future 1000 -> 600 overnight and the 900 put marked at intrinsic (300): re-struck after a demerger
    cy = _cycle([3.0, 300.0, 290.0], f_path=[1000.0, 600.0, 610.0])
    assert "re-struck" in mn.corp_action(cy, cy.cands[0], {})
    bc = mn.run_naked([cy], {}, acts={})[0]
    assert not bc.positions and any("corporate action" in k for k in bc.counts)
    assert mn.run_naked([cy], {})[0].positions          # the pre-registered run is unchanged
    # a real crash: same jump but the option still trades above intrinsic -> not a corporate action
    cy2 = _cycle([3.0, 320.0, 290.0], f_path=[1000.0, 600.0, 610.0])
    assert mn.corp_action(cy2, cy2.cands[0], {}) == ""
