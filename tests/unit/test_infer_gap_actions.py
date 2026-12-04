"""scripts/infer_gap_actions.py: how an unexplained overnight drop becomes (or doesn't become) an adjustment."""
import sys
from datetime import date
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from infer_gap_actions import classify_gap, clean_fraction  # noqa: E402

D0, D1 = date(2016, 12, 30), date(2017, 1, 2)


def test_ten_for_one_split_snaps_to_tenth():
    d = classify_gap(D0, D1, 1644.55, 166.75)          # JSWSTEEL shape: 0.1014
    assert d["factor"] == 0.1 and d["kind"].startswith("split/bonus 1/10")


def test_five_for_one_split_snaps_to_fifth():
    assert classify_gap(D0, D1, 1128.50, 228.90)["factor"] == 0.2      # PHILIPCARB 2018


def test_bonus_one_for_one_is_half():
    assert classify_gap(D0, D1, 400.0, 202.0)["factor"] == 0.5


def test_odd_ratio_is_a_demerger_carrying_value():
    d = classify_gap(D0, D1, 880.85, 101.0)            # GFLLIMITED 2019: 0.1147, no split/bonus ratio
    assert d["kind"].startswith("demerger") and abs(d["factor"] - 101.0 / 880.85) < 1e-12


def test_penny_tick_noise_left_alone():
    assert classify_gap(D0, D1, 0.10, 0.05)["factor"] is None


def test_drop_after_long_suspension_left_alone():
    assert classify_gap(date(2016, 1, 4), date(2016, 3, 1), 200.0, 40.0)["factor"] is None


def test_week_gap_over_a_holiday_still_counts():
    assert classify_gap(date(2016, 10, 28), date(2016, 11, 2), 200.0, 100.0)["factor"] == 0.5


def test_clean_fraction_only_known_ratios():
    assert clean_fraction(0.502) == Fraction(1, 2)
    assert clean_fraction(0.4) == Fraction(2, 5)       # bonus 3:2
    assert clean_fraction(0.1147) is None              # GFL demerger is not a split
    assert clean_fraction(0.135) is None               # between 1/8 and 1/6, near neither
