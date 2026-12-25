"""Down-window log of scripts/st_rsi_paper.py (user, 2026-12-24): synthetic times only."""
import importlib.util
import json
from datetime import datetime
from pathlib import Path

_spec = importlib.util.spec_from_file_location("st_rsi_paper_script",
                                               Path(__file__).resolve().parents[2] / "scripts" / "st_rsi_paper.py")
S = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(S)


def _rows(d: Path) -> list[dict]:
    p = d / "down_windows.jsonl"
    return [json.loads(l) for l in p.read_text().splitlines()] if p.exists() else []


def test_window_opens_on_failures_and_closes_on_first_good_run(tmp_path):
    for hm in ("09:18", "09:21", "09:39"):
        S.note_down(tmp_path, datetime(2026, 12, 24, *map(int, hm.split(":"))), "broker connect failed (Fyers token)")
    assert _rows(tmp_path) == []
    w = S.close_down(tmp_path, datetime(2026, 12, 24, 9, 42), {"F NIFTY": "no action"})
    assert (w["from"], w["to"], w["minutes"], w["fails"], w["caught_up"]) == ("09:18:00", "09:42:00", 24.0, 3, True)
    assert w["after"] == {"F NIFTY": "no action"}
    assert _rows(tmp_path) == [w]
    assert not (tmp_path / "down_open.json").exists()


def test_good_run_without_a_window_writes_nothing(tmp_path):
    assert S.close_down(tmp_path, datetime(2026, 12, 24, 9, 18), {}) is None
    assert _rows(tmp_path) == []


def test_window_left_open_overnight_closes_at_1530_not_caught_up(tmp_path):
    S.note_down(tmp_path, datetime(2026, 12, 23, 14, 0), "broker connect failed (Fyers token)")
    S.note_down(tmp_path, datetime(2026, 12, 24, 9, 18), "broker connect failed (Fyers token)")
    rows = _rows(tmp_path)
    assert len(rows) == 1 and rows[0]["date"] == "2026-12-23" and rows[0]["to"] == "15:30:00"
    assert rows[0]["minutes"] == 90.0 and rows[0]["caught_up"] is False
    w = S.close_down(tmp_path, datetime(2026, 12, 24, 9, 30), {"F NIFTY": "no action"})
    assert (w["date"], w["from"], w["minutes"]) == ("2026-12-24", "09:18:00", 12.0)
