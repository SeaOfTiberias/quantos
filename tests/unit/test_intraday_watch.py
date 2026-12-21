"""core/ops/intraday_watch.py: pool rows, pivots, RVOL baseline, the 5-minute state machine, the spread pick.
Synthetic bars only."""
from datetime import datetime, timedelta

import pytest

from core.ops import intraday_watch as W


def daily(n=60, base=100.0, vol=1000.0):
    return [dict(o=base, h=base + 1, l=base - 1, c=base, vol=vol) for _ in range(n)]


def test_pool_row_long_breakout():
    rows = daily()
    rows.append(dict(o=100, h=104, l=100, c=103.5, vol=2000))
    r = W.pool_row("SYN", rows)
    assert r["side"] == "long" and r["vol_x"] == 2.0 and "20-day high 101" in r["why"] and "52-week high" in r["why"]


def test_pool_row_needs_volume_and_trend_side():
    rows = daily()
    rows.append(dict(o=100, h=104, l=100, c=103.5, vol=1200))
    assert W.pool_row("SYN", rows) is None                     # 1.2x < 1.5x
    rows = daily()
    rows.append(dict(o=100, h=100, l=96, c=96.5, vol=3000))
    assert W.pool_row("SYN", rows)["side"] == "short"


def test_pool_row_recent_breakout_still_holding():
    rows = daily()
    rows.append(dict(o=100, h=104, l=100, c=103.5, vol=2500))      # breaks out
    rows.append(dict(o=103, h=104, l=102, c=102.5, vol=1100))      # pulls back, still above 101
    r = W.pool_row("SYN", rows)
    assert r["side"] == "long" and r["age"] == 1 and r["vol_x"] == 2.5
    rows.append(dict(o=102, h=102, l=100, c=100.5, vol=1100))      # back under the level: out
    assert W.pool_row("SYN", rows) is None


def test_build_pool_keeps_adds_first_and_caps():
    rows = [dict(sym=f"S{i}", side="long", why="", vol_x=1.5 + i, src="breakout") for i in range(20)]
    adds = [dict(sym="ADD", side="short", why="call")]
    p = W.build_pool(rows, adds, cap=5)
    assert [x["sym"] for x in p] == ["ADD", "S19", "S18", "S17", "S16"]


def test_pivots():
    p = W.pivots(110, 90, 100)
    assert p == dict(P=100.0, R1=110.0, S1=90.0)


def mk_day(d, closes, vol=100.0, start="09:15"):
    t = datetime.strptime(f"{d} {start}", "%Y-%m-%d %H:%M")
    return [W.Bar(t + i * W.BAR, c, c + 0.2, c - 0.2, c, vol) for i, c in enumerate(closes)]


def test_rvol_baseline_is_mean_cumulative_volume():
    b = W.rvol_baseline([mk_day("2026-12-16", [1, 1, 1], vol=100), mk_day("2026-12-17", [1, 1, 1], vol=300)])
    assert b == {"09:15": 200.0, "09:20": 400.0, "09:25": 600.0}


def ctx(side="long", **kw):
    base = {f"{9 + (15 + 5 * i) // 60:02d}:{(15 + 5 * i) % 60:02d}": 100.0 * (i + 1) for i in range(75)}
    c = dict(side=side, P=100.0, R1=101.0, S1=99.0, atr=10.0, baseline=base, day="2026-12-18")
    c.update(kw)
    return c


def history():
    out = []
    for k, d in enumerate(["2026-12-15", "2026-12-16", "2026-12-17"]):
        out += mk_day(d, [100.0 + 0.01 * (i % 7) for i in range(75)])
    return out


def test_step_arms_then_triggers_on_a_strong_rise():
    closes = [100.5 + 0.05 * i for i in range(4)] + [101.0 + 0.3 * i for i in range(20)]
    bars = history() + mk_day("2026-12-18", closes, vol=200.0)
    s = W.new_state()
    evs = W.step(s, bars, ctx(), datetime(2026, 12, 18, 11, 30))
    kinds = [e["event"] for e in evs]
    assert kinds[0] == "armed" and evs[0]["bar"] >= "09:25"          # first close at or after 09:30
    assert "triggered" in kinds
    t = next(e for e in evs if e["event"] == "triggered")
    assert t["rsi"] > 70 and t["close"] > 101.0
    assert s["n_triggers"] >= 1


def test_step_no_arm_on_low_volume():
    closes = [101.0 + 0.3 * i for i in range(20)]
    bars = history() + mk_day("2026-12-18", closes, vol=100.0)        # RVOL 1.0
    evs = W.step(W.new_state(), bars, ctx(), datetime(2026, 12, 18, 11, 30))
    assert evs == []


def test_step_no_chase_blocks_far_from_vwap():
    closes = [100.0] * 3 + [110.0] * 10                                # jumps 10 above a VWAP still near 100-105
    bars = history() + mk_day("2026-12-18", closes, vol=200.0)
    evs = W.step(W.new_state(), bars, ctx(atr=2.0), datetime(2026, 12, 18, 11, 30))
    assert not any(e["event"] == "armed" for e in evs)


def test_step_invalidates_below_vwap_and_pivot():
    closes = [100.5] * 3 + [99.0] * 5
    bars = history() + mk_day("2026-12-18", closes, vol=200.0)
    s = W.new_state()
    evs = W.step(s, bars, ctx(), datetime(2026, 12, 18, 11, 30))
    assert evs[-1]["event"] == "invalidated" and s["status"] == "INVALIDATED"
    more = mk_day("2026-12-18", [99.0] * 8 + [105.0] * 5, vol=400.0)
    assert W.step(s, history() + more, ctx(), datetime(2026, 12, 18, 12, 0)) == []


def test_step_ignores_bars_after_1330_and_is_incremental():
    closes = [101.0 + 0.3 * i for i in range(20)]
    bars = history() + mk_day("2026-12-18", closes, vol=200.0)
    s = W.new_state()
    first = W.step(s, bars, ctx(), datetime(2026, 12, 18, 9, 40))
    again = W.step(s, bars, ctx(), datetime(2026, 12, 18, 9, 40))
    assert again == [] and s["last_bar"] == "09:35"
    late = mk_day("2026-12-18", [101.0 + 0.3 * i for i in range(60)], vol=200.0, start="09:15")
    s2 = dict(W.new_state(), last_bar="13:25")
    assert W.step(s2, history() + late, ctx(), datetime(2026, 12, 18, 14, 30)) == []
    assert first is not None


def test_step_short_mirror():
    closes = [99.5 - 0.05 * i for i in range(4)] + [99.0 - 0.3 * i for i in range(20)]
    bars = history() + mk_day("2026-12-18", closes, vol=200.0)
    evs = W.step(W.new_state(), bars, ctx("short"), datetime(2026, 12, 18, 11, 30))
    assert evs[0]["event"] == "armed" and any(e["event"] == "triggered" for e in evs)


def test_pick_spread_fits_cap_and_widest_within_atr():
    rows = [dict(strike=k, right="CE", bid=b, ask=a) for k, b, a in
            [(2060, 34.6, 35.8), (2080, 24.35, 24.85), (2100, 16.65, 16.95), (2120, 11.45, 11.85),
             (2140, 8.15, 8.4), (2160, 5.6, 6.25), (2200, 3.4, 3.55)]]
    s = W.pick_spread(rows, "long", 2073.9, 46.5, 350)
    # 2080/2120 costs 13.4 x 350 = 4,690 (fits); 2080/2140 costs 16.7 x 350 = 5,845 (over the cap)
    assert (s["long_k"], s["short_k"], s["max_loss"]) == (2080, 2120, 4690)


def test_pick_spread_none_when_nothing_fits():
    rows = [dict(strike=k, right="CE", bid=b, ask=a) for k, b, a in [(100, 50, 51), (110, 40, 41)]]
    assert W.pick_spread(rows, "long", 99, 50, 1000) is None


def test_mover_time_adjusted():
    now = datetime(2026, 12, 18, 10, 30)                               # 75 of 375 minutes = 0.2 of the day
    assert W.mover(3.0, 500, 1000, now) == 2.5
    assert W.mover(1.0, 5000, 1000, now) is None
    assert W.mover(3.0, 300, 1000, now) is None


def test_event_text_trigger_has_release_line():
    sp = dict(right="CE", long_k=2080, short_k=2100, debit=13.25, width=20, max_loss=4638, max_gain=2362, lot=350,
              long_ba_pct=2.0, short_ba_pct=1.8)
    ev = dict(event="triggered", n=1, bar="09:45", close=2098.0, vwap=2088.0, rvol=2.1, late_min=0.5, rsi=74.0,
              band=2095.0, pivot=2089.9)
    t = W.event_text("SUNPHARMA", dict(ctx(), why="breakout"), ev, sp, "SUNPHA", "2026-12-29")
    assert "qorder spread-open SUNPHA 2026-12-29 call 2080 2100 350 --max-debit 13.91 --yes" in t


def test_event_text_rearm_label():
    ev = dict(event="armed", bar="13:20", close=2164.0, vwap=2137.5, rvol=3.45, late_min=0.8, n_armed=3)
    t = W.event_text("SUNPHARMA", dict(ctx(), why="breakout"), ev)
    assert t.startswith("SUNPHARMA LONG RE-ARMED (#3 today) on the 13:20 5m bar")
    assert "ARMED on" in W.event_text("SUNPHARMA", dict(ctx(), why=""), dict(ev, n_armed=1))


def test_rearm_alert_cooldown():
    assert W.send_arm_alert(None, "09:45")
    assert not W.send_arm_alert("09:45", "09:55")             # 10 minutes: held back
    assert W.send_arm_alert("09:45", "10:00")                 # 15 minutes: sent
    assert W.send_arm_alert("12:50", "13:20")


def test_full_spread_sessions_needs_every_slot():
    slots = {(10, 0), (11, 30), (13, 0)}
    ats = ["2026-12-18T13:00:40+05:30",                                            # partial day
           "2026-12-21T10:00:50+05:30", "2026-12-21T11:31:10+05:30", "2026-12-21T13:02:00+05:30",
           "2026-12-22T10:00:50+05:30", "2026-12-22T10:00:51+05:30", "2026-12-22T13:00:50+05:30"]
    assert W.spread_sessions(ats, slots) == (1, 3)


def test_spread_ready_counts_one_partial_session():
    slots = {(10, 0), (11, 30), (13, 0)}
    full = [f"2026-12-2{d}T{t}:50+05:30" for d in (1, 2, 3, 4) for t in ("10:00", "11:30", "13:00")]
    assert not W.spread_ready(full, slots)                                           # 4 sessions
    assert W.spread_ready(full + ["2026-12-18T13:00:40+05:30"], slots)               # + 12-18 partial
    assert not W.spread_ready(full[:-1] + ["2026-12-18T13:00:40+05:30"], slots)      # only 3 full


def test_paper_entry_long_and_short_stops():
    ev = dict(event="triggered", n=1, bar="11:10", close=2026.4, spread={"debit": 26.2}, code="WAAENE", expiry="2026-12-29")
    rec = W.paper_entry("2026-12-21", "WAAREEENER", dict(side="short", atr=78.19), ev, "2026-12-21T11:15:59")
    assert rec["id"] == "2026-12-21-WAAREEENER-1"
    assert rec["stop"] == round(2026.4 + 0.25 * 78.19, 2)
    assert rec["spread"] == {"debit": 26.2} and rec["mode"] == "paper"
    rec = W.paper_entry("2026-12-21", "X", dict(side="long", atr=10.0), dict(ev, close=100.0, n=2), "t")
    assert rec["stop"] == 97.5 and rec["id"] == "2026-12-21-X-2"
    assert "stop 97.5" in W.paper_line(rec)


def test_paper_stop_matches_backtest_engine():
    from research.intraday_funnel import engine as E
    assert W.PAPER_STOP_ATR == E.STOP_ATR
