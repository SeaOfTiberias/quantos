"""E4 phase 1 rules (docs/E4_LARGECAP_CONDOR_PREREG_2026-11-29.md). Synthetic rows only."""

import sys
from datetime import date, datetime
from pathlib import Path

import statistics

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.fno.bhavcopy_options import OptRow  # noqa: E402
import scripts.measure_largecap_condor as m  # noqa: E402

D, X = date(2024, 3, 7), date(2024, 3, 28)


def row(k, opt, close, vol=10, settle=0.0):
    return OptRow(D, "ABC", X, k, opt, close, settle, vol, 100, None)


def test_b76_iv_round_trip():
    p = m.b76_price(1000, 900, 21 / 365, 0.3, "PE")
    assert m.b76_iv(p, 1000, 900, 21 / 365, "PE") == pytest.approx(0.3, abs=1e-6)
    assert m.b76_iv(0.0, 1000, 900, 21 / 365, "PE") is None          # at intrinsic: not invertible


def test_b76_delta_put_call_parity_r0():
    d_c = m.b76_delta(1000, 1000, 0.1, 0.25, "CE")
    d_p = m.b76_delta(1000, 1000, 0.1, 0.25, "PE")
    assert d_c - d_p == pytest.approx(1.0)


def test_pick_leg_nearest_ten_delta_otm_traded_only():
    f, t, vol = 1000.0, 21 / 365, 0.30
    strikes = [860, 880, 900, 920, 940, 960, 980]
    opts = [row(k, "PE", round(m.b76_price(f, k, t, vol, "PE"), 2)) for k in strikes]
    opts.append(row(1000, "PE", 30.0))                          # not out of the money: never picked
    best = min(strikes, key=lambda k: abs(abs(m.b76_delta(f, k, t, vol, "PE")) - 0.10))
    r, iv, d = m.pick_leg(opts, f, t, "PE")
    assert r.strike == best and 0.07 <= d <= 0.15
    untraded = [row(k, "PE", o.close, vol=0) for k, o in zip(strikes, opts)]
    assert m.pick_leg(untraded, f, t, "PE") is None             # volume 0 everywhere: side skipped


def test_pick_leg_none_outside_band():
    f, t = 1000.0, 21 / 365
    opts = [row(700, "PE", 0.05)]                               # tiny delta, far outside [0.07, 0.15]
    assert m.pick_leg(opts, f, t, "PE") is None


def test_pick_leg_tie_goes_further_from_f(monkeypatch):
    monkeypatch.setattr(m, "b76_iv", lambda *a: 0.3)
    monkeypatch.setattr(m, "b76_delta", lambda f, k, t, v, r: {900: -0.125, 880: -0.075}[k])   # both 0.025 from 0.10
    picked = m.pick_leg([row(900, "PE", 2.0), row(880, "PE", 1.0)], 1000.0, 21 / 365, "PE")
    assert picked[0].strike == 880


def test_exit_price_fallbacks():
    assert m.exit_price(row(900, "PE", 1.5), 950, 900, "PE") == (1.5, "close")
    assert m.exit_price(row(900, "PE", 1.5, vol=0, settle=0.8), 950, 900, "PE") == (0.8, "settle")
    assert m.exit_price(row(900, "PE", 1.5, vol=0), 880, 900, "PE") == (20.0, "intrinsic")
    assert m.exit_price(None, 950, 900, "PE") == (0.0, "intrinsic")
    assert m.exit_price(None, 1010, 1000, "CE") == (10.0, "intrinsic")


def test_leg_cost_has_min_haircut_each_side():
    c0 = m.leg_cost(2.0, 0.0, 0.0)
    assert c0 == pytest.approx(m.leg_cost(2.0, 0.0, 0.0))
    # h = 0: haircut is the Rs0.025 floor on both sides
    from core.options.vrp.costs import entry_leg_cost
    sell = entry_leg_cost(2.0, m.COST_DATE).total
    assert c0 == pytest.approx(sell + 0.05)
    # large h: proportional haircut
    assert m.leg_cost(2.0, 1.0, 0.2) - m.leg_cost(2.0, 1.0, 0.0) == pytest.approx(0.4 + 0.2 - 0.05)


def test_amfi_list_in_force():
    assert m.amfi_list_for(date(2024, 1, 31)) == "2023H1"
    assert m.amfi_list_for(date(2024, 2, 1)) == "2023H2"
    assert m.amfi_list_for(date(2024, 7, 31)) == "2023H2"
    assert m.amfi_list_for(date(2024, 8, 1)) == "2024H1"


def test_entry_exit():
    sessions = [date(2024, 3, d) for d in (1, 4, 5, 6, 7, 8, 11, 26, 27)]
    assert m.entry_exit(date(2024, 3, 28), sessions) == (date(2024, 3, 7), date(2024, 3, 27))
    assert m.entry_exit(date(2024, 3, 28), []) is None


def test_event_window_after_entry_close_to_exit_close():
    e, x = date(2024, 3, 7), date(2024, 3, 27)
    assert not m.has_event([datetime(2024, 3, 7, 15, 0)], e, x)       # before E's close
    assert m.has_event([datetime(2024, 3, 7, 16, 0)], e, x)
    assert m.has_event([datetime(2024, 3, 27, 15, 30)], e, x)        # at X's close
    assert not m.has_event([datetime(2024, 3, 27, 18, 0)], e, x)     # after X's close


def test_cycle_mean_is_per_stock_strangle():
    lp = m.Leg("A", 1, "PE", 900, 1000, 0.05, 0.3, 0.1, 2.0, px=0.0, px_how="close")
    lc = m.Leg("A", 1, "CE", 1100, 1000, 0.05, 0.3, 0.1, 2.0, px=0.0, px_how="close")
    lb = m.Leg("B", 2, "PE", 90, 100, 0.05, 0.3, 0.1, 0.5, px=1.0, px_how="close")
    c = m.Cycle(date(2024, 3, 28), D, X, legs=[lp, lc, lb])
    want = ((lp.net_bps(0.0) + lc.net_bps(0.0)) + lb.net_bps(0.0)) / 2
    assert c.net_bps(0.0) == pytest.approx(want)


def test_verdict_and_report_run_on_synthetic_cycles():
    cycles = []
    for i, y in enumerate((2019, 2020, 2021, 2022, 2023, 2024, 2025)):
        for mo in (3, 6, 9):
            lg = m.Leg("A", 5 + i, "PE", 900, 1000, 0.05, 0.3, 0.1, 3.0 + i * 0.1, px=0.05, px_how="close",
                       f_exp=1000.0, max_buyback=3.0)
            cycles.append(m.Cycle(date(y, mo, 25), date(y, mo, 4), date(y, mo, 24), legs=[lg]))
    v = m.verdict(cycles, 0.05)
    assert v["n"] == 21 and v["best_year"] == 2025 and set(v["checks"]) and isinstance(v["alive"], bool)
    assert any("worst cycles" in line for line in m.report(cycles, 0.05))


def test_exit_names_renames_but_not_demergers():
    assert m.exit_names("ZOMATO") == ["ZOMATO", "ETERNAL"]
    assert m.exit_names("TATAMOTORS") == ["TATAMOTORS"]
    assert m.same_month(date(2023, 6, 29), date(2023, 6, 28)) and not m.same_month(date(2023, 6, 29), date(2023, 7, 27))


# ---- amendment 1: lanes

def _bars(n=30, start=date(2024, 1, 1)):
    from datetime import timedelta
    out = []
    for i in range(n):
        d = start + timedelta(days=i)
        out.append((d, 100 + i % 5 + 1, 100 - i % 3 - 1, 100.0))
    return out


def test_swing_lane_last_20_sessions_inclusive():
    b = _bars()
    e = b[-1][0]
    lo, hi = m.swing_lane(b, e)
    last = b[-20:]
    assert lo == min(r[2] for r in last) and hi == max(r[1] for r in last)
    assert m.swing_lane(b[:10], b[9][0]) == (None, None)


def test_pivot_lane_previous_month():
    jan = [(date(2024, 1, d), 110.0, 90.0, 100.0) for d in (2, 3, 31)]
    feb = [(date(2024, 2, 1), 200.0, 50.0, 60.0)]
    s2, r2 = m.pivot_lane(jan + feb, date(2024, 2, 7))
    p = (110 + 90 + 100) / 3
    assert (s2, r2) == pytest.approx((p - 20, p + 20))


def test_atr_true_range_includes_gaps():
    b = [(date(2024, 1, i + 1), 101.0, 99.0, 100.0) for i in range(14)] + [(date(2024, 1, 15), 111.0, 109.0, 110.0)]
    # 13 TRs of 2 and one gap TR of 111 - 100 = 11
    assert m.atr(b, date(2024, 1, 15)) == pytest.approx((13 * 2 + 11) / 14)


def test_pick_lane_first_strike_beyond_level_no_walk():
    f, t, vol = 1000.0, 21 / 365, 0.30
    opts = [row(k, "PE", round(m.b76_price(f, k, t, vol, "PE"), 2)) for k in (860, 880, 900, 920, 940)]
    (r, iv, d), why = m.pick_lane(opts, f, t, "PE", 925)
    assert r.strike == 920 and why == "sold"
    # a level so close that the first strike beyond it is above 0.15 delta: skipped, never walked
    p, why = m.pick_lane(opts, f, t, "PE", 945)
    assert p is None and why == "outside the delta band"
    assert m.pick_lane(opts, f, t, "PE", 1005)[1] == "level on the wrong side of F"
    assert m.pick_lane(opts, f, t, "PE", None)[1] == "no level"


def test_bucket_edges():
    assert m.bucket(0.07) == 0 and m.bucket(0.0799) == 0 and m.bucket(0.08) == 1 and m.bucket(0.15) == 7


def test_excess_uses_same_bucket_other_stocks():
    mk = lambda sym, prem, px, d: m.Leg(sym, 1, "PE", 900, 1000, 0.05, 0.3, d, prem, px=px, px_how="close")
    lane = [mk("A", 3.0, 0.0, 0.105)]
    panel = [mk("A", 9.0, 0.0, 0.105),            # own stock: ignored
             mk("B", 2.0, 0.0, 0.101), mk("C", 2.0, 1.0, 0.109),
             mk("D", 5.0, 0.0, 0.135)]            # other bucket: ignored
    want = lane[0].net_bps(0.0) - (panel[1].net_bps(0.0) + panel[2].net_bps(0.0)) / 2
    assert m.excess(lane, panel, 0.0) == pytest.approx([want])


def test_double_spread_check_doubles_the_floor():
    assert m.leg_cost(2.0, 0.0, 0.0, floor=0.05) - m.leg_cost(2.0, 0.0, 0.0) == pytest.approx(0.05)


# ---- falsification checks (results doc 13e812d)

def test_swing_lane_lag_and_window():
    b = _bars()
    e = b[-1][0]
    lo, hi = m.swing_lane(b, e, lag=5)
    w = b[:-5][-20:]
    assert (lo, hi) == (min(r[2] for r in w), max(r[1] for r in w))
    lo10, hi10 = m.swing_lane(b, e, n=10)
    assert (lo10, hi10) == (min(r[2] for r in b[-10:]), max(r[1] for r in b[-10:]))
    assert m.swing_lane(b, e, n=31) == (None, None) and m.swing_lane(b, e, lag=11) == (None, None)   # 30 bars only

def test_boot_ci_brackets_the_mean_and_is_seeded():
    xs = [float(i % 7 - 2) for i in range(90)]
    lo, hi = m.boot_ci(xs, n=2000)
    assert lo < statistics.mean(xs) < hi and m.boot_ci(xs, n=2000) == (lo, hi)


def test_split_sides():
    mk = lambda r: m.Leg("A", 1, r, 900, 1000, 0.05, 0.3, 0.1, 2.0, px=0.0, px_how="close")
    c = m.Cycle(date(2024, 3, 28), D, X)
    c.arms["L-swing"] = [mk("PE"), mk("CE"), mk("PE")]
    m.split_sides([c], "L-swing")
    assert len(c.arms["L-swing PE"]) == 2 and len(c.arms["L-swing CE"]) == 1
