import json
from datetime import date

import pytest

from scripts import e4_paper as ep


def test_cycle_dates():
    sessions = [date(2026, 12, d) for d in (1, 2, 3, 4, 7, 8, 9, 10, 11, 14, 15, 16, 17, 18, 21, 22, 23, 24, 28, 29)]
    e, x = ep.cycle_dates(date(2026, 12, 1), date(2026, 12, 29), sessions)
    assert e == date(2026, 12, 8) and x == date(2026, 12, 28)


def test_announced_and_action_skip():
    e, x = date(2026, 12, 8), date(2026, 12, 28)
    assert ep.announced_skip([date(2026, 11, 29)], e, x)          # E - 9: inside the pad
    assert not ep.announced_skip([date(2026, 11, 28)], e, x)      # E - 10: outside
    assert ep.announced_skip([date(2027, 1, 7)], e, x)            # X + 10
    assert ep.action_skip([{"ex": "2026-12-10", "purpose": "Bonus 1:1"}], e, x) == "Bonus 1:1"
    assert ep.action_skip([{"ex": "2026-12-08", "purpose": "Split"}], e, x) == ""


def test_voided_only_on_jump_with_missing_strike():
    assert ep.voided(660.0, 396.0, row_found=False)
    assert not ep.voided(660.0, 396.0, row_found=True)          # a real crash: strike still listed
    assert not ep.voided(660.0, 640.0, row_found=False)         # untraded strike, normal day
    assert not ep.voided(None, 396.0, row_found=False)


def test_leg_net_matches_backtest_cost():
    assert ep.leg_net(4.0, 0.5, 1000) == pytest.approx(
        (3.5 - ep.p1.leg_cost(4.0, 0.5, ep.p1.H_OTM, ep.p1.MIN_HAIRCUT)) * 1000)


def test_store_fresh(tmp_path, monkeypatch):
    (tmp_path / "bars").mkdir()
    (tmp_path / "bars" / "RELIANCE.csv").write_text("date,s,o,h,l,c,v,val\n2026-11-30,EQ,1,1,1,1,1,1\n")
    monkeypatch.setenv("QUANTOS_L1_STORE", str(tmp_path))
    assert ep.store_fresh(date(2026, 11, 30)) and not ep.store_fresh(date(2026, 12, 1))


def test_reference_file_has_sectors_and_results():
    ref = json.loads(ep.REF.read_text(encoding="utf-8"))
    assert ref["sectors"].get("RELIANCE") and ref["results"].get("RELIANCE")
