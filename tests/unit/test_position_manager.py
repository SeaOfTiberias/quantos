"""core/position_manager/rules.py -- Breeze futures rows, the plan, and its checks."""

import json
from datetime import date

from core.position_manager.rules import (
    MAX_SESSIONS, FutPosition, Plan, check_close, check_intraday, make_plan, parse_future, parse_trail_steps,
    set_trail_steps, update_trail,
)

D = date(2026, 10, 22)


def test_parse_breeze_futures_rows():
    row = {"stock_code": "TCS", "action": "Buy", "quantity": "225", "average_price": "2515",
           "product_type": "Futures", "expiry_date": "23-Nov-2026", "right": "Others", "strike_price": "0"}
    p = parse_future(row)
    assert p == FutPosition("TCS", date(2026, 11, 23), 225, 2515.0) and p.side == 1
    short = parse_future({**row, "action": "Sell", "average_price": None, "average_cost": "334"})
    assert short.qty == -225 and short.avg_price == 334.0 and short.side == -1
    assert parse_future({**row, "product_type": "Options"}) is None
    assert parse_future({**row, "quantity": "0"}) is None


def test_tested_plan_levels_long_and_short():
    p = make_plan(FutPosition("TCS", date(2026, 11, 23), 225, 2520.0), "TCS", 80.0, D)
    assert (p.stop, p.emergency, p.target, p.source) == (2460.0, 2380.0, 2580.0, "tested")
    s = make_plan(FutPosition("POWFIN", date(2026, 11, 23), -1300, 334.0), "PFC", 8.8, D)
    assert (s.stop, s.emergency, s.target) == (340.6, 349.4, 327.4)


def test_override_levels_and_no_atr():
    p = make_plan(FutPosition("TCS", date(2026, 11, 23), 225, 2515.0), "TCS", 80.0, D, {"stop": 2495, "target": 2614})
    assert (p.stop, p.target, p.emergency, p.source) == (2495.0, 2614.0, 2415.0, "override")
    q = make_plan(FutPosition("TCS", date(2026, 11, 23), 225, 2515.0), "TCS", None, D)
    assert q.emergency is None and q.target is None


def test_intraday_touches_alert_once():
    p = make_plan(FutPosition("TCS", date(2026, 11, 23), 225, 2520.0), "TCS", 80.0, D)
    assert check_intraday(p, 2500.0) == []                          # a dip above the emergency is noise
    assert [e.kind for e in check_intraday(p, 2581.0)] == ["TARGET"]
    assert check_intraday(p, 2590.0) == []                          # once
    s = make_plan(FutPosition("POWFIN", date(2026, 11, 23), -1300, 334.0), "PFC", 8.8, D)
    assert [e.kind for e in check_intraday(s, 350.0)] == ["EMERGENCY"]


def test_daily_close_check():
    p = make_plan(FutPosition("TCS", date(2026, 11, 23), 225, 2515.0), "TCS", 80.0, D, {"stop": 2495, "target": 2614})
    # 22 Oct: intraday low 2479 but the close 2506.9 is above the stop -> HOLD (the TCS lesson)
    assert check_intraday(p, 2479.0) == []
    ev = check_close(p, 2506.9, D, 1)
    assert ev.kind == "HOLD" and "session 1 of" in ev.detail and p.last_check == D.isoformat()
    assert check_close(p, 2490.0, D, 2).kind == "CLOSE"
    assert check_close(p, 2550.0, D, MAX_SESSIONS).kind == "TIME"
    assert check_close(p, 2550.0, date(2026, 11, 23), 3).kind == "TIME"   # expiry day


def test_state_round_trip():
    p = make_plan(FutPosition("TCS", date(2026, 11, 23), 225, 2520.0), "TCS", 80.0, D)
    p.sent.append("target")
    assert Plan.from_dict(p.to_dict()) == p


def test_profit_stop_ratchets_and_never_loosens():
    s = make_plan(FutPosition("POWFIN", date(2026, 11, 23), -1300, 334.0), "PFC", 8.8, D)   # short, 1R = 6.6
    assert update_trail(s, 331.0) is None and s.trail is None and s.best == 331.0          # +0.45R: nothing yet
    assert update_trail(s, 330.7) == 333.34                                                # +0.5R: entry +0.1R
    assert update_trail(s, 331.5) is None and s.best == 330.7                              # a bounce doesn't loosen it
    assert update_trail(s, 329.05) == 332.35                                               # +0.75R: entry +0.25R
    assert update_trail(s, 328.0) is None                                                  # no rung past 0.75R
    lng = make_plan(FutPosition("TCS", date(2026, 11, 23), 225, 2520.0), "TCS", 80.0, D)   # long, 1R = 60
    assert update_trail(lng, 2550.0) == 2526.0
    assert update_trail(make_plan(FutPosition("X", date(2026, 11, 23), 100, 10.0), "X", None, D), 12.0) is None


def test_profit_stop_touch_alerts_once():
    s = make_plan(FutPosition("POWFIN", date(2026, 11, 23), -1300, 334.0), "PFC", 8.8, D)
    update_trail(s, 330.0)
    assert check_intraday(s, 333.0) == []
    assert [e.kind for e in check_intraday(s, 333.4)] == ["TRAIL"]
    assert check_intraday(s, 333.6) == []


def test_per_position_trail_steps_tighten_an_open_plan():
    # synthetic long, entry 2000, ATR 80 -> stop 1940, 1R = 60
    lng = make_plan(FutPosition("XYZ", date(2026, 11, 23), 100, 2000.0), "XYZ", 80.0, D)
    assert update_trail(lng, 2020.0) is None                                               # +0.33R: default has no rung
    assert set_trail_steps(lng, {"trail": [[0.5, 0.25], [0.25, 0.04], [0.75, 0.5]]})       # unsorted in the file
    assert lng.trail_steps == [[0.25, 0.04], [0.5, 0.25], [0.75, 0.5]]
    assert not set_trail_steps(lng, {"trail": [[0.25, 0.04], [0.5, 0.25], [0.75, 0.5]]})   # same: no change
    assert update_trail(lng, 2019.0) == 2002.4                                             # best 2020 >= +0.25R: entry +0.04R
    assert update_trail(lng, 2030.0) == 2015.0                                             # +0.5R: entry +0.25R
    assert update_trail(lng, 2045.0) == 2030.0                                             # +0.75R: entry +0.5R
    assert update_trail(lng, 2010.0) is None and lng.trail == 2030.0                       # never loosens
    assert set_trail_steps(lng, {}) and lng.trail_steps is None                            # removed -> default steps
    assert update_trail(lng, 2050.0) is None and lng.trail == 2030.0                       # default rungs are lower: kept
    assert Plan.from_dict(json.loads(json.dumps(lng.to_dict()))) == lng


def test_trail_steps_parse_rejects_bad_values():
    assert parse_trail_steps(None) is None and parse_trail_steps([]) is None
    assert parse_trail_steps([[0.5, 0.6]]) is None            # lock above its reach
    assert parse_trail_steps([[0, -0.1]]) is None
    assert parse_trail_steps([["x", 1]]) is None and parse_trail_steps("0.5") is None
    assert parse_trail_steps([[0.5, 0.25]]) == [[0.5, 0.25]]


def test_old_state_without_trail_fields_loads():
    d = make_plan(FutPosition("TCS", date(2026, 11, 23), 225, 2520.0), "TCS", 80.0, D).to_dict()
    del d["best"], d["trail"], d["trail_steps"]
    p = Plan.from_dict(d)
    assert p.best is None and p.trail is None and p.trail_steps is None


def test_zone_alert_and_map_lines_read_the_map_on_futures_prices(tmp_path, monkeypatch):
    import scripts.run_position_manager as rpm
    import core.market_map.read as mr
    zone = {"low": 960, "high": 975, "mid": 967.5, "strong": True, "families": ["structure"], "why": "W demand base"}
    seen = []
    monkeypatch.setattr(mr, "current_map", lambda sym: seen.append(sym) or
                        {"symbol": sym, "built_for": "2026-10-29", "close": 1000.0, "zones": [zone]})
    monkeypatch.setattr(rpm, "_MAPS", {})
    p = Plan(code="XYZ", symbol="XYZ", expiry=date(2026, 11, 24), side=-1, qty=-100, entry=1000.0, atr=40.0,
             stop=1030.0, emergency=1070.0, target=970.0, entry_date=date(2026, 10, 29))
    assert "(cash prices)" in rpm.map_lines(p, 1000)[0]
    assert "futures = cash +5" in rpm.map_lines(p, 1000, basis=5)[0]
    sent = []
    m = rpm.Manager.__new__(rpm.Manager)
    m.notify = type("N", (), {"send": staticmethod(sent.append)})()
    m.zone_alert("k", p, 978, date(2026, 10, 30), basis=5)            # 978 is in 965-980 on futures, not in cash 960-975
    assert len(sent) == 1 and "965–980" in sent[0] and "W demand base" in sent[0] and "v3, untested" in sent[0]
    assert seen == ["XYZ"]                                            # one read per stock per day
    m.zone_alert("k", p, 978, date(2026, 10, 30), basis=0)
    assert len(sent) == 1


def test_refresh_applies_levels_trail_to_an_open_plan_without_replanning(tmp_path, monkeypatch):
    import scripts.run_position_manager as rpm
    pos = FutPosition("XYZ", date(2026, 11, 23), 100, 2000.0)
    plan = make_plan(pos, "XYZ", 80.0, D)
    plan.gtt_id, plan.best = "G1", 2031.0
    levels = tmp_path / "levels.json"
    levels.write_text(json.dumps({"XYZ": {"trail": [[0.25, 0.04], [0.5, 0.25], [0.75, 0.5]]}}))
    monkeypatch.setattr(rpm, "LEVELS_PATH", levels)
    sent, rested = [], []
    m = rpm.Manager.__new__(rpm.Manager)
    m.notify = type("N", (), {"send": staticmethod(sent.append)})()
    m.data = type("D", (), {"positions": staticmethod(lambda: [pos])})()
    m.executor = type("E", (), {"rest": staticmethod(lambda k, p: rested.append(k))})()
    m.plans = {pos.key: plan}
    m.save = lambda: None
    m.refresh()
    assert m.plans[pos.key] is plan and plan.gtt_id == "G1" and plan.stop == 1940.0   # same plan, not re-made
    assert plan.trail_steps == [[0.25, 0.04], [0.5, 0.25], [0.75, 0.5]]
    assert len(sent) == 1 and "profit stop steps now" in sent[0] and rested == []
    m.refresh()
    assert len(sent) == 1                                                            # announced once
    assert update_trail(plan, 2025.0) == 2015.0                                      # best 2031 = +0.52R -> entry +0.25R
