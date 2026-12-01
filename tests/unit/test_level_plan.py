from datetime import date, datetime, timedelta

import pytest

from core.intraday import level_plan as lp


def _bars(d, path, start=(9, 15)):
    """path: list of (o, h, l, c) per 5-minute bar from 09:15."""
    t0 = datetime(d.year, d.month, d.day, *start)
    return [lp.Bar(t0 + timedelta(minutes=5 * i), *x) for i, x in enumerate(path)]


def test_pivots():
    p = lp.pivots(110, 90, 105)
    assert p["P"] == pytest.approx(101.6667, abs=1e-3)
    assert p["BC"] == 100 and p["TC"] == pytest.approx(103.3333, abs=1e-3)
    assert p["R1"] == pytest.approx(113.333, abs=1e-3) and p["S1"] == pytest.approx(93.333, abs=1e-3)
    assert p["R2"] == pytest.approx(121.667, abs=1e-3) and p["S2"] == pytest.approx(81.667, abs=1e-3)


def test_clusters_single_linkage_and_min_members():
    lv = [("a", 100.0), ("b", 100.1), ("c", 100.25), ("d", 101.0), ("e", 105.0), ("f", 105.1)]
    cl = lp.clusters(lv)
    assert [(c["lo"], c["hi"]) for c in cl] == [(100.0, 100.25), (105.0, 105.1)]   # d alone: dropped


def test_levels_use_prior_week_and_month_only():
    days = [lp.Day(date(2026, 10, 30), 100, 110, 90, 105), lp.Day(date(2026, 11, 2), 105, 120, 100, 118),
            lp.Day(date(2026, 11, 9), 118, 125, 115, 120)]
    names = dict(lp.levels_for(date(2026, 11, 10), days))
    assert names["PDH"] == 125 and names["PDL"] == 115
    w = lp.pivots(120, 100, 118)                       # ISO week of 2026-11-02 (prior to the week of 11-10)
    assert names["W P"] == pytest.approx(w["P"])
    m = lp.pivots(110, 90, 105)                        # October
    assert names["M P"] == pytest.approx(m["P"])
    assert lp.levels_for(date(2026, 10, 30), days) == []


def test_daily_bars_drop_short_days():
    d = date(2026, 11, 2)
    full = _bars(d, [(100, 101, 99, 100)] * 75)
    short = _bars(date(2026, 11, 3), [(100, 101, 99, 100)] * 10)
    out = lp.daily_bars(full + short)
    assert len(out) == 1 and out[0].d == d


def _session_path(dip_to, reclaim_close, after):
    # 6 opening bars around 105, then bars from 09:45
    op = [(105, 105.5, 104.5, 105)] * 6
    return op + [(105, 105, dip_to, 102), (102, 102.5, 101, 101.5), (101.5, 102, 101, reclaim_close)] + after


def test_long_trigger_entry_stop_target():
    d = date(2026, 11, 2)
    band = dict(lo=100.0, hi=101.5, members=["x", "y"])
    opp = dict(lo=110.0, hi=110.5, members=["u", "v"])
    after = [(102.2, 103, 102, 102.8)] + [(103, 111, 102.9, 110.6)] + [(110, 110, 110, 110)] * 60
    bars = _bars(d, _session_path(100.8, 102.0, after))
    r = lp.session(bars, [band, opp], "up", atr_d=5.0)
    assert r.status == "trade" and r.side == "long"
    assert r.trigger_ts.strftime("%H:%M") == "09:55" and r.entry_ts.strftime("%H:%M") == "10:00"
    assert r.entry == 102.2 and r.stop == pytest.approx(99.5) and r.target == 110.0
    assert r.reason == "target" and r.gross_r == pytest.approx((110 - 102.2) / 2.7)
    assert r.net_r == pytest.approx(r.gross_r - 0.0006 * 102.2 / 2.7)


def test_rr_too_small_skips_and_stop_first_when_both_hit():
    d = date(2026, 11, 2)
    band = dict(lo=100.0, hi=101.5, members=["x", "y"])
    near = dict(lo=106.0, hi=106.2, members=["u", "v"])   # above the 09:45 price 105: RR 3.8/2.7 = 1.41
    bars = _bars(d, _session_path(100.8, 102.0, [(102.2, 103, 102, 102.8)] * 70))
    r = lp.session(bars, [band, near], "up", atr_d=5.0)
    assert r.status == "no trade: no trigger" and "R:R" in r.skipped[0][1]
    far = dict(lo=110.0, hi=110.5, members=["u", "v"])
    bars = _bars(d, _session_path(100.8, 102.0, [(102.2, 111, 99, 105)] + [(105, 105, 105, 105)] * 60))
    r = lp.session(bars, [band, far], "up", atr_d=5.0)
    assert r.reason == "stop" and r.exit == pytest.approx(99.5) and r.gross_r == pytest.approx(-1.0)


def test_no_trade_days():
    d = date(2026, 11, 2)
    bars = _bars(d, [(105, 105.5, 104.5, 105)] * 75)
    assert lp.session(bars, [], "neutral", 5.0).status.startswith("no trade: trend")
    wide = _bars(d, [(105, 110, 99, 105)] * 75)
    assert "1 ATR" in lp.session(wide, [], "up", 5.0).status
    assert lp.session(bars, [dict(lo=120, hi=121, members=[1, 2])], "up", 5.0).status == "no trade: no with-trend cluster"


def test_short_mirror_and_time_exit():
    d = date(2026, 11, 2)
    band = dict(lo=108.5, hi=110.0, members=["x", "y"])
    opp = dict(lo=95.0, hi=96.0, members=["u", "v"])
    op = [(105, 105.5, 104.5, 105)] * 6
    path = op + [(105, 109.2, 105, 108), (108, 109, 107.5, 108.2), (108.2, 108.5, 107, 107.6)] + \
        [(107.5, 107.8, 107, 107.2)] * 70
    r = lp.session(_bars(d, path), [band, opp], "down", atr_d=5.0)
    assert r.status == "trade" and r.side == "short" and r.stop == pytest.approx(110.5)
    assert r.target == 96.0 and r.reason == "15:15" and r.exit_ts.strftime("%H:%M") == "15:15"


def test_live_upto_reports_open_trade():
    d = date(2026, 11, 2)
    band = dict(lo=100.0, hi=101.5, members=["x", "y"])
    opp = dict(lo=110.0, hi=110.5, members=["u", "v"])
    bars = _bars(d, _session_path(100.8, 102.0, [(102.2, 103, 102, 102.8)] * 70))
    r = lp.session(bars, [band, opp], "up", 5.0, upto=datetime(2026, 11, 2, 10, 30))
    assert r.status == "open" and r.entry == 102.2


def test_make_plan_and_text():
    from scripts import intraday_plan as ip
    d = date(2026, 11, 3)
    hist = _bars(date(2026, 10, 30), [(100, 110, 90, 105)] + [(105, 105, 105, 105)] * 74)
    hist += _bars(date(2026, 11, 2), [(105, 120, 100, 118)] + [(118, 118, 118, 118)] * 74)
    today = _bars(d, [(118, 118.5, 117.5, 118)] * 6)
    p = ip.make_plan("NIFTY", d, hist, today, "neutral")
    assert p["status"].startswith("no trade today: the daily trend is neutral")
    assert "No trade today" in "\n".join(ip.plan_text(p))
    p = ip.make_plan("NIFTY", d, hist, today, None)
    assert "unknown" in p["status"]


def test_chain_expiry_pick_keeps_monthly():
    from core.ideas.chain import pick_expiries
    ex = [date(2026, 12, 2), date(2026, 12, 9), date(2026, 12, 16), date(2026, 12, 29), date(2027, 1, 5), date(2027, 1, 25)]
    assert pick_expiries(ex) == [date(2026, 12, 2), date(2026, 12, 9), date(2026, 12, 29), date(2027, 1, 25)]
    assert pick_expiries([date(2026, 12, 29), date(2027, 1, 25)]) == [date(2026, 12, 29), date(2027, 1, 25)]


def test_amendment_cpr_is_one_reference():
    assert lp.reference("D P") == lp.reference("D BC") == lp.reference("D TC") == "D CPR"
    assert lp.reference("W P") == "W CPR" and lp.reference("D R1") == "D R1" and lp.reference("PDL") == "PDL"
    assert lp.clusters([("D BC", 100.0), ("D P", 100.05), ("D TC", 100.1)]) == []          # one reference
    assert len(lp.clusters([("D BC", 100.0), ("D P", 100.05), ("PDL", 100.1)])) == 1


def test_amendment_min_stop_distance():
    band = dict(lo=100.0, hi=100.5)
    assert lp.stop_for(band, 100.6, True, 40.0) == pytest.approx(100.6 - 10.0)   # 0.25 ATR wins over 100 - 4
    assert lp.stop_for(band, 101.0, True, 4.0) == pytest.approx(99.6)            # band edge - 0.1 ATR wins
    assert lp.stop_for(band, 99.9, False, 40.0) == pytest.approx(109.9)
