"""core/market_map/call_plan.py: map plans for screener calls (synthetic cards and bars only)."""
import pandas as pd

from core.market_map import call_plan as cp


def _bars(lows, highs=None, closes=None, start="2026-10-01"):
    n = len(lows)
    highs = highs or [x + 4 for x in lows]
    closes = closes or [x + 2 for x in lows]
    return pd.DataFrame(dict(date=pd.bdate_range(start, periods=n), o=[x + 1 for x in lows], h=highs, l=lows, c=closes))


def _card(price=100.0, atr=2.0, **kw):
    c = dict(sym="TEST", price=price, atr_d=atr, last_date="2026-10-30",
             structure=dict(D=dict(protected=dict(px=90.0), weak=dict(px=104.0)),
                            W=dict(protected=dict(px=110.0), weak=dict(px=85.0))),
             liquidity=dict(above=[], below=[]),
             zones=dict(above=[dict(lo=106.0, hi=108.0, strong=True, why="W bear OB 106-108")],
                        below=[dict(lo=80.0, hi=84.0, strong=False, why="W bull FVG")], inside=[]),
             pivots=dict(W=dict(BC=97.0, P=97.5, TC=98.0), M=dict(BC=91.0, P=91.0, TC=91.0)))
    c.update(kw)
    return c


def test_swing_points_need_two_bars_each_side():
    b = _bars([100, 99, 96, 99, 100, 98])                 # 96 is a swing low; 98 is unconfirmed (last bar)
    assert cp.swing_points(b, "CE") == [(96.0, "D swing low 05 Oct")]


def test_sweep_level_is_structural_only():
    # 2026-11-15 (lesson 9): a single minor swing low, the W CPR 97-98 and a non-strong W FVG are
    # not structural; D protected 90 is 5 ATR away (beyond MAX_ATR): no sweep plan
    b = _bars([100, 99, 96.5, 99, 100, 101, 100])
    assert cp.sweep_level(_card(), b, "CE") is None
    # two swing lows within 0.25 ATR are equal lows: structural; the level is the lower one
    b = _bars([100, 99, 96.6, 99, 100, 99, 96.5, 99, 100, 101])
    sw = cp.sweep_level(_card(), b, "CE")
    assert sw["level"] == 96.5 and sw["kinds"] == ["D equal lows"]
    # D protected 96 with the equal lows 0.25 ATR above it: one pool, swept below 96
    sw = cp.sweep_level(_card(structure=dict(D=dict(protected=dict(px=96.0)))), b, "CE")
    assert sw["level"] == 96.0 and "D protected" in sw["kinds"] and "D equal lows" in sw["kinds"]
    # a put looks above: W protected 110 is 5 ATR away, the strong W bear OB's near edge 106 is 3 ATR
    assert cp.sweep_level(_card(), _bars([100, 99, 98, 99, 100, 101, 100]), "PE")["level"] == 106.0


def test_strong_or_protected_zone_edges_count_others_do_not():
    b = _bars([100, 99, 98, 99, 100, 101, 100])
    c = _card(zones=dict(above=[], inside=[], below=[dict(lo=90.0, hi=95.0, strong=True, why="W bull OB 90-95"),
                                                     dict(lo=97.0, hi=98.0, strong=False, why="D bull FVG")]))
    sw = cp.sweep_level(c, b, "CE")
    assert sw["level"] == 95.0 and sw["kinds"] == ["STRONG W bull OB 90-95"]
    c["zones"]["below"].append(dict(lo=97.2, hi=97.2, strong=False, why="W multi-touch x4"))
    assert cp.sweep_level(c, b, "CE")["level"] == 97.2                # multi-touch is structural and nearer


def test_target_is_nearest_opposing_level_at_least_one_atr_away():
    t = cp.target(_card(), "CE", entry_ref=100.0)
    assert t == dict(level=104.0, kind="D weak")
    t = cp.target(_card(), "CE", entry_ref=103.0)          # 104 is 0.5 ATR away: too close -> the OB at 106
    assert t["level"] == 106.0


def _version(level=96.5, target=104.0, atr=2.0):
    return dict(atr=atr, sweep=dict(level=level, kinds=["x"], atr_away=1.75, target=dict(level=target, kind="D weak")))


def _bar(d, o, h, l, c):
    return dict(date=d, o=o, h=h, l=l, c=c)


def test_sweep_reclaim_entry_and_target():
    v = _version()
    t = cp.new_track("sweep", "CE")
    t = cp.step(t, v, _bar("2026-11-02", 99, 100, 97, 98))         # no sweep yet
    assert t["state"] == "waiting"
    t = cp.step(t, v, _bar("2026-11-03", 98, 98.5, 95.0, 96.0))    # swept 96.5, closed below
    assert t["state"] == "swept" and t["extreme"] == 95.0
    t = cp.step(t, v, _bar("2026-11-04", 96, 98, 94.5, 97.5))      # new extreme 94.5, close back above 96.5
    assert t["state"] == "trigger_pending" and t["stop"] == 94.3   # 94.5 - 0.1 ATR
    t = cp.step(t, v, _bar("2026-11-05", 98.0, 101, 97.5, 100))     # entered at the open, no exit
    assert t["state"] == "triggered" and t["entry"] == 98.0 and abs(t["risk"] - 3.7) < 1e-9
    t = cp.step(t, v, _bar("2026-11-06", 101, 105, 100, 104.5))    # target 104
    assert t["state"] == "target" and t["exit"] == 104.0 and t["r"] == round(6.0 / 3.7, 2)


def test_put_mirror_stops_out():
    v = dict(atr=2.0, sweep=dict(level=104.0, kinds=["x"], atr_away=2.0, target=dict(level=96.0, kind="y")))
    t = cp.new_track("sweep", "PE")
    t = cp.step(t, v, _bar("2026-11-02", 102, 105.0, 101, 103.0))   # swept 104 and closed back below: trigger
    assert t["state"] == "trigger_pending" and t["stop"] == 105.2   # 105 + 0.1 ATR
    t = cp.step(t, v, _bar("2026-11-03", 102.5, 106, 102, 105.5))   # enter 102.5; the stop 105.2 is hit on this bar
    assert t["state"] == "stopped" and t["exit"] == 105.2 and t["r"] == -1.0 and t["pct"] < 0


def test_broke_lapsed_and_skipped():
    v = _version()
    t = cp.new_track("sweep", "CE")
    t = cp.step(t, v, _bar("2026-11-02", 97, 97, 94, 95))           # swept, no reclaim x3 -> broke
    for d in ("2026-11-03", "2026-11-04", "2026-11-05"):
        t = cp.step(t, v, _bar(d, 95, 96, 93, 94))
    assert t["state"] == "broke"
    t = cp.step(cp.new_track("sweep", "CE"), v, _bar("2026-11-02", 100, 104.5, 99, 104))
    assert t["state"] == "lapsed" and "ran without us" in t["events"][-1]["what"]
    t = cp.new_track("sweep", "CE")
    t = cp.step(t, v, _bar("2026-11-02", 97, 98, 95, 97), nxt=_bar("2026-11-03", 94.0, 95, 93, 94))
    assert t["state"] == "skipped"                                   # opened below the stop (94.8)


def test_waiting_plan_expires():
    v = _version()
    t = cp.new_track("sweep", "CE")
    for i in range(cp.EXPIRY):
        t = cp.step(t, v, _bar(f"2026-11-{i + 2:02d}", 99, 100, 98, 99))
    assert t["state"] == "lapsed"


def test_make_plan_and_lines():
    b = _bars([100, 99, 98, 99, 100, 101, 100])
    c = _card(structure=dict(D=dict(protected=dict(px=96.0), weak=dict(px=100.8)), W=dict(weak=dict(px=104.0))))
    v = cp.make_plan(c, b, "CE")
    # the target is measured from the call's price: D weak 100.8 (the call day's high, 0.4 ATR) is too close
    assert v["sweep"]["level"] == 96.0 and v["sweep"]["target"]["level"] == 104.0
    assert "breakout" not in v                                       # no breakout track since 2026-11-15
    lines = cp.plan_lines("TEST", "CE", 100.0, v, "2026-11-13")
    assert lines[0].startswith("🗺 TEST CE · CALL (bullish)") and "Don't buy at tonight's close" in lines[1]
    assert "Level: 96 (-4.0% from the close" in lines[2] and any(x.strip().startswith("• Target: 104") for x in lines)
    assert "Paper plan, not an order." in lines[-1]
    assert cp.make_plan({"error": "x"}, b, "CE")["error"] == "x"


def test_breakout_level_helper_only_right_under_a_level():
    b = _bars([100, 99, 96.5, 99, 100, 101, 100])
    c = _card(structure=dict(D=dict(protected=dict(px=90.0), weak=dict(px=100.8)), W=dict(protected=dict(px=110.0))))
    assert cp.breakout_level(c, b, "CE")["level"] >= 100.8


def test_no_opposing_level_target_is_2r():
    v = dict(atr=2.0, sweep=dict(level=96.5, kinds=["x"], atr_away=1.75, target=None))
    t = cp.new_track("sweep", "CE")
    t = cp.step(t, v, _bar("2026-11-02", 97, 98, 95.0, 97.0), nxt=_bar("2026-11-03", 97.5, 98, 97, 97.5))
    assert t["state"] == "triggered" and t["stop"] == 94.8 and t["target"] == 97.5 + 2 * 2.7


def test_no_entry_when_target_under_one_r_at_the_open():
    v = _version(target=99.0)                                       # stop 94.3 after the sweep below
    t = cp.new_track("sweep", "CE")
    t = cp.step(t, v, _bar("2026-11-02", 97, 98, 94.5, 97.0))        # swept and reclaimed: stop 94.3
    t = cp.step(t, v, _bar("2026-11-03", 97.5, 98, 97, 97.5))        # entry 97.5: reward 1.5 < risk 3.2
    assert t["state"] == "skipped" and "R:R under 1" in t["events"][-1]["what"]


def _dz(kind, lo, hi, price=100.0, atr=2.0):
    from core.market_map.card import _dzone
    return _dzone(dict(kind=kind, lo=lo, hi=hi, formed="2026-06-04", touches=0), price, atr)


def test_daily_zone_near_edge_is_the_target_far_edge_never_a_sweep():
    # RELIANCE 2026-11-13 shape: a daily bear OB just above the price caps the call before D weak
    c = _card(zones_d=dict(above=[_dz("bear_ob", 102.5, 103.5)], below=[_dz("bull_fvg", 93.0, 98.5)], inside=[]))
    assert cp.target(c, "CE", entry_ref=100.0) == dict(level=102.5, kind="D bear OB 102.5-103.5")
    # a daily FVG is not structural liquidity (2026-11-15): no sweep level from it
    assert cp.sweep_level(c, _bars([100, 99, 99.5, 99, 100, 101, 100]), "CE") is None


def test_breakout_close_must_clear_the_daily_zone():
    # SBIN 2026-11-13 shape: D weak just above, inside a daily bear OB that runs higher
    c = _card(structure=dict(D=dict(protected=dict(px=90.0), weak=dict(px=100.8)), W=dict(protected=dict(px=110.0))),
              zones_d=dict(above=[], below=[], inside=[_dz("bear_ob", 99.0, 103.0)]))
    b = _bars([100, 99, 96.5, 99, 100, 101, 100])
    bo = cp.breakout_level(c, b, "CE")
    assert bo["level"] == 103.0 and bo["kinds"][0] == "top of D bear OB 99-103"
    # a daily zone stretching beyond MAX_ATR: no breakout plan
    c["zones_d"]["inside"] = [_dz("bear_ob", 99.0, 110.0)]
    assert cp.breakout_level(c, b, "CE") is None


# ─── 2026-11-16: locked level, reclaim margin, one re-sweep, the Darvas confirm starter ───────


def test_level_is_locked_at_the_first_plan():
    # GLAND: a newer, nearer level in a later version never replaces the plan's level
    t = cp.new_track("sweep", "CE")
    t = cp.step(t, _version(level=96.5), _bar("2026-11-02", 100, 101, 99, 100))
    assert t["level"] == 96.5 and t["state"] == "waiting"
    t = cp.step(t, _version(level=99.0), _bar("2026-11-03", 100, 101, 98.5, 100))   # trades below 99, not 96.5
    assert t["state"] == "waiting" and t["level"] == 96.5


def test_sweep_needs_a_quarter_atr_through_the_level():
    # GLAND 21 Oct / CYIENT 6 Nov: a poke under the level is not a sweep (0.25 ATR = 0.5 here)
    t = cp.new_track("sweep", "CE")
    t = cp.step(t, _version(), _bar("2026-11-02", 97, 98, 96.1, 97.0))             # 0.4 under: no
    assert t["state"] == "waiting"
    t = cp.step(t, _version(), _bar("2026-11-03", 97, 98, 95.9, 96.4))             # 0.6 under, closed below
    assert t["state"] == "swept"
    t = cp.step(t, _version(), _bar("2026-11-04", 96.4, 97.5, 96, 96.6))           # any close back above
    assert t["state"] == "trigger_pending" and t["stop"] == 95.7


def test_a_newer_protected_level_moves_the_plan_a_zone_edge_does_not():
    t = cp.new_track("sweep", "CE")
    t = cp.step(t, _version(level=96.5), _bar("2026-11-02", 100, 101, 99, 100))
    zone = dict(_version(level=99.0), sweep=dict(level=99.0, kinds=["STRONG W bull OB 97-99"], level_kinds=["STRONG W bull OB 97-99"]))
    t = cp.step(t, zone, _bar("2026-11-03", 100, 101, 99.5, 100))
    assert t["level"] == 96.5                                                       # GLAND: not the OB
    prot = dict(_version(level=98.0), sweep=dict(level=98.0, kinds=["D protected"], level_kinds=["D protected"]))
    t = cp.step(t, prot, _bar("2026-11-04", 100, 101, 99.5, 100))
    assert t["level"] == 98.0                                                       # ZYDUSLIFE: the new D protected
    lower = dict(_version(level=95.0), sweep=dict(level=95.0, kinds=["D protected"], level_kinds=["D protected"]))
    t = cp.step(t, lower, _bar("2026-11-05", 100, 101, 99.5, 100))
    assert t["level"] == 98.0                                                       # never away from price


def test_one_re_sweep_after_a_stop_or_an_rr_skip():
    t = cp.new_track("sweep", "CE", state="triggered", level=96.5, target=104.0, entry=97.5, stop=94.3,
                     risk=3.2, held=0)
    t = cp.step(t, _version(), _bar("2026-11-04", 97, 97.5, 93.0, 96.0))
    assert t["state"] == "stopped"
    r = cp.re_sweep(t)
    assert r["kind"] == "re-sweep" and r["state"] == "swept" and r["level"] == 96.5
    r = cp.step(r, _version(), _bar("2026-11-04", 97, 97.5, 93.0, 96.0))           # the stop-out bar is its sweep
    assert r["extreme"] == 93.0 and r["state"] == "swept"
    r = cp.step(r, _version(), _bar("2026-11-05", 96, 98, 95.5, 97.5), nxt=_bar("2026-11-06", 97.6, 99, 97, 98))
    assert r["state"] == "triggered" and r["stop"] == 92.8 and r["entry"] == 97.6
    assert cp.re_sweep(r) is None                                                   # a re-sweep never re-arms
    s = dict(t, state="skipped", extreme=95.0, events=[dict(what="R:R under 1 at the open: no entry")])
    r = cp.re_sweep(s)
    assert r["state"] == "waiting" and r["beyond"] == 95.0
    r = cp.step(r, _version(), _bar("2026-11-07", 97, 98, 95.5, 97))               # 95.5 is not beyond 95
    assert r["state"] == "waiting"
    assert cp.re_sweep(dict(t, state="broke")) is None


def test_darvas_confirm_starter():
    v = dict(_version(), target=dict(level=108.0, kind="W bear OB"))
    t = cp.confirm_track("CE", _bar("2026-10-07", 100, 103, 99.5, 102.5))
    red = cp.step(t, v, _bar("2026-10-08", 103, 103.5, 100, 101))                  # GLAND 8 Oct: red, below
    assert red["state"] == "unconfirmed"
    weak = cp.step(t, v, _bar("2026-10-08", 101, 102.8, 100.5, 102.4))             # green but under 102.5
    assert weak["state"] == "unconfirmed"
    ok = cp.step(t, v, _bar("2026-10-08", 102, 104, 101, 103.5), nxt=_bar("2026-10-09", 103.6, 104, 103, 104))
    assert ok["state"] == "triggered" and ok["stop"] == 99.3 and ok["target"] == 108.0


# ─── 2026-11-16: Fable's review fixes ──────────────────────────────────────────────────────────


def test_trail_needs_the_level_itself_protected():
    # bug 3: a pool of D protected 99 and a STRONG OB edge 98.2 has its far edge on the OB: no move
    t = cp.new_track("sweep", "CE")
    t = cp.step(t, _version(level=96.5), _bar("2026-11-02", 100, 101, 99.5, 100))
    pool = dict(_version(level=98.2), sweep=dict(level=98.2, kinds=["D protected", "edge of STRONG W bull OB"],
                                                level_kinds=["edge of STRONG W bull OB"]))
    t = cp.step(t, pool, _bar("2026-11-03", 100, 101, 99.5, 100))
    assert t["level"] == 96.5


def test_an_errored_evening_keeps_the_last_atr():
    # bug 2: a version with no ATR must not turn a 0.1-point poke into a sweep
    t = cp.new_track("sweep", "CE")
    t = cp.step(t, _version(), _bar("2026-11-02", 100, 101, 99.5, 100))
    t = cp.step(t, dict(error="card failed"), _bar("2026-11-03", 97, 98, 96.4, 97))
    assert t["state"] == "waiting" and t["atr"] == 2.0


def test_re_sweep_recomputes_a_2r_target_and_gets_the_full_window():
    v = dict(atr=2.0, sweep=dict(level=96.5, kinds=["x"], atr_away=1.75, target=None))
    t = cp.new_track("sweep", "CE")
    t = cp.step(t, v, _bar("2026-11-02", 97, 98, 95.0, 97.0), nxt=_bar("2026-11-03", 97.5, 98, 97, 97.5))
    assert t["target_2r"] and t["target"] == 102.9
    t = cp.step(t, v, _bar("2026-11-04", 97, 97.5, 94.0, 95.0))                     # stopped at 94.8
    r = cp.re_sweep(t)
    assert t["state"] == "stopped" and r["target"] is None                          # bug 1
    for d in ("2026-11-04", "2026-11-05", "2026-11-06", "2026-11-09"):              # stop bar + 3 sessions
        r = cp.step(r, v, _bar(d, 95, 96, 94.5, 95.5))
    assert r["state"] == "broke" and r["since_sweep"] == 3                          # bug 4


def test_results_blackout_and_exit_before_results():
    t = cp.new_track("sweep", "CE", state="trigger_pending", level=96.5, target=104.0, stop=94.3,
                     next_results="2026-11-09")
    t = cp.open_trade(t, _bar("2026-11-03", 97.5, 98, 97, 97.5))                  # 4 sessions to results
    assert t["state"] == "skipped" and "results on 2026-11-09" in t["events"][-1]["what"]
    t = cp.new_track("sweep", "CE", state="trigger_pending", level=96.5, target=104.0, stop=94.3,
                     next_results="2026-11-17")
    t = cp.open_trade(t, _bar("2026-11-03", 97.5, 98, 97, 97.5))                  # 10 sessions away: enter
    assert t["state"] == "triggered"
    t = cp.step(t, _version(), _bar("2026-11-16", 98, 99, 97.8, 98.6))            # results tomorrow
    assert t["state"] == "results" and t["exit"] == 98.6
